#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星枢遥测内核：官方 proto gRPC 客户端、帧归一化、口令只读发现。

纯本地回环 127.0.0.1:2942；不读内存、不注入 DLL、不改游戏文件。
"""
from __future__ import annotations

import json
import math
import re
import sys
import threading
import time
from pathlib import Path

import grpc
import localization
import i18n

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "gen"))
from sc.game.telemetry.v1 import api_pb2, api_pb2_grpc, types_pb2  # noqa: E402

ENUM = {
    "game_state": {0: "未指定", 1: "主菜单", 2: "加载中", 3: "游戏中"},
    "vehicle_type": {0: "未指定", 1: "飞船", 2: "地面载具", 3: "反重力载具", 4: "船艇"},
    "master_mode": {0: "未指定", 1: "导航 NAV", 2: "战斗 SCM", 3: "隐身 STEALTH"},
    "deployment": {0: "未指定", 1: "已收起", 2: "展开中", 3: "已展开", 4: "收起中"},
    "door_open": {0: "未知", 1: "开启", 2: "已关闭"},
    "door_lock": {0: "未知", 1: "未锁", 2: "已锁"},
    "gear": {0: "未知", 1: "已收起", 2: "展开中", 3: "已展开", 4: "收起中"},
    "annunciator": {0: "—", 1: "正常", 2: "关机", 3: "轻微闪烁", 4: "轻微常亮",
                    5: "严重闪烁", 6: "严重常亮"},
    "qt_state": {0: "未指定", 1: "关闭", 2: "待机", 3: "校准中", 4: "跃迁中", 5: "冷却中"},
    "locomotion": {0: "未知", 1: "步行", 2: "EVA 太空行走", 3: "就座"},
    "crew_role": {0: "未知", 1: "驾驶员", 2: "炮手", 3: "机组"},
    "operator_mode": {0: "未知", 1: "未激活", 2: "飞行", 3: "战斗", 4: "炮塔", 5: "导弹",
                      6: "扫描", 7: "采矿", 8: "量子导航", 9: "加油", 11: "打捞"},
    "event": {0: "未知事件", 1: "角色生成", 2: "角色死亡", 3: "进入座位",
              4: "离开座位", 5: "重生", 6: "倒地"},
    # 官方 Countermeasures.CountermeasureType：1 = DECOY（诱饵弹），2 = NOISE（噪声场）。
    # 中文名取自游戏 global.ini 的 hud_countermeasure_decoy / hud_countermeasure_smokescreen；
    # 不是旧版自拟的“热焰诱饵 / 箔条干扰”。
    "countermeasure": {0: "未知", 1: "诱饵弹", 2: "噪声场"},
    "power": {
        "powerplants": "反应堆", "engines": "主引擎", "weapons": "武器",
        "coolers": "冷却", "life_support": "生命维持", "gravity_generators": "重力发生器",
        "sensors": "传感器", "shield_generators": "护盾发生器", "shield_emitters": "护盾发射器",
    },
    "annunciator_names": {
        "pwr": "动力", "wpn": "武器", "thr": "推进", "shld": "护盾",
        "cool": "冷却", "qdrv": "量子", "radr": "雷达", "prox": "近距",
        "hit": "受击", "misl": "导弹",
    },
    "ifcs": {
        "ifcs_coupled": "耦合模式", "ifcs_esp": "ESP 瞄准辅助",
        "ifcs_gravity_compensation": "重力补偿", "ifcs_g_safe": "G-Safe",
        "ifcs_cruise_mode": "巡航控制", "ifcs_speed_limiter": "限速器",
        "ifcs_proximity_assist": "近距辅助", "ifcs_proximity_assist_landing": "着陆近距辅助",
        "ifcs_stability": "稳定辅助", "ifcs_core": "IFCS 核心",
        "ifcs_wind_compensation": "风阻补偿", "ifcs_command_behaviour": "指令姿态",
    },
}

CATEGORY_ZH = {
    "light": "灯光", "lights": "灯光", "mobiGlas": "MobiGlas", "emote": "表情",
    "seat": "座位", "door": "舱门", "ship": "舰船", "flight": "飞行",
    "weapon": "武器", "player": "角色", "scan": "扫描", "mining": "采矿",
    "salvage": "打捞", "quantum": "量子", "utility": "工具",
}

ACTION_ZH = {
    "v_deploy_landing_system": "起落架", "v_toggle_vtol": "VTOL 切换",
    "v_toggle_lights": "外部灯光", "v_master_mode_set_nav": "主模式 NAV",
    "v_master_mode_set_scm": "主模式 SCM", "v_master_mode_set_stealth": "主模式 隐身",
    "v_invoke_ping": "主动扫描 Ping", "v_toggle_doors": "舱门开关",
    "v_toggle_power": "电源切换", "v_ifcs_reset_gmeter_max": "重置 G 表峰值",
    "v_toggle_mobiglas": "MobiGlas", "v_toggle_flashlight": "手电筒",
    "v_toggle_helmet": "头盔", "v_toggle_landing_lights": "着陆灯",
    "v_set_ifcs_cruise_mode": "巡航控制", "v_set_ifcs_g_safe": "G-Safe",
    "v_set_ifcs_coupled": "耦合/解耦",
    # 官方 ListTriggerableActions 中与扫描/采矿/打捞作业相关的动作（5.0.0 实测存在）。
    "v_set_flight_mode": "飞行模式", "v_set_scan_mode": "扫描模式",
    "v_scanning_trigger_scan": "触发扫描",
    "v_set_mining_mode": "采矿模式", "v_toggle_mining_laser_type": "切换采矿激光类型",
    "v_set_salvage_mode": "打捞模式",
    "v_inc_scan_focus_level": "扫描焦距 +", "v_dec_scan_focus_level": "扫描焦距 -",
    "tractor_beam_vehicle_increase_distance": "牵引距离 +",
    "tractor_beam_vehicle_decrease_distance": "牵引距离 -",
}

# 34 个官方表情动作：中文名与顺序取自社区参考实现（mk2_pages.py / EMOTE_ACTIONS）
# Social 13 + Emote2 13 + Emote3 8；动作名与游戏 Telemetry Actions 白名单一致。
EMOTE_ACTIONS = [
    "emote_agree", "emote_angry", "emote_atease", "emote_attention",
    "emote_blah", "emote_bored", "emote_bow", "emote_burp", "emote_cheer",
    "emote_chicken", "emote_clap", "emote_come", "emote_cry",
    "emote_dance", "emote_disagree", "emote_failure", "emote_flex",
    "emote_flirt", "emote_gasp", "emote_gloat", "emote_greet",
    "emote_laugh", "emote_launch", "emote_point", "emote_rude",
    "emote_salute", "emote_sit", "emote_sleep", "emote_smell",
    "emote_taunt", "emote_threaten", "emote_wait", "emote_wave", "emote_whistle",
]
EMOTE_ZH = {
    "emote_agree": "同意", "emote_angry": "生气", "emote_atease": "稍息",
    "emote_attention": "立正", "emote_blah": "唠叨", "emote_bored": "无聊",
    "emote_bow": "鞠躬", "emote_burp": "打嗝", "emote_cheer": "欢呼",
    "emote_chicken": "胆小鬼", "emote_clap": "鼓掌", "emote_come": "过来",
    "emote_cry": "哭", "emote_dance": "跳舞", "emote_disagree": "反对",
    "emote_failure": "失败", "emote_flex": "秀肌肉", "emote_flirt": "调情",
    "emote_gasp": "惊讶", "emote_gloat": "得意", "emote_greet": "打招呼",
    "emote_laugh": "大笑", "emote_launch": "发射", "emote_point": "指向",
    "emote_rude": "无礼", "emote_salute": "敬礼", "emote_sit": "坐下",
    "emote_sleep": "睡觉", "emote_smell": "闻味", "emote_taunt": "嘲讽",
    "emote_threaten": "威胁", "emote_wait": "等待", "emote_wave": "挥手",
    "emote_whistle": "吹口哨",
}
ACTION_ZH.update(EMOTE_ZH)


def emote_receipt(action_name, ok, status="", message=""):
    """按社区参考实现的真实回执口径映射表情触发结果；未授权绝不显示成功。"""
    if action_name not in EMOTE_ZH:
        return {"action": action_name, "label": "", "text": "不支持", "ok": False}
    label = EMOTE_ZH[action_name]
    s = str(status or "") + " " + str(message or "")
    if "UNAUTHENTICATED" in s or "未授权" in s or "口令" in s:
        text, ok = "未授权", False
    elif "UNAVAILABLE" in s or "未连接" in s:
        text, ok = "未连接", False
    elif "DEADLINE_EXCEEDED" in s or "超时" in s:
        text, ok = "超时", False
    elif "冷却" in s or "限流" in s or "过快" in s:
        text, ok = "冷却中", False
    elif not ok or "不支持" in s or "NOT_FOUND" in s or "INVALID_ARGUMENT" in s:
        text, ok = "不支持", False
    else:
        text, ok = "已发送", True
    return {"action": action_name, "label": label, "text": text, "ok": ok}


def action_receipt(action_name, ok, status="", message=""):
    """通用游戏动作回执（扫描/采矿/打捞等官方 TriggerGameAction 结果）。"""
    if action_name in EMOTE_ZH:
        return emote_receipt(action_name, ok, status, message)
    label = i18n.tr(ACTION_ZH.get(action_name, action_name))
    s = f"{status or ''} {message or ''}"
    if ok:
        zh, en, ok = "已发送", "Sent", True
    elif "RATE_LIMITED" in s or "限流" in s or "过快" in s or "冷却" in s:
        zh, en, ok = "冷却中", "Rate-limited", False
    elif "UNKNOWN_ACTION" in s or "NOT_FOUND" in s or "INVALID_ARGUMENT" in s or "不支持" in s:
        zh, en, ok = "不支持", "Not supported", False
    elif "HOLD_NOT_ALLOWED" in s or "长按" in s:
        zh, en, ok = "该动作不支持长按", "Hold not allowed", False
    elif "MAP_INACTIVE" in s or "FILTERED" in s or "当前不可用" in s or "阻止" in s:
        zh, en, ok = "当前不可用", "Not available now", False
    elif "UNAUTHENTICATED" in s or "未授权" in s or "口令" in s:
        zh, en, ok = "未授权", "Not authorized", False
    elif "UNAVAILABLE" in s or "未连接" in s:
        zh, en, ok = "未连接", "Not connected", False
    elif "DEADLINE_EXCEEDED" in s or "超时" in s:
        zh, en, ok = "超时", "Timed out", False
    else:
        zh, en, ok = "失败", "Failed", False
    return {"action": action_name, "label": label, "text": i18n.pick(zh, en), "ok": ok}

CFG_SNIPPET = """# 星巡者·星枢遥测推荐配置 —— 放到 StarCitizen/LIVE/user.cfg（按需自行添加，本程序不修改游戏文件）
server.game.telemetry.enabled = 1
server.game.telemetry.stream.interval.ms = 50
server.game.telemetry.debug.displayinfo = 1
server.game.telemetry.trigger.actions.enabled = 1
# 口令留空由游戏自动生成并写入 attributes.xml；也可手动设定（最长 128 位 ASCII）
# server.game.telemetry.passphrase = MySecret123
"""


# 官方 5.0 遥测只给燃料比例(0.0~1.0)，SCU 绝对值需按飞船油箱容量换算。
# 主要容量来源：StarCitizenWiki/scunpacked-data（ships/*.json，2026-12-10 快照，
# Systems.HydrogenFuelTanks / Systems.QuantumFuelTanks Summary.Capacity ÷ 1000 = SCU）。
# 该快照的 F7A Mk I = 3.8 / 0.9 SCU，与 starcitizen.tools 的实值一致。
# 子条目名称与 ship_speeds.json 的 class_name 键一致；缺失即容量未收录，绝不编造。
SHIP_FUEL_CAPACITY = {
    "anvlhornetf7amk1": (3.8, 0.9),   # ANVL Hornet F7A Mk I（手工核验兜底）
    "avwlhornetf7amk1": (3.8, 0.9),   # AVWL Hornet F7A Mk I（遥测 class_name 变体）
}
_SHIP_FUEL = None


def _load_ship_fuel():
    """加载 assets/ship_fuel.json → {规范化 class_name: (氢容量SCU, 量子容量SCU)}。"""
    global _SHIP_FUEL
    if _SHIP_FUEL is None:
        _SHIP_FUEL = {}
        p = ROOT / "assets" / "ship_fuel.json"
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8")).get("ships", {})
                for k, v in raw.items():
                    if not isinstance(v, dict):
                        continue
                    h, q = v.get("hydrogen_capacity"), v.get("quantum_capacity")
                    if h is None and q is None:
                        continue
                    _SHIP_FUEL[re.sub(r"[^a-z0-9]", "", k.lower())] = (
                        float(h) if h is not None else None,
                        float(q) if q is not None else None,
                    )
            except (ValueError, OSError, TypeError):
                _SHIP_FUEL = {}
    return _SHIP_FUEL


def ship_fuel_capacity(class_name):
    """返回 (氢容量SCU, 量子容量SCU)；任一未知为 None，整船无档案返回 None。"""
    key = re.sub(r"[^a-z0-9]", "", (class_name or "").lower())
    cap = _load_ship_fuel().get(key)
    if cap is None:
        cap = SHIP_FUEL_CAPACITY.get(key)
    if cap is None or (cap[0] is None and cap[1] is None):
        return None
    return cap


def fuel_scu(class_name, h_pct, q_pct):
    """按飞船油箱容量把燃料百分比换算为 SCU；未知容量返回 None，绝不编造。"""
    cap = ship_fuel_capacity(class_name)
    if not cap:
        return None
    hcap, qcap = cap

    def conv(c, pct):
        if c is None or pct is None:
            return None
        # 小油箱（<10 SCU，例如 C8R 只有 1.6 / 0.9 SCU）保留 3 位小数，
        # 否则 2 位小数会把每次消耗抹平。大油箱仍保留 2 位。
        return round(c * pct / 100.0, 3 if c < 10.0 else 2)

    return {
        "hydrogen_capacity": hcap,
        "hydrogen": conv(hcap, h_pct),
        "quantum_capacity": qcap,
        "quantum": conv(qcap, q_pct),
    }


# 分片 ID 例如 pub_euw1b_13457938_040：中间段是去掉标点的 Google Cloud 区域+区
# （euw1b → europe-west1-b）。下面只映射有公开资料可核对的区域前缀；未识别的原样显示。
_SHARD_PREFIX = {
    "use": ("us-east", "美国东部"),
    "usw": ("us-west", "美国西部"),
    "euw": ("europe-west", "欧洲西部"),
    "apse": ("asia-southeast", "亚太东南部"),
}


def shard_info(shard_id):
    """把遥测 shard_id 拆成可展示的字段：区域/区/分片编号（由 ID 推断，非官方接口）。"""
    if not shard_id:
        return None
    parts = str(shard_id).split("_")
    code = parts[1] if len(parts) > 1 else ""
    m = re.match(r"^([a-z]+)(\d+)([a-z])?$", code)
    region_zh, gcp_region, gcp_zone = "", "", ""
    if m:
        prefix, num, zone = m.group(1), m.group(2), m.group(3) or ""
        hit = _SHARD_PREFIX.get(prefix)
        if hit:
            gcp_region, region_zh = f"{hit[0]}{num}", hit[1]
            gcp_zone = zone
    return {
        "id": str(shard_id),
        "code": code,
        "region": region_zh or "未识别",
        "gcp_region": gcp_region,
        "gcp_zone": gcp_zone,
        "gcp": f"{gcp_region}-{gcp_zone}" if gcp_region and gcp_zone else gcp_region,
        "region_label": (f"{region_zh}（{gcp_region}-{gcp_zone}）" if region_zh and gcp_zone
                         else (region_zh or "未识别")),
        "shard_no": parts[-1] if len(parts) >= 3 else "",
    }


_SHIP_SPEEDS = None


def ship_speed_profile(class_name):
    """遥测 class_name → 该船极速档案 {name, scm, boost, nav}（m/s）。

    来源：StarCitizenWiki/scunpacked-data 社区解包快照（assets/ship_speeds.json，
    318 船、275 船含 SCM 极速）。未收录返回 None，绝不编造。
    """
    global _SHIP_SPEEDS
    if _SHIP_SPEEDS is None:
        _SHIP_SPEEDS = {}
        p = ROOT / "assets" / "ship_speeds.json"
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8")).get("ships", {})
                _SHIP_SPEEDS = {re.sub(r"[^a-z0-9]", "", k): v for k, v in raw.items()}
            except (ValueError, OSError):
                _SHIP_SPEEDS = {}
    key = re.sub(r"[^a-z0-9]", "", (class_name or "").lower())
    return _SHIP_SPEEDS.get(key)


_ATLAS_INDEX = None


def ship_holo_image(class_name):
    """遥测 vehicle.state.class_name → 俯视青白全息舰影（assets/ship_atlas/index.tsv）。

    索引 1106 条游戏实体类名映射到 152 张俯视全息；未收录返回 None，不编造。
    """
    global _ATLAS_INDEX
    if _ATLAS_INDEX is None:
        idx = ROOT / "assets" / "ship_atlas" / "index.tsv"
        _ATLAS_INDEX = {}
        if idx.is_file():
            for line in idx.read_text(encoding="utf-8").splitlines():
                parts = line.split("\t")
                if len(parts) >= 2 and parts[0] and parts[1]:
                    _ATLAS_INDEX[parts[0].lower()] = parts[1]
    key = (class_name or "").strip().lower()
    h = _ATLAS_INDEX.get(key)
    return "ship_atlas/%s.png" % h if h else None


def shield_visual(pct):
    """护盾开启态视觉：未开启(0)不显示；开启后弧段从小到大、颜色 红→橙→米白。

    游戏实机：护盾未开启时船上下左右无弧段；开启瞬间先出现红色短弧，
    随充能增强弧段扩大并由红转橙再转米白；下方恒定显示蓝色前后护盾数值。
    """
    if pct is None or pct <= 0:
        return {"visible": False, "arc_scale": 0.0, "color": None}
    t = max(0.0, min(1.0, pct / 100.0))
    if t < 0.5:  # 红 #E83828 → 橙 #F39800
        u = t / 0.5
        r, g, b = 232 + (243 - 232) * u, 56 + (152 - 56) * u, 40 + (0 - 40) * u
    else:        # 橙 #F39800 → 米白 #F5EFE0
        u = (t - 0.5) / 0.5
        r, g, b = 243 + (245 - 243) * u, 152 + (239 - 152) * u, 0 + (224 - 0) * u
    return {
        "visible": True,
        "arc_scale": round(0.25 + 0.75 * t, 3),
        "color": "#%02X%02X%02X" % (round(r), round(g), round(b)),
    }


def proximity_alert(ann):
    """近距警告（annunciators['近距']）→ 飞行页「接近」按钮高亮态。

    游戏实机：一旦提示接近，红色「接近」按钮外圈亮起紫色描边（#9855ED）闪一下；
    未触发时按钮无描边。闪烁/常亮来自 annunciator 枚举 3/4/5/6。
    """
    level = (ann or {}).get("近距", "—")
    active = level in ("轻微闪烁", "轻微常亮", "严重闪烁", "严重常亮")
    return {
        "level": level,
        "active": active,
        "blinking": level in ("轻微闪烁", "严重闪烁"),
        "button": "接近",
        "highlight": "#9855ED" if active else None,
    }


# ---------------------------------------------------------------------------
# 导航与地图规则层（口径依据：社区参考发布说明 / README.md / 使用说明.txt
# 十二～十四节；只落规则与已核实统计，不含第三方加密地图瓦片与坐标）
# ---------------------------------------------------------------------------
NAV_LAYERS = ["星图", "地表", "城市", "空间站", "室内"]
NAV_VIEWS = ["二维", "三维", "简图", "详图", "剖切"]
NAV_AUTO_ENTER_KM = 100.0   # 接近收录站点约 100 km 且定位稳定 → 站外全景
NAV_AUTO_EXIT_KM = 130.0    # 离开约 130 km → 恢复大范围地图；机库/室内优先
NAV_ASSET_SCOPE = {
    "station_exteriors": 40,
    "station_exteriors_split": {"斯坦顿常规站": 22, "跳点站": 7, "派罗站": 11},
    "stations_with_verified_pads": 29,
    "outdoor_landing_pads": 122,
    "pyro_stations_without_reliable_pads": 11,
    "four_cities_transit_stops": 21,
    "stadion_named_locations": 445,
    "note": "字母/名称为地图辨认标记，泊位与通道以游戏分配为准；仅统计口径，不内置瓦片与坐标",
}


def nav_layer_switch(current, target, distance_km=None, in_hangar_or_interior=False, coarse_fix=False):
    """统一层级切换：机库/室内优先；粗定位不猜层级；100 km 进站外 / 130 km 退出。"""
    if target not in NAV_LAYERS:
        return {"ok": False, "layer": current, "reason": "未知层级"}
    if coarse_fix:
        return {"ok": False, "layer": current, "reason": "定位不够稳定，不猜层级"}
    if in_hangar_or_interior and target not in ("空间站", "室内"):
        return {"ok": False, "layer": "室内", "reason": "机库/室内优先"}
    if distance_km is not None and target == "空间站":
        if distance_km > NAV_AUTO_ENTER_KM:
            return {"ok": False, "layer": current, "reason": "超过 100 km 自动切图阈值"}
    if distance_km is not None and target == "星图" and distance_km < NAV_AUTO_EXIT_KM:
        return {"ok": False, "layer": current, "reason": "未离开 130 km 自动切图回退阈值"}
    return {"ok": True, "layer": target, "reason": "已切换"}


def nav_view_state(layer, requested="详图", has_3d=False, has_2d=False, retry=0):
    """二维/三维/简图/详图/剖切与缺图重试：三维失败回退二维，缺二维提示重试。"""
    if requested not in NAV_VIEWS:
        return {"ok": False, "view": None, "reason": "未知视图"}
    if requested == "剖切" and layer != "室内":
        return {"ok": False, "view": None, "reason": "剖切仅用于室内"}
    if requested == "三维" and not has_3d:
        if has_2d:
            return {"ok": True, "view": "二维", "retry": "三维", "reason": "三维读取失败，先用可用二维图，点三维可重试"}
        return {"ok": False, "view": None, "retry": "缺图重试", "reason": "二维数据缺失，先点重试；单有模型无法算出通道"}
    if not has_2d and not has_3d:
        return {
            "ok": False, "view": None, "retry": "缺图重试",
            "reason": "缺图重试" if retry > 0 else "二维与三维数据均缺失，请点提示重试",
        }
    if requested == "三维" and not has_2d:
        return {"ok": True, "view": "三维", "retry": None, "reason": "三维可用"}
    if requested in ("简图", "详图"):
        return {"ok": True, "view": requested, "retry": None, "reason": "简图收起次要标注" if requested == "简图" else "完整细节"}
    return {"ok": True, "view": requested, "retry": None, "reason": "已切换"}


def nav_duplicate_label(name, index):
    """同名地标用序号区分；序号仅用于识别，不代表游戏内编号。"""
    if not name or index < 1:
        return {"ok": False, "label": None}
    return {"ok": True, "label": "%s %d" % (name, index), "base": name, "index": index,
            "note": "同名标记序号仅供识别"}


def nav_marker(kind, name=None, selected=False):
    """我的位置 / 目标位置标记；同名标记自动带序号。"""
    if kind not in ("我的位置", "目标位置"):
        return {"ok": False, "kind": None}
    return {"ok": True, "kind": kind, "name": name or kind, "selected": selected,
            "color": "#59DFFF" if kind == "我的位置" else "#F0C24B"}


_STARMAP = None


def starmap_bodies(system="stanton"):
    """读取 UEX 拟合的真实星系轨道坐标（GM，约 0.5 GM 精度），官方简中已对齐。

    数据源：assets/starmap.json（UEX 公开 orbits_distances 拟合，见
    CptHawk__sc-telemetry-dash/starmap.py）；不含第三方加密瓦片。
    """
    global _STARMAP
    if _STARMAP is None:
        p = ROOT / "assets" / "starmap.json"
        _STARMAP = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    return _STARMAP.get(system.lower(), {}).get("bodies", [])


def starmap_body(system, name):
    """按中文名查天体轨道坐标；未收录返回 None，不编造。"""
    for b in starmap_bodies(system):
        if b["name"] == name:
            return b
    return None


def _zh_place(s: str) -> str:
    """清理官方简中 display_name 尾部的英文换行（如「人民服务空间站 西塔\\nPeople's Service Station Theta」）。"""
    if not s:
        return s or ""
    lines = [x.strip() for x in str(s).split("\n") if x.strip()]
    if i18n.get_language() == "en":
        for line in lines:
            if not re.search(r"[\u4e00-\u9fff]", line):
                return line
        if lines:
            alt = localization.english_name(lines[0])
            if alt and alt != lines[0]:
                return alt
    first = lines[0] if lines else ""
    if re.search(r"[\u4e00-\u9fff]", first):
        return first
    return str(s).strip()


def _r(x, n=2):
    try:
        return round(float(x), n)
    except (TypeError, ValueError):
        return 0.0


def gauge(g):
    cur, mx = _r(g.current, 3), _r(g.max, 3)
    return {"current": cur, "max": mx, "pct": round(100 * cur / mx, 1) if mx > 0 else 0.0}


def ring_gauge(g):
    """环形进度：亮弧 = 当前值占比，暗弧 = 剩余部分，端点随数值移动。"""
    d = gauge(g)
    pct = d["pct"]
    d["arc_deg"] = round(3.6 * pct, 1)
    d["gap_deg"] = round(360.0 - d["arc_deg"], 1)
    d["depleted"] = pct <= 0.0
    d["injured"] = pct < 100.0  # 生命环兼容字段
    return d


def gauge_floor(g):
    """游戏人物面板的整数百分比规则：直接截断，不四舍五入。"""
    try:
        cur, mx = float(g.get("current")), float(g.get("max"))
    except (AttributeError, TypeError, ValueError):
        return None
    if mx <= 0:
        return None
    return int(cur * 100.0 / mx)


def pressure_hpa(atm):
    """人物面板气压：游戏按 1013 hPa/atm 截断到整数（不是四舍五入）。"""
    try:
        return int(float(atm) * 1013.0)
    except (TypeError, ValueError):
        return None


def countermeasure_totals(countermeasures):
    """按官方 CountermeasureType 汇总对抗措施数量（DECOY=诱饵弹，NOISE=噪声场）。

    CIG 的 Telemetry Viewer 也是把同类型多个发射舱的 amount 求和；不要把每个 pod
    当成独立条目重复显示，也不要把 DECOY/NOISE 写成“热焰诱饵/箔条干扰”。
    """
    totals, order = {}, []
    for x in countermeasures or []:
        label = ENUM["countermeasure"].get(x.type, "未知")
        if label not in totals:
            totals[label] = 0
            order.append(label)
        try:
            totals[label] += int(x.amount)
        except (TypeError, ValueError):
            pass
    return [{"type": label, "amount": totals[label]} for label in order]


def loc(loc_msg):
    if loc_msg is None:
        return None
    return {"id": getattr(loc_msg, "id", ""), "name": getattr(loc_msg, "display_name", "")}


def has(msg, field):
    return msg.HasField(field) if msg is not None else False


# tracked_contract.details 按协议「每个 revision 只发送一次」，后续帧只带 revision。
# 客户端必须缓存上一次收到的 details，否则合约只会在 1 帧内闪现然后消失。
_contract_lock = threading.Lock()
_contract_cache: dict = {"revision": None, "details": None}


def reset_contract_cache():
    """重新连接/切换角色时清空缓存的追踪合约。"""
    with _contract_lock:
        _contract_cache["revision"] = None
        _contract_cache["details"] = None


def normalize(resp):
    """把官方 TelemetryStreamResponse 归一化为前端/界面友好字典。"""
    out = {
        "ts": time.time(),
        "header": {"seq": resp.header.sequence, "game_time": resp.header.game_time_unix_ms},
        "game": None, "actor": None, "vehicle": None, "weapons": None,
        "turret": None, "events": [], "force_feedback": None,
    }
    g = resp.game
    debug = None
    if has(g, "debug"):
        d = g.debug
        debug = {
            "fps": _r(d.fps, 1), "frame_ms": _r(d.frame_time_ms, 2),
            "main_ms": _r(d.main_thread_ms, 2), "render_ms": _r(d.render_thread_ms, 2),
            "gpu_ms": _r(d.gpu_ms, 2) if has(d, "gpu_ms") else None,
            "vram": {"used": d.vram.used_mb, "budget": d.vram.budget_mb} if has(d, "vram") else None,
            "net": {
                "ping": _r(d.network.ping_ms, 1), "loss": _r(d.network.packet_loss_percent, 2),
                "in_kbps": _r(d.network.bits_per_second_in / 1000, 1),
                "out_kbps": _r(d.network.bits_per_second_out / 1000, 1),
            } if has(d, "network") else None,
            "server": {
                "fps": _r(d.server.fps, 1), "min_ms": _r(d.server.min_frame_time_ms, 2),
                "max_ms": _r(d.server.max_frame_time_ms, 2), "hitch": d.server.hitch_count,
            } if has(d, "server") else None,
            "shard_id": d.shard_id if has(d, "shard_id") else None,
            "shard_name": d.shard_name if has(d, "shard_name") else None,
            "universe_time": d.universe_time_unix_ms if d.universe_time_unix_ms else None,
        }
    out["game"] = {
        "state": ENUM["game_state"].get(g.state, "未知"),
        "menu_open": g.menu_open, "mode": g.game_mode, "debug": debug,
    }

    a = resp.actor
    if a is not None and (a.HasField("vitals") or a.HasField("state")):
        v, s, e = a.vitals, a.state, a.environment
        # 保留消息级存在性，供只读界面区分「真实 0」与「未上报」。
        # 旧版归一化样本没有这些标记时，调用方按已上报处理以保持兼容。
        v_reported = a.HasField("vitals")
        s_reported = a.HasField("state")
        e_reported = a.HasField("environment")
        locinfo = None
        if has(s, "location"):
            locinfo = {
                "path": [_zh_place(x.display_name) for x in s.location.hierarchy],
                "hierarchy": [{"id": x.id, "name": _zh_place(x.display_name)}
                              for x in s.location.hierarchy],
                "jurisdiction": _zh_place(loc(s.location.jurisdiction)["name"]) if has(s.location, "jurisdiction") else "",
                "armistice": s.location.armistice_zone,
            }
        contract = None
        with _contract_lock:
            if has(s, "tracked_contract"):
                c = s.tracked_contract
                rev = int(c.revision)
                details = None
                if has(c, "details"):
                    dt = c.details
                    details = {
                        "id": dt.contract_id, "title": dt.title, "giver": dt.giver_name,
                        "objective": dt.current_objective.text if has(dt, "current_objective") else "",
                        "completed": dt.objectives_completed, "total": dt.objectives_total,
                        "ends_at": dt.ends_at_unix_ms if has(dt, "ends_at_unix_ms") else None,
                    }
                    _contract_cache["revision"] = rev
                    _contract_cache["details"] = details
                elif (_contract_cache["details"] is not None
                      and _contract_cache.get("revision") == rev):
                    # 详情只在 revision 首帧（或稍后一帧）出现；其余帧沿用缓存。
                    details = _contract_cache["details"]
                contract = {"revision": rev, "details": details,
                            "cached": details is not None and not has(c, "details")}
            else:
                # 字段整体缺席 = 当前没有追踪任何合约。
                _contract_cache["revision"] = None
                _contract_cache["details"] = None
        out["actor"] = {
            "reported": {"vitals": v_reported, "state": s_reported,
                         "environment": e_reported},
            "vitals": {
                "health": ring_gauge(v.health), "oxygen": ring_gauge(v.oxygen),
                "hunger": ring_gauge(v.hunger), "thirst": ring_gauge(v.thirst),
                "body_temperature": gauge(v.body_temperature),
                # 每个 Gauge 都是 proto optional；未上报时不要显示成 0%。
                "gauge_present": {
                    "health": has(v, "health"), "oxygen": has(v, "oxygen"),
                    "hunger": has(v, "hunger"), "thirst": has(v, "thirst"),
                    "body_temperature": has(v, "body_temperature"),
                },
                # 原始摄氏度用于按游戏面板规则截断显示（36.5→36）；gauge 仅保留 3 位小数。
                "body_temperature_raw": float(v.body_temperature.current),
                # 原值给界面按游戏面板规则截断（心率 60.657→60、气压 0.99996→1012）。
                "heart_rate": _r(v.heart_rate, 0), "heart_rate_raw": float(v.heart_rate),
                "gravity": _r(v.gravity, 2),
                "pressure": _r(v.pressure, 2), "pressure_raw": float(v.pressure),
                "intoxication": v.intoxication_level,
            },
            "state": {
                "locomotion": ENUM["locomotion"].get(s.locomotion, "未知"),
                "crew_role": ENUM["crew_role"].get(s.crew_role, "—"),
                "seat": s.seat_name, "uec": s.uec_balance,
                "operator_mode": ENUM["operator_mode"].get(s.operator_mode, "—") if has(s, "operator_mode") else "—",
                # 官方文档：operator_mode 只在就座时上报（proto optional）。区分“未上报”与“未知”很重要。
                "operator_mode_present": bool(has(s, "operator_mode")),
                "operator_mode_code": int(s.operator_mode) if has(s, "operator_mode") else None,
                "crime_stat": s.crime_stat, "player_name": s.player_name,
                "location": locinfo, "tracked_contract": contract,
            },
            "environment": {
                "external_temp": _r(e.external_temperature, 1),
                # 原始值用于与游戏内整数温度一致（20.999994→20，而不是先四舍五入成 21）。
                "external_temp_raw": float(e.external_temperature),
                "radiation": _r(e.ambient_radiation_rate, 3),
                "breathable": e.breathable_atmosphere,
            },
        }

    ship_class = ""
    v = resp.vehicle
    if v is not None and v.HasField("state"):
        st = v.state
        ship_class = st.class_name or ""
        flight = None
        if has(st, "flight"):
            f = st.flight
            fs, fi = f.state, f.instruments
            settings = {}
            for k, label in ENUM["ifcs"].items():
                # Message fields have presence: an absent Availability must stay
                # unknown, never become a false "disabled" switch.
                if has(f.settings, k):
                    av = getattr(f.settings, k)
                    settings[label] = {"enabled": av.enabled, "active": av.active}
            raw_radar = float(fi.radar_altitude)
            radar_ok = math.isfinite(raw_radar) and raw_radar < 1e30   # FLT_MAX = 深空无行星参考
            raw_alt = float(fi.altitude) if has(fi, "altitude") else None
            alt_ok = raw_alt is not None and math.isfinite(raw_alt) and raw_alt < 1e30
            flight = {
                "instruments_reported": has(f, "instruments"),
                "state": {
                    "landed": fs.is_landed,
                    "gear": ENUM["deployment"].get(fs.gear, "—") if has(fs, "gear") else "—",
                    "vtol": ENUM["deployment"].get(fs.vtol, "—") if has(fs, "vtol") else "—",
                    "transformation": ENUM["deployment"].get(fs.transformation, "—") if has(fs, "transformation") else "—",
                },
                "instruments": {
                    "speed": _r(fi.speed, 1), "hydrogen_fuel": _r(fi.hydrogen_fuel * 100, 1),
                    "quantum_fuel": _r(fi.quantum_fuel * 100, 1) if has(fi, "quantum_fuel") else None,
                    # SCU 换算用未四舍五入的原始比例，避免小油箱被 0.1% 的百分比精度抹平。
                    "fuel_scu": fuel_scu(st.class_name, float(fi.hydrogen_fuel) * 100.0,
                                         float(fi.quantum_fuel) * 100.0 if has(fi, "quantum_fuel") else None),
                    "g_meter": gauge(fi.g_meter) if has(fi, "g_meter") else None,
                    "boost": {
                        "engaged": fi.boost.engaged, "output": _r(fi.boost.output * 100, 1),
                        "reserves": _r(fi.boost.reserves * 100, 1), "critical": fi.boost.critical,
                        # 官方原始比例（0..1）：output=当前加力推力输出，reserves=剩余加力燃料。
                        "output_raw": float(fi.boost.output),
                        "reserves_raw": float(fi.boost.reserves),
                    },
                    "altitude": _r(raw_alt, 1) if alt_ok else None,
                    "radar_altitude": _r(raw_radar, 1) if radar_ok else None,
                    "vertical_speed": _r(fi.vertical_speed_indicator, 1),
                    "air_density": _r(fi.atmospheric_density, 4),
                    # 官方 heading 是“正下方行星的罗盘方位”，深空没有行星参考时游戏会一直重发最后一个值（冻结）。
                    # 社区实测：无行星时 altitude/radar_altitude 为 FLT_MAX；此时 heading 视为未上报，界面不显示假航向。
                    "heading": _r(fi.heading, 1) if radar_ok else None,
                },
                "settings": settings,
                "light_amplification": (bool(f.settings.flight_light_amplification)
                                        if has(f, "settings") else None),
            }
        ann = None
        if has(st, "annunciators"):
            ann = {ENUM["annunciator_names"][k]: ENUM["annunciator"].get(getattr(st.annunciators, k), "—")
                   for k in ENUM["annunciator_names"]}
        power = None
        if has(st, "power"):
            power = {label: getattr(st.power, k) for k, label in ENUM["power"].items()}
        shields = None
        if has(st, "shields"):
            faces = [_r(x * 100, 1) for x in st.shields.faces]
            shields = {"level": _r(st.shields.level * 100, 1), "faces": faces,
                       "faces_visual": [shield_visual(x) for x in faces]}
        qt = None
        if has(st, "quantum_travel"):
            q = st.quantum_travel
            dest = loc(q.destination) if has(q, "destination") else None
            qt = {
                "state": ENUM["qt_state"].get(q.state, "未知"),
                "state_code": int(q.state),
                "spool": _r(q.spool_ratio * 100, 1),
                "calibration": _r(q.calibration_ratio * 100, 1),
                "destination": _zh_place(dest["name"]) if dest else "",
                "destination_id": (dest or {}).get("id", ""),
                "eta": _r(q.eta_seconds, 1) if has(q, "eta_seconds") else None,
                "distance": _r(q.remaining_distance_m, 0) if has(q, "remaining_distance_m") else None,
            }
        out["vehicle"] = {
            "name": localization.display_name(st.name, st.class_name or "未知载具"),
            "name_raw": st.name,
            "class_name": st.class_name,
            "manufacturer": localization.manufacturer(st.manufacturer),
            "manufacturer_raw": st.manufacturer,
            "holo_image": ship_holo_image(st.class_name),
            "speed_profile": ship_speed_profile(st.class_name),
            "type": ENUM["vehicle_type"].get(st.type, "未知"),
            "lights": st.lights_enabled,
            "health": _r(st.health * 100, 1) if has(st, "health") else None,
            "doors": {
                "open": ENUM["door_open"].get(st.doors.open_state, "未知"),
                "lock": ENUM["door_lock"].get(st.doors.lock_state, "未知"),
            } if has(st, "doors") else None,
            "annunciators": ann, "proximity_alert": proximity_alert(ann),
            "power": power, "flight": flight,
            "shields": shields,
            "master_mode": {
                "mode": ENUM["master_mode"].get(st.master_mode.mode, "未知"),
                "spooled": st.master_mode.spooled,
            } if has(st, "master_mode") else None,
            "quantum_travel": qt,
        }

    if has(resp, "weapons"):
        w = resp.weapons
        ws = w.settings if has(w, "settings") else None
        out["weapons"] = {
            "preset_index": w.preset_index, "preset_name": w.preset_name,
            "gimbals_locked": ws.gimbals_locked if ws is not None else None,
            "staggered_fire": ws.staggered_fire if ws is not None else None,
            "settings": {
                "gimbals_locked": ws.gimbals_locked,
                "staggered_fire": ws.staggered_fire,
                "precision_lines": ws.precision_lines,
                "use_single_pips": ws.use_single_pips,
                "use_lag_pips": ws.use_lag_pips,
                "use_fading_pips": ws.use_fading_pips,
                "magnified_ui": ws.magnified_ui,
            } if ws is not None else None,
            "weapons": [
                {"name": x.name, "display": localization.weapon_name(x.name, ship_class=ship_class),
                 "powered": x.is_powered, "ready": x.ready_to_fire,
                 "preset": x.contained_in_preset} for x in w.weapons
            ],
            "countermeasures": countermeasure_totals(w.countermeasures),
        }
    out["events"] = [ENUM["event"].get(e.type, "未知事件") for e in resp.events.events]
    if has(resp, "turret"):
        out["turret"] = {"light_amplification": resp.turret.light_amplification}
    if has(resp, "force_feedback"):
        ff = resp.force_feedback
        def _axis(ax):
            return {"resistance": _r(ax.resistance, 3), "damping": _r(ax.damping, 3)}

        def _axes(ax):
            return {name: _axis(getattr(ax, name)) for name in ("x", "y", "z")}

        out["force_feedback"] = {
            "angular": _axes(ff.angular) if has(ff, "angular") else None,
            "linear": _axes(ff.linear) if has(ff, "linear") else None,
            "gunfire": _r(ff.gunfire, 3), "stick_shaker": _r(ff.stick_shaker, 3),
        }
    return out


def find_passphrase(explicit_path: str | None = None) -> tuple[str, str]:
    """只读扫描游戏 attributes.xml，提取 GameTelemetryPassphrase。"""
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path))
    else:
        # 1) 从运行中的 StarCitizen.exe 进程路径反推（兼容任意盘符与自定义安装目录）
        try:
            import ctypes, ctypes.wintypes as _wt
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.argtypes = [_wt.DWORD, _wt.BOOL, _wt.DWORD]
            k32.OpenProcess.restype = _wt.HANDLE
            k32.QueryFullProcessImageNameW.argtypes = [_wt.HANDLE, _wt.DWORD, _wt.LPWSTR, ctypes.POINTER(_wt.DWORD)]
            k32.QueryFullProcessImageNameW.restype = _wt.BOOL
            k32.CloseHandle.argtypes = [_wt.HANDLE]
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.EnumProcesses.argtypes = [ctypes.POINTER(ctypes.c_uint32), _wt.DWORD, ctypes.POINTER(_wt.DWORD)]
            psapi.EnumProcesses.restype = _wt.BOOL
            pids = (ctypes.c_uint32 * 512)()
            needed = ctypes.c_uint32()
            psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(needed))
            for i in range(min(needed.value // 4, 512)):
                h = k32.OpenProcess(0x1000, False, pids[i])  # PROCESS_QUERY_LIMITED_INFORMATION
                if not h:
                    continue
                try:
                    path_buf = ctypes.create_unicode_buffer(1024)
                    size = _wt.DWORD(1024)
                    if k32.QueryFullProcessImageNameW(h, 0, path_buf, ctypes.byref(size)):
                        exe = Path(path_buf.value)
                        if exe.name.lower() != "starcitizen.exe":
                            continue
                        # .../StarCitizen/<CHANNEL>/Bin64/StarCitizen.exe -> .../StarCitizen/<CHANNEL>
                        game = exe.parent.parent
                        if game.parent.name.lower() == "starcitizen":
                            for prof in game.glob("user/client/*/Profiles/*/attributes.xml"):
                                candidates.append(prof)
                            candidates.append(game / "USER/Client/0/Profiles/default/attributes.xml")
                finally:
                    k32.CloseHandle(h)
        except Exception:
            pass
        # 2) 固定候选路径（含 Program Files (x86)）
        for drive in ("C", "D", "E", "F", "G"):
            for pfx in ("Program Files", "Program Files (x86)", ""):
                base = f"{drive}:{('/' + pfx) if pfx else ''}/Roberts Space Industries/StarCitizen"
                for channel in ("LIVE", "PTU", "EPTU", "TECH-PREVIEW"):
                    candidates.append(
                        Path(f"{base}/{channel}/USER/Client/0/Profiles/default/attributes.xml"))
    for p in candidates:
        try:
            if not p.is_file():
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            m = re.search(r'GameTelemetryPassphrase"\s+value="([^"]+)"', text)
            if not m:
                m = re.search(r'GameTelemetryPassphrase\s*=\s*"([^"]+)"', text)
            if not m:
                m = re.search(r'GameTelemetryPassphrase\s*=\s*([^\s"<>]+)', text)
            if m:
                return m.group(1), str(p)
        except OSError:
            continue
    return "", ""


CHANNEL_OPTIONS = [
    # 忽略 HTTP(S)_PROXY 一类环境变量，确保始终直连本机回环遥测端口
    ("grpc.enable_http_proxy", 0),
    ("grpc.keepalive_time_ms", 10000),
]


def _channel(target: str):
    return grpc.insecure_channel(target, options=CHANNEL_OPTIONS)


class TelemetryCore:
    """后台采集线程：官方本地 gRPC → 归一化 JSON 字典回调。"""
    def __init__(self, host="127.0.0.1", port=2942, passphrase="",
                 attributes_path="", on_frame=None, on_status=None, on_actions=None):
        self.host, self.port = host, port
        self.passphrase = passphrase
        self.attributes_path = attributes_path
        self.on_frame, self.on_status, self.on_actions = on_frame, on_status, on_actions
        self.latest = None
        self.actions = []
        self.status = {"connected": False, "error": "", "passphrase_source": ""}
        self._stop = threading.Event()
        self._thread = None
        self._action_lock = threading.Lock()
        self._last_action_ts = 0.0

    def _emit_status(self, **kw):
        self.status.update(kw)
        if self.on_status:
            try:
                self.on_status(dict(self.status))
            except Exception:
                pass

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        ch = getattr(self, "_channel", None)
        if ch is not None:
            try:
                ch.close()
            except Exception:
                pass

    def restart(self):
        """停止旧线程（含关闭旧通道）后按当前配置重新建立连接。"""
        self.stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4.0)
        self._channel = None
        self.start()

    def is_alive(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def reconfigure(self, host=None, port=None, passphrase=None, attributes_path=None):
        changed = False
        for k, v in (("host", host), ("port", port), ("passphrase", passphrase),
                     ("attributes_path", attributes_path)):
            if v is not None and getattr(self, k) != v:
                setattr(self, k, v)
                changed = True
        if changed:
            self._emit_status(connected=False, error="")

    def _loop(self):
        while not self._stop.is_set():
            try:
                self._emit_status(connected=False)
                if not self.passphrase:
                    pw, src = find_passphrase(self.attributes_path or None)
                    if pw:
                        self.passphrase = pw
                        self._emit_status(passphrase_source=src)
                        print(f"[口令] 自动读取成功：{src}", flush=True)
                if not self.passphrase:
                    self._emit_status(error="未找到口令：游戏内开启 Game Telemetry 并复制口令，或在设置中填入")
                    time.sleep(2.0)
                    continue
                target = f"{self.host}:{self.port}"
                metadata = (("authorization", f"Bearer {self.passphrase}"),)
                with _channel(target) as ch:
                    self._channel = ch
                    stub = api_pb2_grpc.GameTelemetryServiceStub(ch)
                    try:
                        ar = stub.ListTriggerableActions(
                            api_pb2.ListTriggerableActionsRequest(), metadata=metadata, timeout=5)
                        self.actions = [{
                            "name": a.action_name, "category": a.category,
                            "category_zh": CATEGORY_ZH.get(a.category, a.category),
                            "label": ACTION_ZH.get(a.action_name, a.action_name),
                            "holdable": a.holdable,
                        } for a in ar.actions]
                        if self.on_actions:
                            self.on_actions(list(self.actions))
                        print(f"[动作] 已加载 {len(self.actions)} 个可触发动作", flush=True)
                    except grpc.RpcError as ex:
                        print(f"[动作] 列表失败：{ex.code().name}", flush=True)
                    self._emit_status(connected=True, error="")
                    print(f"[连接] 已连接 {target}", flush=True)
                    reset_contract_cache()   # 新连接：旧角色的追踪合约缓存不能复用
                    for resp in stub.TelemetryStream(
                            api_pb2.TelemetryStreamRequest(), metadata=metadata):
                        if self._stop.is_set():
                            break
                        data = normalize(resp)
                        self.latest = data
                        if self.on_frame:
                            self.on_frame(data)
            except grpc.RpcError as ex:
                if self._stop.is_set():
                    break
                code = ex.code().name
                if code == "UNAUTHENTICATED":
                    err = "口令无效或已被重新生成，请在游戏内复制新口令并更新"
                elif code == "UNAVAILABLE":
                    err = "游戏未开启遥测服务或尚未生成口令（Options > Comms, FOIP, VR & Head Tracking）"
                else:
                    err = f"gRPC {code}: {(ex.details() or '')[:120]}"
                self._emit_status(connected=False, error=err)
                time.sleep(2.0)
            except Exception as ex:  # noqa: BLE001
                self._emit_status(connected=False, error=f"连接异常：{ex}")
                time.sleep(2.0)

    def trigger(self, action_name: str, hold_ms: int = 0):
        if not self.passphrase:
            return {"ok": False, "message": "未设置遥测口令"}
        with self._action_lock:
            gap = time.time() - self._last_action_ts
            if gap < 0.15:
                return {"ok": False, "message": "本地限流：动作间隔过短"}
            self._last_action_ts = time.time()
        try:
            with _channel(f"{self.host}:{self.port}") as ch:
                stub = api_pb2_grpc.GameTelemetryServiceStub(ch)
                req = api_pb2.TriggerGameActionRequest(action_name=action_name)
                if hold_ms > 0:
                    req.hold_ms = hold_ms
                r = stub.TriggerGameAction(
                    req, metadata=(("authorization", f"Bearer {self.passphrase}"),), timeout=5)
                return {"ok": r.status == api_pb2.TRIGGER_GAME_ACTION_STATUS_OK,
                        "status": api_pb2.TriggerGameActionStatus.Name(r.status),
                        "message": r.message}
        except grpc.RpcError as ex:
            return {"ok": False, "status": ex.code().name, "message": str(ex.details() or "")}
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "message": str(ex)}
