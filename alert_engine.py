# -*- coding: utf-8 -*-
"""语音告警状态机（纯逻辑，可单测）：只根据真实遥测帧变化产生告警，不误报关盾/进量子。

设计要点：
  * 护盾：必须有「受击」annunciator 或护盾总量确实下降时才认为受击；玩家关掉护盾、
    进入量子导致护盾关闭都不会被当成击穿。只在掉血时播报不足档位，脱战后满盾回报。
  * 量子：识别 开始 / 正常抵达 / 异常中断（未到冷却就掉出「跃迁中」）。
  * 所有文案可配置，占位符由本模块填真实数值。
"""
from __future__ import annotations

import time

import i18n


DEFAULT_TEXTS = {
    "shield_hit": "护盾受击，{face}护盾剩余{face_pct}%",
    "shield_low": "护盾不足，剩余{shield_pct}%",
    "shield_collapse": "护盾塌陷，等待护盾回复",
    "shield_recharging": "护盾正在回复",
    "shield_full": "护盾已恢复",
    "missile_incoming": "导弹来袭",
    "qt_start": "量子跃迁开始，目标{destination}",
    "qt_end": "量子跃迁结束，已抵达{destination}",
    "qt_aborted": "量子跃迁异常退出，剩余{distance}",
    "fuel_hydrogen": "氢燃料不足，剩余{pct}%",
    "fuel_quantum": "量子燃料不足，剩余{pct}%",
    "health_low": "生命体征危急，生命值{health}%",
    "hull_low": "船体受损，剩余{health}%",
    "near_alert": "接近警报",
    "gear_warning": "着陆前检查起落架",
    "decoy_low": "诱饵弹不足，剩余{count}枚",
    "noise_low": "噪声弹不足，剩余{count}枚",
    "landed": "已着陆",
    "actor_downed": "角色倒地",
    "actor_dead": "角色死亡",
    "actor_respawn": "角色重生",
    "connection_lost": "遥测连接已断开",
}

# 设置页用：key、中文名、可用的占位符提示
EVENTS = [
    ("shield_hit", "护盾受击", "受击时面板真实掉盾才触发；可用 {face} {face_pct} {shield_pct}"),
    ("shield_low", "护盾不足", "受击后跌破 75 / 50 / 25 档时；可用 {shield_pct} {face} {face_pct}"),
    ("shield_collapse", "护盾塌陷", "受击导致护盾归零；可用 {shield_pct}"),
    ("shield_recharging", "护盾回复", "塌陷后开始回盾；可用 {shield_pct}"),
    ("shield_full", "护盾恢复", "受击后回满；可用 {shield_pct}"),
    ("missile_incoming", "导弹来袭", "遥测导弹来袭告警（annunciator 非正常）时；不使用自身发射的导弹"),
    ("qt_start", "量子跃迁开始", "进入跃迁中；可用 {destination}"),
    ("qt_end", "量子跃迁结束", "正常抵达冷却；可用 {destination}"),
    ("qt_aborted", "量子跃迁异常退出", "未正常抵达就退出跃迁；可用 {destination} {distance} {eta}"),
    ("fuel_hydrogen", "氢燃料不足", "遥测连续确认低于 20% 后；可用 {pct}"),
    ("fuel_quantum", "量子燃料不足", "遥测连续确认低于 20% 后；可用 {pct}"),
    ("health_low", "生命体征危急", "生命值跌破 30% 时；可用 {health} {pct}"),
    ("hull_low", "船体受损", "船体耐久跌破 40% 时；回充至 50% 以上后重新武装；可用 {health} {pct}"),
    ("near_alert", "接近警报", "近距告警灯亮起时；不使用自身武器/目标推测"),
    ("gear_warning", "着陆前检查起落架", "已收起起落架、低空且正在下降时提醒；可用 {radar_altitude}"),
    ("decoy_low", "诱饵弹不足", "诱饵弹余量 ≤ 3 枚时；可用 {count}"),
    ("noise_low", "噪声弹不足", "噪声场余量 ≤ 1 枚时；可用 {count}"),
    ("landed", "已着陆", "遥测从“未着陆”变为“已着陆”时"),
    ("actor_downed", "角色倒地", "遥测事件：倒地"),
    ("actor_dead", "角色死亡", "遥测事件：角色死亡"),
    ("actor_respawn", "角色重生", "遥测事件：重生"),
    ("connection_lost", "遥测连接断开", "连接断开时"),
]

_HIT_ON = {"轻微闪烁", "轻微常亮", "严重闪烁", "严重常亮"}
_FACE4 = ["前", "后", "左", "右"]
_FACE2 = ["前", "后"]
_FACE1 = ["全向"]
# 燃料低油量告警：氢燃料在协议中是普通 float（非 optional），上船/系统初始化
# 的瞬态帧会读成 0.0。必须让低读数持续一小段时间且积累多帧才播报，避免把
# 初始化占位值当成真正耗尽；已在播报后的状态仍按 25% 回差重新武装。
FUEL_LOW_PCT = 20.0
FUEL_REARM_PCT = 25.0
FUEL_CONFIRM_SEC = 2.0
FUEL_CONFIRM_SAMPLES = 5
# 这些占位符值是界面术语（不是玩家/地点专名），英文播报时需要翻译；
# 距离/时间格式化成 "12.3 公里"/"8.0 秒" 时也按单位模式翻译，避免出现中英混杂。
_UI_PLACEHOLDERS = {"前", "后", "左", "右", "全向", "目的地", "护盾"}


def _fmt_distance(d):
    if d is None:
        return "—"
    try:
        d = float(d)
    except (TypeError, ValueError):
        return "—"
    if abs(d) >= 1000.0:
        return f"{d / 1000.0:.1f} 公里"
    return f"{d:.0f} 米"


class AlertEngine:
    def __init__(self, texts: dict | None = None):
        self.texts = dict(DEFAULT_TEXTS)
        if texts:
            self.set_texts(texts)
        self._hit_was_on = False
        self._prev_faces = None
        self._prev_level = None
        self._prev_shield_ok = False
        self._low_announced = set()
        self._shield_damaged = False
        self._collapsed = False
        self._recharging_announced = False
        self._misl_was_on = False
        self._prev_qt = None
        self._qt_dest = "目的地"
        self._prev_qt_dist = None
        self._prev_qt_eta = None
        self._fuel_low = {"hydrogen": False, "quantum": False}
        self._fuel_low_since = {"hydrogen": None, "quantum": None}
        self._fuel_low_samples = {"hydrogen": 0, "quantum": 0}
        self._last_vehicle_key = None
        self._health_low = False
        self._hull_low = False
        self._near_on = False
        self._gear_warning = False
        self._cm_low = {"decoy_low": False, "noise_low": False}
        self._prev_landed = None

    def set_texts(self, texts: dict | None):
        self.texts = dict(DEFAULT_TEXTS)
        for k, v in (texts or {}).items():
            if k in DEFAULT_TEXTS and isinstance(v, str) and v.strip():
                self.texts[k] = v.strip()

    def reset_texts(self):
        self.texts = dict(DEFAULT_TEXTS)

    def text(self, key: str, **kw) -> str:
        tpl = self.texts.get(key) or DEFAULT_TEXTS.get(key) or ""
        tpl = i18n.tr(tpl)
        try:
            vals = {}
            for k, v in kw.items():
                if isinstance(v, str) and (k in ("face", "distance", "eta")
                                           or v in _UI_PLACEHOLDERS):
                    vals[k] = i18n.tr(v)
                else:
                    vals[k] = v
            return tpl.format(**vals)
        except Exception:  # 用户模板里写了未知占位符：原样返回，不崩
            return tpl

    def _ev(self, key: str, cooldown: float = 3.0, **kw):
        return (key, self.text(key, **kw), cooldown)

    # ------------------------------------------------------------------
    def update(self, frame: dict | None) -> list[tuple[str, str, float]]:
        """输入一帧归一化遥测，返回 [(key, text, cooldown_sec), ...]。"""
        out: list[tuple[str, str, float]] = []
        f = frame or {}
        v = f.get("vehicle") or {}
        ins = ((v.get("flight") or {}).get("instruments") or {}) if v else {}
        power = (v.get("power") or {}) if v else {}
        ann = (v.get("annunciators") or {}) if v else {}
        sh = (v.get("shields") or {}) if v else {}
        faces = [float(x) for x in (sh.get("faces") or [])]
        level = sh.get("level")
        if level is None and faces:
            level = sum(faces) / len(faces)
        level = None if level is None else float(level)
        qt = (v.get("quantum_travel") or {}) if v else {}
        qst = qt.get("state") if qt else None
        st = ((v.get("flight") or {}).get("state") or {}) if v else {}
        # 量子校准/跃迁/冷却期间护盾会被游戏关闭：这不是受击。
        quantum_off = qst in ("校准中", "跃迁中", "冷却中")
        try:
            now = float(f.get("ts"))
        except (TypeError, ValueError):
            now = time.monotonic()

        # 上船、下船或换船时重新等待燃料读数稳定。否则刚坐下时的初始化帧
        # （尤其氢燃料的非 optional float 默认 0.0）会被当成真实低燃料。
        vehicle_key = (True, v.get("class_name") or "") if v else (False, "")
        if vehicle_key != self._last_vehicle_key:
            for k in ("hydrogen", "quantum"):
                self._fuel_low[k] = False
                self._fuel_low_since[k] = None
                self._fuel_low_samples[k] = 0
            self._last_vehicle_key = vehicle_key
            self._prev_landed = None

        # ---------------- 护盾 ----------------
        hit_name = ann.get("受击") or "正常"
        hit_on = hit_name in _HIT_ON
        # 供电/护盾系统状态：明确关机时绝不当成被攻击；量子驱动也会关盾。
        shield_ok = bool(v) and (power.get("护盾发生器") is not False) and \
                    (power.get("护盾发射器") is not False) and ann.get("护盾") != "关机" and not quantum_off
        hit_new = hit_on and not self._hit_was_on
        # 仅「受击」告警亮起时才算受到攻击（受击 annunciator 语义：Incoming projectile hit）。
        # 单纯开量子、玩家关盾、护盾自然掉电等没有受击指示的变化一律不播报护盾语音。
        attack_on = shield_ok and hit_on

        damaged_faces = []
        if faces and self._prev_faces and len(faces) == len(self._prev_faces):
            for i, (a, b) in enumerate(zip(self._prev_faces, faces)):
                if b < a - 0.15:
                    damaged_faces.append((i, a, b))

        if not shield_ok:
            # 玩家主动关盾 / 量子自动关盾：静默重置，不播报不足/塌陷/回复
            self._low_announced.clear()
            self._shield_damaged = False
            self._collapsed = False
            self._recharging_announced = False
        else:
            was_damaged = self._shield_damaged
            damage_now = attack_on and ((hit_new and (level or 0) > 0.1) or bool(damaged_faces))
            if damage_now:
                self._shield_damaged = True
                names = _FACE4 if len(faces) == 4 else (_FACE2 if len(faces) == 2 else _FACE1)
                if damaged_faces:
                    fi, old, new = max(damaged_faces, key=lambda z: z[1] - z[2])
                else:
                    fi, new = 0, (faces[0] if faces else (level or 0))
                fname = names[fi] if fi < len(names) else "护盾"
                out.append(self._ev("shield_hit", 1.5, face=fname, face_pct=round(new, 1),
                                    shield_pct=round(level or 0, 1)))
                # 受击掉档（75 / 50 / 25）：每轮掉血最多报一次，按实际剩余值
                crossed = [t for t in (75, 50, 25) if level is not None and level < t
                           and t not in self._low_announced]
                collapsed_now = (self._prev_level is not None and self._prev_level > 0.1
                                 and (level or 0) <= 0.1) or any(old > 0.1 and new <= 0.1
                                                                   for _, old, new in damaged_faces)
                if crossed and not collapsed_now:
                    self._low_announced.update(crossed)
                    out.append(self._ev("shield_low", 4.0, shield_pct=round(level or 0, 1),
                                        face=fname, face_pct=round(self_min_face(faces, level), 1)))
                if collapsed_now:
                    self._low_announced.update((75, 50, 25))
                    self._collapsed = True
                    self._recharging_announced = False
                    out.append(self._ev("shield_collapse", 2.0, shield_pct=round(level or 0, 1)))
            # 回复：塌陷或掉过盾后开始回充；满盾回报一次
            if self._prev_level is not None and level is not None:
                rising = level > self._prev_level + 0.2
                if rising and (was_damaged or self._collapsed) and not self._recharging_announced:
                    self._recharging_announced = True
                    out.append(self._ev("shield_recharging", 5.0, shield_pct=round(level, 1)))
                if was_damaged and level >= 99.5 and self._prev_level < 99.5:
                    out.append(self._ev("shield_full", 5.0, shield_pct=round(level, 1)))
                    self._shield_damaged = False
                    self._collapsed = False
                    self._recharging_announced = False
            # 回盾越过档位后允许下一轮再次播报
            if level is not None:
                self._low_announced = {t for t in self._low_announced if level < t - 1.0}

        self._hit_was_on = hit_on
        self._prev_faces = faces
        self._prev_level = level
        self._prev_shield_ok = shield_ok

        # ---------------- 导弹来袭 ----------------
        # 协议 VehicleAnnunciator.misl 的注释是 Incoming missile warning；只使用这个
        # 「来袭告警」指示灯，不监控自身武器/自身发射（自身导弹不会点亮该灯）。
        misl_name = ann.get("导弹") or "正常"
        missile_in = misl_name in _HIT_ON
        if missile_in and not self._misl_was_on:
            out.append(self._ev("missile_incoming", 8.0))
        self._misl_was_on = missile_in
        near_name = ann.get("近距") or "正常"
        near_on = near_name in _HIT_ON
        if near_on and not self._near_on:
            out.append(self._ev("near_alert", 8.0))
        self._near_on = near_on

        # ---------------- 量子跃迁 ----------------
        dest = qt.get("destination") or self._qt_dest or "目的地"
        dist = qt.get("distance")
        eta = qt.get("eta")
        if qst == "跃迁中" and self._prev_qt != "跃迁中":
            self._qt_dest = dest
            out.append(self._ev("qt_start", 1.0, destination=dest))
        if self._prev_qt == "跃迁中" and qst != "跃迁中":
            normal = qst == "冷却中"
            if normal:
                out.append(self._ev("qt_end", 1.0, destination=dest))
            else:
                out.append(self._ev("qt_aborted", 1.0, destination=dest,
                                    distance=_fmt_distance(self._prev_qt_dist),
                                    eta=(f"{self._prev_qt_eta:.1f} 秒" if self._prev_qt_eta is not None else "—")))
        if qst == "跃迁中":
            self._prev_qt_dist = dist
            self._prev_qt_eta = eta
            if qt.get("destination"):
                self._qt_dest = dest
        self._prev_qt = qst

        # ---------------- 燃料 / 生命（确认持续低油量才触发，回血/加油后重新武装） ----------------
        # 只有读到真实百分比并且读数稳定低于 20% 连续 2 秒（至少 5 帧）才播报。
        # 电源明确关闭（反应堆 False）时不报燃料不足；没有电源字段的旧测试帧不拦。
        systems_on = power.get("反应堆") is not False
        for key, field in (("hydrogen", "hydrogen_fuel"), ("quantum", "quantum_fuel")):
            pct = ins.get(field)
            if pct is None:
                self._fuel_low[key] = False
                self._fuel_low_since[key] = None
                self._fuel_low_samples[key] = 0
                continue
            try:
                pct = float(pct)
            except (TypeError, ValueError):
                self._fuel_low[key] = False
                self._fuel_low_since[key] = None
                self._fuel_low_samples[key] = 0
                continue
            low = pct < FUEL_LOW_PCT
            if not low:
                self._fuel_low_since[key] = None
                self._fuel_low_samples[key] = 0
                if pct >= FUEL_REARM_PCT:
                    self._fuel_low[key] = False
                continue
            if not systems_on:
                self._fuel_low[key] = False
                self._fuel_low_since[key] = None
                self._fuel_low_samples[key] = 0
                continue
            if self._fuel_low[key]:
                continue
            since = self._fuel_low_since[key]
            if since is None or now < since:
                since = now
                self._fuel_low_since[key] = now
                self._fuel_low_samples[key] = 1
            else:
                self._fuel_low_samples[key] += 1
            if (self._fuel_low_samples[key] >= FUEL_CONFIRM_SAMPLES
                    and now - since >= FUEL_CONFIRM_SEC):
                out.append(self._ev("fuel_" + key, 25.0, pct=round(pct, 1)))
                self._fuel_low[key] = True
        a = f.get("actor") or {}
        hp = ((a.get("vitals") or {}).get("health") or {}).get("pct")
        if hp is not None:
            low = hp < 30.0
            if low and not self._health_low:
                out.append(self._ev("health_low", 20.0, health=round(hp, 1), pct=round(hp, 1)))
            if hp >= 35.0:
                self._health_low = False
            elif low:
                self._health_low = True
        # ---------------- 船体 / 起落架 / 反制措施 / 着陆 ----------------
        hull = v.get("health") if v else None
        if hull is not None:
            try:
                hull = float(hull)
            except (TypeError, ValueError):
                hull = None
        if hull is None:
            self._hull_low = False
        else:
            if hull < 40.0 and not self._hull_low:
                out.append(self._ev("hull_low", 20.0, health=round(hull, 1), pct=round(hull, 1)))
            if hull >= 50.0:
                self._hull_low = False
            elif hull < 40.0:
                self._hull_low = True
        gear = st.get("gear")
        landed = st.get("landed")
        radar_alt = ins.get("radar_altitude")
        vs = ins.get("vertical_speed")
        speed = ins.get("speed")
        gear_warn = bool(v) and gear == "已收起" and landed is False \
            and radar_alt is not None and 0 < radar_alt < 80 \
            and vs is not None and vs < -0.5 \
            and speed is not None and speed < 65
        if gear_warn and not self._gear_warning:
            out.append(self._ev("gear_warning", 12.0,
                                radar_altitude=round(radar_alt, 1)))
        self._gear_warning = gear_warn
        cms = (f.get("weapons") or {}).get("countermeasures") or []
        totals = {}
        for c in cms:
            totals[c.get("type")] = totals.get(c.get("type"), 0) + int(c.get("amount") or 0)
        for key, kind, low_limit in (
                ("decoy_low", "诱饵弹", 3), ("noise_low", "噪声场", 1)):
            count = totals.get(kind)
            if count is None:
                self._cm_low[key] = False
                continue
            if not self._cm_low.get(key) and count <= low_limit:
                out.append(self._ev(key, 15.0, count=count))
                self._cm_low[key] = True
            elif self._cm_low.get(key) and count >= low_limit + 2:
                self._cm_low[key] = False
        if landed is not None:
            if self._prev_landed is False and landed is True:
                out.append(self._ev("landed", 5.0))
            self._prev_landed = bool(landed)
        # ---------------- 离散角色事件 ----------------
        evmap = {"倒地": "actor_downed", "角色死亡": "actor_dead", "重生": "actor_respawn"}
        for ev in (f.get("events") or []):
            k = evmap.get(ev)
            if k:
                out.append(self._ev(k, 2.0))
        return out


def self_min_face(faces, level):
    if faces:
        return min(faces)
    return level or 0.0


if __name__ == "__main__":
    # 极简自检：关盾不报、受击才报
    e = AlertEngine()
    base = {"vehicle": {"power": {"护盾发生器": True, "护盾发射器": True},
                        "annunciators": {"受击": "正常", "护盾": "正常"},
                        "shields": {"level": 100, "faces": [100, 100, 100, 100]},
                        "quantum_travel": {"state": "待机"}}}
    print("base", e.update(base))
    off = {"vehicle": {**base["vehicle"],
                       "power": {"护盾发生器": False, "护盾发射器": False},
                       "shields": {"level": 0, "faces": [0, 0, 0, 0]}}}
    print("power off", e.update(off))
    back = {"vehicle": {**base["vehicle"], "shields": {"level": 100, "faces": [100, 100, 100, 100]}}}
    e.update(back)
    hit = {"vehicle": {**base["vehicle"],
                       "annunciators": {"受击": "轻微闪烁", "护盾": "正常"},
                       "shields": {"level": 70, "faces": [70, 100, 100, 100]}}}
    print("hit", e.update(hit))
    dead = {"vehicle": {**hit["vehicle"], "annunciators": {"受击": "正常", "护盾": "正常"},
                        "shields": {"level": 0, "faces": [0, 0, 0, 0]}}}
    print("collapse", e.update(dead))
    print("recharge", e.update({**off, "vehicle": {**base["vehicle"],
          "shields": {"level": 40, "faces": [40, 40, 40, 40]}}}))
