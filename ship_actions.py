# -*- coding: utf-8 -*-
"""State-aware wrappers around the official TriggerGameAction whitelist.

Only actions returned by the game's ListTriggerableActions are ever selected.
The helpers do not inject keys, read game memory or emulate UI clicks.  State
checks are used to avoid blindly toggling a control that is already in the
requested state.  Missing/transitional telemetry fails closed.
"""
from __future__ import annotations

from typing import Any

import i18n

UNSET = object()


OPS: dict[str, dict[str, Any]] = {
    "doors_open": {
        "label": "舱门开关", "kind": "door_open",
        "actions": {True: ("v_toggle_all_doors",), False: ("v_toggle_all_doors",)},
    },
    "doors_lock": {
        "label": "门锁开关", "kind": "door_lock",
        "actions": {True: ("v_lock_all_doors", "v_toggle_all_doorlocks"),
                    False: ("v_unlock_all_doors", "v_toggle_all_doorlocks")},
    },
    "atc": {"label": "呼叫空管", "kind": "trigger", "actions": {None: ("v_atc_request",)}},
    "lights": {
        "label": "外部灯光", "kind": "lights",
        "actions": {True: ("v_lights",), False: ("v_lights",)},
    },
    "light_amp": {
        "label": "灯光增强", "kind": "light_amp",
        "actions": {True: ("v_light_amplification_toggle",),
                    False: ("v_light_amplification_toggle",)},
    },
    "gear": {
        "label": "起落架", "kind": "gear",
        "actions": {True: ("v_toggle_landing_system",), False: ("v_toggle_landing_system",)},
    },
    "ping": {"label": "扫描脉冲", "kind": "trigger", "actions": {None: ("v_invoke_ping",)}},
    "power_all": {
        "label": "总电源", "kind": "power_all",
        "actions": {True: ("v_power_toggle",), False: ("v_power_toggle",)},
    },
    "power_engines": {
        "label": "引擎供电", "kind": "power", "field": "主引擎",
        "actions": {True: ("v_power_toggle_thrusters",), False: ("v_power_toggle_thrusters",)},
    },
    "power_weapons": {
        "label": "武器供电", "kind": "power", "field": "武器",
        "actions": {True: ("v_power_toggle_weapons",), False: ("v_power_toggle_weapons",)},
    },
    "power_shields": {
        "label": "护盾供电", "kind": "power", "field": "护盾发生器",
        "actions": {True: ("v_power_toggle_shields",), False: ("v_power_toggle_shields",)},
    },
    "master_nav": {
        "label": "导航模式", "kind": "master", "fixed_target": "导航",
        "actions": {"导航": ("v_master_mode_set_nav",), "战斗": ("v_master_mode_set_scm",)},
    },
    "master_scm": {
        "label": "战斗模式", "kind": "master", "fixed_target": "战斗",
        "actions": {"导航": ("v_master_mode_set_nav",), "战斗": ("v_master_mode_set_scm",)},
    },
    "coupled": {
        "label": "耦合模式", "kind": "ifcs", "field": "耦合模式",
        "actions": {True: ("v_ifcs_vector_decoupling_toggle",),
                    False: ("v_ifcs_vector_decoupling_toggle",)},
    },
    "cruise": {
        "label": "巡航控制", "kind": "ifcs", "field": "巡航控制",
        "actions": {True: ("v_ifcs_throttle_swap_mode",),
                    False: ("v_ifcs_throttle_swap_mode",)},
    },
    "scan_target": {
        "label": "扫描目标", "kind": "trigger",
        "actions": {None: ("v_scanning_trigger_scan",)},
    },
    "target_hail": {
        "label": "呼叫目标", "kind": "trigger", "actions": {None: ("v_target_hail",)},
    },
    "starmap": {
        "label": "切换星图", "kind": "trigger", "actions": {None: ("v_starmap",)},
    },
    "mobiglas": {
        "label": "MobiGlas", "kind": "trigger", "actions": {None: ("mobiglas",)},
    },
    "flashlight": {
        "label": "手电筒", "kind": "trigger", "actions": {None: ("toggle_flashlight",)},
    },
    "helmet": {
        "label": "切换头盔", "kind": "trigger", "actions": {None: ("toggleEquipHelmet",)},
    },
    "vtol": {
        "label": "VTOL 切换", "kind": "vtol",
        "actions": {True: ("v_vtol_toggle",), False: ("v_vtol_toggle",)},
    },
    "transformation": {
        "label": "舰体变形", "kind": "transformation",
        "actions": {True: ("v_transform_deploy",), False: ("v_transform_retract",)},
    },
    "gimbal": {
        "label": "万向节解锁", "kind": "gimbal",
        "actions": {True: ("v_weapon_gimbals_state_toggle",),
                    False: ("v_weapon_gimbals_state_toggle",)},
    },
    "wpn_stagger": {
        "label": "交错射击", "kind": "weapon_setting", "field": "staggered_fire",
        "actions": {True: ("v_weapon_staggered_fire_toggle",),
                    False: ("v_weapon_staggered_fire_toggle",)},
    },
    "wpn_prec_lines": {
        "label": "精确瞄准线", "kind": "weapon_setting", "field": "precision_lines",
        "actions": {True: ("v_weapon_pip_prec_line_toggle",),
                    False: ("v_weapon_pip_prec_line_toggle",)},
    },
    "wpn_single_pip": {
        "label": "单准星模式", "kind": "weapon_setting", "field": "use_single_pips",
        "actions": {True: ("v_weapon_pip_combination_type_toggle",),
                    False: ("v_weapon_pip_combination_type_toggle",)},
    },
    "wpn_lag_pip": {
        "label": "滞后准星", "kind": "weapon_setting", "field": "use_lag_pips",
        "actions": {True: ("v_weapon_pip_toggle_lead_lag",),
                    False: ("v_weapon_pip_toggle_lead_lag",)},
    },
    "wpn_pip_fade": {
        "label": "准星淡出", "kind": "weapon_setting", "field": "use_fading_pips",
        "actions": {True: ("v_weapon_pip_fade_toggle",),
                    False: ("v_weapon_pip_fade_toggle",)},
    },
    "wpn_magnified": {
        "label": "武器界面放大", "kind": "weapon_setting", "field": "magnified_ui",
        "actions": {True: ("v_weapon_ui_scale_toggle",),
                    False: ("v_weapon_ui_scale_toggle",)},
    },
    "scan_focus_up": {
        "label": "扫描焦距 +", "kind": "trigger",
        "actions": {None: ("v_inc_scan_focus_level",)},
    },
    "scan_focus_down": {
        "label": "扫描焦距 -", "kind": "trigger",
        "actions": {None: ("v_dec_scan_focus_level",)},
    },
    "speed_limiter_up": {
        "label": "提高限速", "kind": "trigger",
        "actions": {None: ("v_ifcs_speed_limiter_up",)},
    },
    "speed_limiter_down": {
        "label": "降低限速", "kind": "trigger",
        "actions": {None: ("v_ifcs_speed_limiter_down",)},
    },
    "atc_loading": {
        "label": "申请装卸区", "kind": "trigger",
        "actions": {None: ("v_atc_loading_area_request",)},
    },
    "docking_request": {
        "label": "申请对接", "kind": "trigger",
        "actions": {None: ("v_toggle_docking_request",)},
    },
    "ifcs_esp": {
        "label": "ESP 瞄准辅助", "kind": "ifcs", "field": "ESP 瞄准辅助",
        "actions": {True: ("v_ifcs_toggle_esp",), False: ("v_ifcs_toggle_esp",)},
    },
    "ifcs_gravity": {
        "label": "重力补偿", "kind": "ifcs", "field": "重力补偿",
        "actions": {True: ("v_ifcs_gravity_compensation_toggle",),
                    False: ("v_ifcs_gravity_compensation_toggle",)},
    },
    "ifcs_g_safe": {
        "label": "G-Safe", "kind": "ifcs", "field": "G-Safe",
        "actions": {True: ("v_ifcs_toggle_gforce_safety",),
                    False: ("v_ifcs_toggle_gforce_safety",)},
    },
    "ifcs_speed_limiter": {
        "label": "限速器", "kind": "ifcs", "field": "限速器",
        "actions": {True: ("v_ifcs_speed_limiter_toggle",),
                    False: ("v_ifcs_speed_limiter_toggle",)},
    },
    "ifcs_proximity": {
        "label": "近距辅助", "kind": "ifcs", "field": "近距辅助",
        "actions": {True: ("v_ifcs_proximity_assist_toggle",),
                    False: ("v_ifcs_proximity_assist_toggle",)},
    },
    "ifcs_stability": {
        "label": "稳定辅助", "kind": "ifcs", "field": "稳定辅助",
        "actions": {True: ("v_ifcs_stability_toggle",), False: ("v_ifcs_stability_toggle",)},
    },
    "ifcs_core": {
        "label": "IFCS 核心", "kind": "ifcs", "field": "IFCS 核心",
        "actions": {True: ("v_ifcs_core_toggle",), False: ("v_ifcs_core_toggle",)},
    },
    "ifcs_wind": {
        "label": "风阻补偿", "kind": "ifcs", "field": "风阻补偿",
        "actions": {True: ("v_ifcs_wind_compensation_toggle",),
                    False: ("v_ifcs_wind_compensation_toggle",)},
    },
    "ifcs_command": {
        "label": "指令姿态", "kind": "ifcs", "field": "指令姿态",
        "actions": {True: ("v_ifcs_command_toggle",), False: ("v_ifcs_command_toggle",)},
    },
}


DEFAULT_BUTTONS = (
    "doors_lock", "doors_open", "atc", "lights", "gear", "ping",
)

# The configurable ship-control catalogue.  Order here is the storage order and
# the order shown on the dedicated "Ship Buttons" page.
BUTTON_CATALOG = (
    ("舱门与舱盖", ("doors_lock", "doors_open")),
    ("飞行与能源", ("gear", "vtol", "transformation", "lights", "light_amp",
                    "master_nav", "master_scm", "coupled", "cruise")),
    ("供电", ("power_engines", "power_weapons", "power_shields", "power_all")),
    ("IFCS 飞行辅助", ("ifcs_esp", "ifcs_gravity", "ifcs_g_safe",
                       "ifcs_speed_limiter", "ifcs_proximity", "ifcs_stability",
                       "ifcs_core", "ifcs_wind", "ifcs_command")),
    ("武器与扫描", ("gimbal", "wpn_stagger", "wpn_prec_lines", "wpn_single_pip",
                     "wpn_lag_pip", "wpn_pip_fade", "wpn_magnified",
                     "ping", "scan_target", "scan_focus_up", "scan_focus_down",
                     "speed_limiter_up", "speed_limiter_down")),
    ("通讯与工具", ("atc", "target_hail", "atc_loading", "docking_request",
                     "starmap", "mobiglas", "flashlight", "helmet")),
)
BUTTON_ORDER = tuple(op for _group, ops in BUTTON_CATALOG for op in ops)


def sanitize_button_list(raw) -> tuple[str, ...]:
    """Keep known operations in caller order and remove duplicates."""
    if raw is None:
        return tuple(op for op in DEFAULT_BUTTONS if op in OPS)
    if isinstance(raw, str):
        raw = [x.strip() for x in raw.split(",")]
    if not isinstance(raw, (list, tuple, set)):
        return tuple(op for op in DEFAULT_BUTTONS if op in OPS)
    out = []
    for op in raw:
        key = str(op)
        if key in OPS and key not in out:
            out.append(key)
    return tuple(out)


def button_groups() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """(group title, operations) using only operations present in OPS."""
    return tuple(
        (group, tuple(op for op in ops if op in OPS))
        for group, ops in BUTTON_CATALOG
    )


def op_label(op: str) -> str:
    return i18n.tr(str((OPS.get(op) or {}).get("label") or op))


def _vehicle(frame: dict) -> dict:
    return (frame or {}).get("vehicle") or {}


def _current(op: str, frame: dict) -> tuple[Any, str]:
    """Return (machine value, human value) or (None, '') when not reported."""
    spec = OPS[op]
    kind = spec["kind"]
    v = _vehicle(frame)
    if not v:
        return None, ""
    if kind == "door_open":
        st = (v.get("doors") or {}).get("open")
        if st not in ("开启", "已关闭"):
            return None, ""
        return st == "开启", st
    if kind == "door_lock":
        st = (v.get("doors") or {}).get("lock")
        if st not in ("已锁", "未锁"):
            return None, ""
        return st == "已锁", st
    if kind == "lights":
        st = v.get("lights")
        if st is None:
            return None, ""
        return bool(st), i18n.pick("已开" if st else "已关", "On" if st else "Off")
    if kind in ("gear", "vtol", "transformation"):
        st = ((v.get("flight") or {}).get("state") or {}).get(kind)
        if st not in ("已收起", "已展开", "展开中", "收起中"):
            return None, ""
        if st in ("展开中", "收起中"):
            return "transition", i18n.tr(st)
        return st == "已展开", i18n.tr(st)
    if kind == "power":
        p = v.get("power") or {}
        if spec["field"] not in p or p.get(spec["field"]) is None:
            return None, ""
        return bool(p[spec["field"]]), ""
    if kind == "power_all":
        p = v.get("power") or {}
        required = ("反应堆", "主引擎", "武器", "冷却", "生命维持",
                    "重力发生器", "传感器", "护盾发生器", "护盾发射器")
        if not p or any(k not in p or p.get(k) is None for k in required):
            return None, ""
        return all(bool(p[k]) for k in required), ""
    if kind == "light_amp":
        turret = frame.get("turret") or {}
        if isinstance(turret, dict) and turret.get("light_amplification") is not None:
            return bool(turret["light_amplification"]), ""
        amp = ((v.get("flight") or {}).get("light_amplification"))
        if amp is None:
            return None, ""
        return bool(amp), ""
    if kind == "master":
        st = ((v.get("master_mode") or {}).get("mode") or "")
        if st == "导航 NAV":
            return "导航", i18n.tr("导航模式")
        if st == "战斗 SCM":
            return "战斗", i18n.tr("战斗模式")
        return None, ""
    if kind == "ifcs":
        item = (((v.get("flight") or {}).get("settings") or {}).get(spec["field"]))
        if not isinstance(item, dict) or item.get("enabled") is None:
            return None, ""
        # Mirrors the official StarDeck State Toggle: the lamp is the pilot's
        # enabled setting, while `active` only says whether it is engaging now.
        return bool(item.get("enabled")), ""
    if kind == "gimbal":
        ws = (frame.get("weapons") or {}).get("settings") or {}
        st = ws.get("gimbals_locked")
        if st is None:
            return None, ""
        # Official StarDeck inverts this field: the key is lit when gimbals
        # are free to move, not when they are locked.
        return not bool(st), ""
    if kind == "weapon_setting":
        ws = (frame.get("weapons") or {}).get("settings") or {}
        field = spec["field"]
        if field not in ws or ws.get(field) is None:
            return None, ""
        return bool(ws[field]), ""
    return None, ""


def describe_state(op: str, frame: dict) -> str:
    """Short state suffix for the ship control buttons."""
    if OPS[op]["kind"] == "trigger":
        return ""
    cur, text = _current(op, frame)
    kind = OPS[op]["kind"]
    if cur is None or cur == "transition":
        return text or i18n.pick("未上报", "No data")
    if kind in ("gear", "vtol", "transformation"):
        return text
    if kind == "master":
        return str(cur)
    if kind == "door_lock":
        return i18n.pick("已锁" if cur else "未锁", "Locked" if cur else "Unlocked")
    if kind == "door_open":
        return i18n.pick("已开" if cur else "已关", "Open" if cur else "Closed")
    return i18n.pick("已开" if cur else "已关", "On" if cur else "Off")


def button_state(op: str, frame: dict | None) -> dict:
    """Describe the current telemetry-backed lamp state of a ship button.

    ``lit`` is True only when the reported state says the control is active.
    Momentary actions have no persistent state and return mode="momentary";
    callers may flash them briefly after a click, but never leave them lit.
    Missing or transitional telemetry is never reported as a confirmed on/off.
    """
    spec = OPS.get(op)
    if spec is None:
        return {"mode": "unknown", "lit": False, "detail": ""}
    kind = spec["kind"]
    if kind == "trigger":
        return {"mode": "momentary", "lit": False, "detail": ""}
    if not _vehicle(frame or {}):
        return {"mode": "unknown", "lit": False, "detail": ""}
    cur, text = _current(op, frame or {})
    if cur is None:
        return {"mode": "unknown", "lit": False, "detail": text}
    if cur == "transition":
        return {"mode": "transition", "lit": False, "detail": text}
    if kind == "master":
        fixed = spec.get("fixed_target")
        return {"mode": "stateful", "lit": cur == fixed, "detail": str(cur)}
    return {"mode": "stateful", "lit": bool(cur), "detail": text}


def resolve(op: str, frame: dict, available: set[str] | list[str] | None,
            target=UNSET) -> dict:
    """Resolve an operation to one currently authorized official action.

    Returns a dictionary with ok/noop/action/label/reason.  ``target`` is
    True/False for explicit commands, or omitted to toggle the current state.
    """
    spec = OPS.get(op)
    if spec is None:
        return {"ok": False, "noop": False, "action": "", "label": op,
                "reason": i18n.pick("不支持的指令", "Unsupported command")}
    label = i18n.tr(spec["label"])
    if target is UNSET:
        target = spec.get("fixed_target")
    if not _vehicle(frame):
        return {"ok": False, "noop": False, "action": "", "label": label,
                "reason": i18n.pick("未登舰", "Not in a vehicle")}
    avail = set(available or ())
    if available is None:
        return {"ok": False, "noop": False, "action": "", "label": label,
                "reason": i18n.pick("动作列表尚未上报", "Action list not reported yet")}
    kind = spec["kind"]
    if kind != "trigger":
        cur, text = _current(op, frame)
        if cur == "transition":
            return {"ok": False, "noop": False, "action": "", "label": label,
                    "reason": i18n.pick(f"{label}正在动作", f"{label} is moving")}
        if cur is None:
            return {"ok": False, "noop": False, "action": "", "label": label,
                    "reason": text or i18n.pick("状态未上报，已阻止盲目切换",
                                                "State not reported; toggle blocked")}
        if target is None:
            target = not bool(cur)
        if kind == "master" and target == "战斗":
            if not ((_vehicle(frame).get("master_mode") or {}).get("spooled")):
                return {"ok": False, "noop": False, "action": "", "label": label,
                        "reason": i18n.pick("主模式尚未就绪", "Master mode is not ready")}
        if kind == "master":
            if cur == target:
                return {"ok": True, "noop": True, "action": "", "label": label,
                        "reason": i18n.pick("已是目标状态", "Already in that state")}
        elif bool(cur) == bool(target):
            return {"ok": True, "noop": True, "action": "", "label": label,
                    "reason": i18n.pick("已是目标状态", "Already in that state")}
    key = target if kind != "trigger" else None
    candidates = spec.get("actions", {}).get(key, ())
    for act in candidates:
        if act in avail:
            return {"ok": True, "noop": False, "action": act, "label": label,
                    "reason": "", "target": (None if kind == "trigger" else target)}
    return {"ok": False, "noop": False, "action": "", "label": label,
            "reason": i18n.pick("游戏当前未提供此动作", "The game is not offering this action")}
