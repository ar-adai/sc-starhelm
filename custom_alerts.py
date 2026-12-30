# -*- coding: utf-8 -*-
"""User-defined voice alert rules.

A rule watches one reported telemetry value, compares it with the player's
threshold/state and, on the transition from not-triggered to triggered,
produces one spoken message.  Rules never invent values for fields that are
absent in the frame.  All state and formatting is data-driven so the UI can
add/edit/preview rules without changing code.
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable

import i18n


def _dig(d, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _instr(d: dict, key: str):
    v = d.get("vehicle") or {}
    fl = v.get("flight") or {}
    if fl.get("instruments_reported") is False:
        return None
    return (fl.get("instruments") or {}).get(key)


def _pct(v):
    if isinstance(v, dict):
        v = v.get("pct", v.get("current"))
    return v


def _countermeasure(d: dict, kind: str):
    cms = ((d.get("weapons") or {}).get("countermeasures") or [])
    if not cms:
        return None
    return sum(int(c.get("amount") or 0) for c in cms if c.get("type") == kind)


def _state_bool(d, path, on, off):
    v = _dig(d, path)
    if v is None:
        return None
    return on if bool(v) else off


@dataclass(frozen=True)
class FieldDef:
    key: str
    label: str
    kind: str                 # "num" | "state"
    getter: Callable[[dict], Any]
    unit: str = ""
    digits: int = 1
    options: tuple[str, ...] = ()


FIELDS: tuple[FieldDef, ...] = (
    # ---- numeric ----
    FieldDef("shield_pct", "护盾", "num", lambda d: _dig(d, "vehicle.shields.level"), "%", 1),
    FieldDef("hull_pct", "船体", "num", lambda d: _dig(d, "vehicle.health"), "%", 1),
    FieldDef("hydrogen_pct", "氢燃料", "num", lambda d: _instr(d, "hydrogen_fuel"), "%", 1),
    FieldDef("quantum_pct", "量子燃料", "num", lambda d: _instr(d, "quantum_fuel"), "%", 1),
    FieldDef("boost_pct", "加力余量", "num",
             lambda d: (_instr(d, "boost") or {}).get("reserves"), "%", 1),
    FieldDef("gforce", "过载 G", "num",
             lambda d: (_instr(d, "g_meter") or {}).get("current"), " g", 2),
    FieldDef("speed", "航速", "num", lambda d: _instr(d, "speed"), " m/s", 1),
    FieldDef("altitude", "海拔", "num", lambda d: _instr(d, "altitude"), " m", 0),
    FieldDef("radar_altitude", "雷达离地", "num", lambda d: _instr(d, "radar_altitude"), " m", 1),
    FieldDef("vertical_speed", "垂直速度", "num",
             lambda d: _instr(d, "vertical_speed"), " m/s", 1),
    FieldDef("health_pct", "生命", "num",
             lambda d: _pct(_dig(d, "actor.vitals.health")), "%", 1),
    FieldDef("oxygen_pct", "血氧", "num",
             lambda d: _pct(_dig(d, "actor.vitals.oxygen")), "%", 1),
    FieldDef("hunger_pct", "食物", "num",
             lambda d: _pct(_dig(d, "actor.vitals.hunger")), "%", 1),
    FieldDef("thirst_pct", "水分", "num",
             lambda d: _pct(_dig(d, "actor.vitals.thirst")), "%", 1),
    FieldDef("heart_rate", "心率", "num",
             lambda d: _dig(d, "actor.vitals.heart_rate_raw")
             if _dig(d, "actor.vitals.heart_rate_raw") is not None
             else _dig(d, "actor.vitals.heart_rate"), " bpm", 0),
    FieldDef("body_temp", "体温", "num",
             lambda d: _dig(d, "actor.vitals.body_temperature_raw")
             if _dig(d, "actor.vitals.body_temperature_raw") is not None
             else _dig(d, "actor.vitals.body_temperature.current"), " °C", 1),
    FieldDef("radiation", "环境辐射", "num",
             lambda d: _dig(d, "actor.environment.radiation"), "", 3),
    FieldDef("ext_temp", "外部温度", "num",
             lambda d: _dig(d, "actor.environment.external_temp"), " °C", 1),
    FieldDef("decoy_count", "诱饵弹", "num",
             lambda d: _countermeasure(d, "诱饵弹"), " 枚", 0),
    FieldDef("noise_count", "噪声弹", "num",
             lambda d: _countermeasure(d, "噪声场"), " 枚", 0),
    FieldDef("uec", "信用点", "num", lambda d: _dig(d, "actor.state.uec"), " aUEC", 0),
    FieldDef("qt_spool_pct", "跃迁准备", "num",
             lambda d: _dig(d, "vehicle.quantum_travel.spool"), "%", 1),
    FieldDef("qt_calibration_pct", "校准进度", "num",
             lambda d: _dig(d, "vehicle.quantum_travel.calibration"), "%", 1),
    FieldDef("qt_eta", "量子预计到达", "num",
             lambda d: _dig(d, "vehicle.quantum_travel.eta"), " s", 1),
    FieldDef("qt_distance", "量子剩余距离", "num",
             lambda d: _dig(d, "vehicle.quantum_travel.distance"), " m", 0),
    # ---- state / enum ----
    FieldDef("qt_state", "量子状态", "state",
             lambda d: _dig(d, "vehicle.quantum_travel.state"),
             options=("关闭", "待机", "校准中", "跃迁中", "冷却中")),
    FieldDef("gear", "起落架", "state",
             lambda d: _dig(d, "vehicle.flight.state.gear"),
             options=("已收起", "展开中", "已展开", "收起中")),
    FieldDef("vtol", "VTOL", "state",
             lambda d: _dig(d, "vehicle.flight.state.vtol"),
             options=("已收起", "展开中", "已展开", "收起中")),
    FieldDef("doors_open", "舱门", "state",
             lambda d: _dig(d, "vehicle.doors.open"), options=("开启", "已关闭")),
    FieldDef("doors_lock", "门锁", "state",
             lambda d: _dig(d, "vehicle.doors.lock"), options=("未锁", "已锁")),
    FieldDef("lights", "外部灯光", "state",
             lambda d: _state_bool(d, "vehicle.lights", "已开", "已关"),
             options=("已开", "已关")),
    FieldDef("master_mode", "主模式", "state",
             lambda d: _dig(d, "vehicle.master_mode.mode"),
             options=("导航 NAV", "战斗 SCM", "未知")),
    FieldDef("operator_mode", "操作模式", "state",
             lambda d: _dig(d, "actor.state.operator_mode"),
             options=("未指定", "未激活", "飞行", "战斗", "炮塔", "导弹", "扫描",
                      "采矿", "量子导航", "加油", "打捞")),
    FieldDef("power_engines", "主引擎供电", "state",
             lambda d: _state_bool(d, "vehicle.power.主引擎", "开启", "关闭"),
             options=("开启", "关闭")),
    FieldDef("power_shields", "护盾供电", "state",
             lambda d: _state_bool(d, "vehicle.power.护盾发生器", "开启", "关闭"),
             options=("开启", "关闭")),
    FieldDef("power_weapons", "武器供电", "state",
             lambda d: _state_bool(d, "vehicle.power.武器", "开启", "关闭"),
             options=("开启", "关闭")),
    FieldDef("landed", "着陆状态", "state",
             lambda d: _state_bool(d, "vehicle.flight.state.landed", "已着陆", "未着陆"),
             options=("已着陆", "未着陆")),
)
FIELD_BY_KEY = {f.key: f for f in FIELDS}

NUMERIC_OPS = (
    ("lt", "低于 (<)"),
    ("le", "低于或等于 (≤)"),
    ("gt", "高于 (>)"),
    ("ge", "高于或等于 (≥)"),
)
STATE_OPS = (
    ("eq", "等于"),
    ("ne", "不等于"),
)


def ops_for(field_key: str) -> tuple[tuple[str, str], ...]:
    f = FIELD_BY_KEY.get(field_key)
    return NUMERIC_OPS if f and f.kind == "num" else STATE_OPS


def field_label(field_key: str) -> str:
    f = FIELD_BY_KEY.get(field_key)
    return i18n.tr(f.label) if f else field_key


def op_label(op: str) -> str:
    table = dict(NUMERIC_OPS + STATE_OPS)
    return i18n.tr(table.get(op, op))


def field_display(field_key: str, value: Any) -> tuple[str, str]:
    """Return (formatted value, unit) for a rule field."""
    f = FIELD_BY_KEY.get(field_key)
    if f is None or value is None:
        return ("—", "")
    if f.kind == "state":
        return (i18n.tr(str(value)), "")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return (str(value), i18n.tr(f.unit))
    if f.digits == 0:
        text = f"{int(round(number))}"
    else:
        text = f"{number:.{f.digits}f}".rstrip("0").rstrip(".")
    return (text, i18n.tr(f.unit))


def sample_value(field_key: str, rule: dict | None = None):
    if rule is not None and rule.get("value") is not None:
        return rule.get("value")
    f = FIELD_BY_KEY.get(field_key)
    if f is None:
        return None
    if f.kind == "state":
        return f.options[0] if f.options else ""
    return 0


def threshold_value(rule: dict):
    f = FIELD_BY_KEY.get(rule.get("field"))
    if f is None:
        return None
    if f.kind == "state":
        return str(rule.get("value") or "")
    try:
        return float(rule.get("value"))
    except (TypeError, ValueError):
        return None


def condition(field_key: str, op: str, threshold, actual) -> bool:
    f = FIELD_BY_KEY.get(field_key)
    if f is None or actual is None:
        return False
    if f.kind == "state":
        text = str(actual)
        wanted = str(threshold or "")
        return text == wanted if op == "eq" else text != wanted
    try:
        a, b = float(actual), float(threshold)
    except (TypeError, ValueError):
        return False
    return {"lt": a < b, "le": a <= b, "gt": a > b, "ge": a >= b}.get(op, False)


def sanitize_rules(raw) -> list[dict]:
    """Return valid, normalized rules; invalid entries are dropped safely."""
    out: list[dict] = []
    seen = set()
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        f = FIELD_BY_KEY.get(str(item.get("field") or ""))
        if f is None:
            continue
        op = str(item.get("op") or ("lt" if f.kind == "num" else "eq"))
        if op not in dict(ops_for(f.key)):
            continue
        if f.kind == "num":
            try:
                value = float(item.get("value"))
            except (TypeError, ValueError):
                continue
            if value != value or value in (float("inf"), float("-inf")):
                continue
        else:
            value = str(item.get("value") or "").strip()
            if not value:
                continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        if len(text) > 300:
            text = text[:300]
        name = str(item.get("name") or f.label).strip()[:80] or f.label
        try:
            cooldown = max(1, min(600, int(item.get("cooldown", 15))))
        except (TypeError, ValueError):
            cooldown = 15
        rid = str(item.get("id") or uuid.uuid4().hex[:12])
        if rid in seen:
            rid = uuid.uuid4().hex[:12]
        seen.add(rid)
        out.append({"id": rid, "name": name, "field": f.key, "op": op,
                    "value": value, "text": text, "cooldown": cooldown,
                    "enabled": bool(item.get("enabled", True))})
    return out


def format_text(rule: dict, actual=None) -> str:
    field = rule.get("field") or ""
    value = actual if actual is not None else threshold_value(rule)
    text_value, unit = field_display(field, value)
    message = str(rule.get("text") or "")
    message = message.replace("{value}", text_value).replace("{unit}", unit)
    message = message.replace("{name}", str(rule.get("name") or ""))
    return message


def describe_rule(rule: dict) -> str:
    f = FIELD_BY_KEY.get(rule.get("field") or "")
    if f is None:
        return str(rule.get("name") or "")
    threshold = threshold_value(rule)
    tv, unit = field_display(f.key, threshold)
    return f"{field_label(f.key)} {op_label(rule.get('op'))} {tv}{unit}"


class CustomAlertEngine:
    """Edge-triggered engine matching the shape used by alert_engine.Alerts."""

    def __init__(self, rules: list[dict] | None = None):
        self._rules: list[dict] = []
        self._active: dict[str, bool] = {}
        self._last: dict[str, float] = {}
        self.set_rules(rules)

    @property
    def rules(self) -> list[dict]:
        return [dict(r) for r in self._rules]

    def set_rules(self, rules: list[dict] | None, reset: bool = False):
        clean = sanitize_rules(rules)
        old_ids = {r["id"] for r in self._rules}
        self._rules = clean
        ids = {r["id"] for r in clean}
        for rid in list(self._active):
            if rid not in ids:
                self._active.pop(rid, None)
                self._last.pop(rid, None)
        for rid in ids:
            if rid not in old_ids or reset:
                self._active[rid] = False
                self._last.pop(rid, None)

    def reset(self):
        for rid in self._rules:
            self._active[rid["id"]] = False
            self._last.pop(rid["id"], None)

    def update(self, frame: dict | None, now: float | None = None):
        now = time.monotonic() if now is None else float(now)
        d = frame or {}
        out = []
        for rule in self._rules:
            rid = rule["id"]
            if not rule.get("enabled", True):
                self._active[rid] = False
                continue
            f = FIELD_BY_KEY.get(rule["field"])
            if f is None:
                continue
            actual = f.getter(d)
            if actual is None:
                # No telemetry for this condition: never treat missing as a hit.
                self._active[rid] = False
                continue
            hit = condition(rule["field"], rule["op"], threshold_value(rule), actual)
            if hit and not self._active.get(rid, False):
                last = self._last.get(rid, -1e18)
                if now - last >= max(0.0, float(rule.get("cooldown") or 0)):
                    out.append((f"custom:{rid}", format_text(rule, actual),
                                float(rule.get("cooldown") or 15)))
                    self._last[rid] = now
            self._active[rid] = bool(hit)
        return out
