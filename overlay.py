# -*- coding: utf-8 -*-
"""始终置顶、鼠标穿透的遥测悬浮窗，以及它的配置页面。

悬浮窗是独立的 Qt.Tool 顶层窗口：
- 不接收鼠标事件：Qt.WindowTransparentForInput + WA_TransparentForMouseEvents，
  显示后再补上 Win32 WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE；
- 不抢焦点：WindowDoesNotAcceptFocus + ShowWithoutActivating + SWP_NOACTIVATE；
- 定时重新置顶并重新确认扩展样式，避免被游戏/其他置顶窗口压住；
- 只由主界面配置页修改内容、角落、边距、字号与不透明度，自身没有可点击控件。

显示值全部来自当前真实遥测帧。未上报的项目直接跳过；所有选中项都没有值时隐藏。
"""
from __future__ import annotations

import ctypes
import math
import sys
import time

from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSizePolicy, QSpinBox,
                               QVBoxLayout, QWidget)

import i18n
import core
import theme as T
from pages import Panel
from theme import font


# ---------------------------------------------------------------------------
# 可选项目与默认值
# ---------------------------------------------------------------------------
_GROUP_ORDER = (
    "人物体征", "人物环境", "角色位置", "合约", "舰船", "飞行仪表", "飞行状态",
    "电源系统", "IFCS", "护盾与告警", "武器与对抗", "量子航行", "游戏与性能",
    "事件与力反馈",
)

# Every row is (key, label, group, getter).  The getter is responsible for
# returning formatted text (or (text, tone)) only when that exact field was
# actually reported.  No getter invents a zero for an absent optional field.
_ITEM_SPECS = []


def _def(key: str, label: str, group: str, getter):
    _ITEM_SPECS.append((key, label, group, getter))


def _dig(d, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _path_getter(path: str, formatter, tone: str = "text"):
    def get(d):
        try:
            value = _dig(d, path)
        except Exception:
            return None
        if value is None or value == "":
            return None
        try:
            text = formatter(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if text is None or text == "":
            return None
        return str(text), tone
    return get


def _num(path: str, digits: int = 1, suffix: str = "", prefix: str = "", tone: str = "text"):
    def fmt(v):
        return f"{prefix}{float(v):.{digits}f}{suffix}"
    return _path_getter(path, fmt, tone)


def _int(path: str, suffix: str = "", tone: str = "text"):
    return _path_getter(path, lambda v: f"{int(v)}{suffix}", tone)


def _text(path: str, suffix: str = "", tone: str = "text"):
    return _path_getter(path, lambda v: f"{v}{suffix}", tone)


def _flag(path: str, on: str = "是", off: str = "否", tone: str = "text"):
    return _path_getter(path, lambda v: on if v else off, tone)


def _pct(path: str, digits: int = 1):
    def get(d):
        try:
            value = _dig(d, path)
        except Exception:
            return None
        if value is None:
            return None
        try:
            return _pct1(value), _pct_tone(value)
        except (TypeError, ValueError):
            return None
    return get


def _fmt_text(value, digits: int = 1, suffix: str = "") -> str | None:
    if value is None or value == "":
        return None
    try:
        return f"{float(value):.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return str(value) + suffix


def _gauge_or_none(d, path: str):
    return _dig(d, path)


def _vital_getter(field: str):
    def get(d):
        actor = d.get("actor") or {}
        vit = actor.get("vitals") or {}
        reported = actor.get("reported") or {}
        present = vit.get("gauge_present") or {}
        if not reported.get("vitals", True) or not present.get(field, True):
            return None
        pct = _gauge_pct(vit.get(field))
        if pct is None:
            return None
        pct_n = core.gauge_floor(vit.get(field))
        return _pct_int(pct_n if pct_n is not None else pct), _pct_tone(pct)
    return get


def _instrument_getter(key: str, formatter, tone="text"):
    def get(d):
        v = d.get("vehicle") or {}
        fl = v.get("flight") or {}
        if not v or fl.get("instruments_reported") is False:
            return None
        ins = fl.get("instruments") or {}
        value = ins.get(key)
        if value is None:
            return None
        try:
            text = formatter(ins, value)
        except (TypeError, ValueError, KeyError):
            return None
        return (text, tone) if text is not None else None
    return get


def _arr_getter(path: str, index: int, formatter, tone: str = "text"):
    def get(d):
        arr = _dig(d, path)
        if not isinstance(arr, (list, tuple)) or len(arr) <= index:
            return None
        try:
            text = formatter(arr[index])
        except (TypeError, ValueError):
            return None
        return (text, tone) if text is not None else None
    return get


def _dict_getter(path: str, key: str, formatter=None):
    def get(d):
        obj = _dig(d, path)
        if not isinstance(obj, dict) or key not in obj or obj[key] is None:
            return None
        value = obj[key]
        return formatter(value) if formatter else value
    return get


def _ifcs_getter(label: str):
    def get(d):
        item = _dig(d, f"vehicle.flight.settings.{label}")
        if not isinstance(item, dict):
            return None
        if item.get("active"):
            return i18n.pick("启用中", "Active"), "good"
        if item.get("enabled"):
            return i18n.pick("待命", "Standby"), "muted"
        return i18n.pick("关闭", "Off"), "text"
    return get


def _ann_getter(label: str):
    def get(d):
        value = _dig(d, f"vehicle.annunciators.{label}")
        if value is None or value == "—":
            return None
        if value == "正常":
            tone = "good"
        elif value == "关机":
            tone = "muted"
        elif value in ("轻微闪烁", "轻微常亮"):
            tone = "gold"
        else:
            tone = "bad"
        return i18n.tr(value), tone
    return get


def _contract_details(d):
    tr = _dig(d, "actor.state.tracked_contract") or {}
    return tr.get("details") if isinstance(tr, dict) else None


def _contract_getter(field: str):
    def get(d):
        det = _contract_details(d)
        if not isinstance(det, dict):
            return None
        if field == "progress":
            return f"{int(det.get('completed') or 0)} / {int(det.get('total') or 0)}", "text"
        if field == "ends":
            ends = det.get("ends_at")
            if not ends:
                return None
            rem = max(0, int(float(ends) / 1000 - time.time()))
            hh, mm, ss = rem // 3600, rem % 3600 // 60, rem % 60
            text = (f"{hh}:{mm:02d}:{ss:02d}" if hh else f"{mm}:{ss:02d}")
            return text, ("warn" if rem < 300 else "cyan")
        value = det.get(field)
        if value is None or value == "":
            return None
        return str(value), "text"
    return get


def _event_getter(d):
    evs = d.get("events") or []
    if not evs:
        return None
    return i18n.tr(str(evs[-1])), "gold"


def _ff_axes_getter(axis: str, component: str, quantity: str):
    def get(d):
        item = _dig(d, f"force_feedback.{axis}.{component}.{quantity}")
        if item is None:
            return None
        return f"{float(item):.3f}", "text"
    return get


def _weapon_getter(index: int):
    def get(d):
        ws = ((d.get("weapons") or {}).get("weapons") or [])
        if len(ws) <= index:
            return None
        w = ws[index] or {}
        name = w.get("display") or w.get("name") or "—"
        state = (i18n.pick("就绪", "Ready") if w.get("ready")
                 else (i18n.pick("通电", "Powered") if w.get("powered")
                       else i18n.pick("离线", "Offline")))
        tone = "good" if w.get("ready") else ("muted" if w.get("powered") else "warn")
        return f"{name} · {i18n.tr(state)}", tone
    return get


def _fmt_heading(_ins, value):
    return f"{float(value):.0f}°"


def _fmt_altitude(_ins, value):
    return f"{float(value):.0f} m"


def _fmt_meters(_ins, value):
    return f"{float(value):.1f} m"


def _fmt_speed(_ins, value):
    return i18n.pick(f"{float(value):.1f} 米/秒", f"{float(value):.1f} m/s")


def _fmt_kmh(_ins, value):
    return f"{float(value):.1f} m/s"


def _fmt_density(_ins, value):
    return f"{float(value):.4f} kg/m³"


def _fmt_boost(_ins, value):
    return f"{float(value):.1f}%"


def _fmt_gforce(_ins, value):
    return f"{float(value):.2f} g"


def _fmt_gforce_max(_ins, value):
    return f"{float(value):.2f} g"


def _fmt_air(_ins, value):
    return f"{float(value):.4f} kg/m³"


def _build_specs():
    # ---- person vitals ----
    for key, label in (
        ("health", "生命"), ("oxygen", "血氧"), ("hunger", "食物"),
        ("thirst", "水分"), ("body_temp", "体温"),
    ):
        _def(key, label, "人物体征", _vital_getter(key))

    def drug_get(d):
        actor = d.get("actor") or {}
        vit = actor.get("vitals") or {}
        if not (actor.get("reported") or {}).get("vitals", True):
            return None
        drug = vit.get("intoxication")
        if drug is None:
            return None
        try:
            level = max(0, min(3, int(drug)))
        except (TypeError, ValueError):
            return None
        tone = "text" if level == 0 else ("gold" if level == 1 else ("warn" if level == 2 else "bad"))
        return i18n.pick(f"{level} 级", f"Level {level}"), tone
    _def("drug", "药物浓度", "人物体征", drug_get)

    def heart_get(d):
        actor = d.get("actor") or {}
        vit = actor.get("vitals") or {}
        if not (actor.get("reported") or {}).get("vitals", True):
            return None
        hr = vit.get("heart_rate_raw")
        if hr is None:
            hr = vit.get("heart_rate")
        if hr is None:
            return None
        try:
            n = int(float(hr))
        except (TypeError, ValueError):
            return None
        return i18n.pick(f"{n} 次/分钟", f"{n} bpm"), "text"
    _def("heart_rate", "心率", "人物体征", heart_get)
    _def("gravity", "重力", "人物体征",
         _num("actor.vitals.gravity", 2, " G"))
    _def("pressure", "气压", "人物体征", lambda d: (
        f"{core.pressure_hpa(_dig(d, 'actor.vitals.pressure_raw'))} HPA"
        if _dig(d, "actor.vitals.pressure_raw") is not None
        and core.pressure_hpa(_dig(d, "actor.vitals.pressure_raw")) is not None
        else None))

    # ---- environment / role / location ----
    _def("ext_temp", "外部温度", "人物环境",
         _num("actor.environment.external_temp", 1, " °C"))
    _def("radiation", "环境辐射", "人物环境",
         _num("actor.environment.radiation", 3))
    _def("breathable", "可呼吸大气", "人物环境",
         _flag("actor.environment.breathable", i18n.pick("是", "Yes"), i18n.pick("否", "No")))
    _def("player_name", "玩家", "角色位置",
         _text("actor.state.player_name"))
    _def("uec", "信用点", "角色位置", lambda d: (
        f"{int(float(_dig(d, 'actor.state.uec'))):,} aUEC"
        if _dig(d, "actor.state.uec") is not None else None))
    _def("locomotion", "移动状态", "角色位置",
         _text("actor.state.locomotion"))
    _def("crew_role", "机组角色", "角色位置",
         _text("actor.state.crew_role"))
    _def("seat", "座位", "角色位置",
         _text("actor.state.seat"))
    _def("operator_mode", "操作模式", "角色位置",
         _text("actor.state.operator_mode"))
    _def("crime_stat", "犯罪等级", "角色位置",
         _int("actor.state.crime_stat"))

    def location_get(d):
        path = _dig(d, "actor.state.location.path")
        if not isinstance(path, (list, tuple)) or not path:
            return None
        return " / ".join(str(x) for x in path if x), "text"
    _def("location", "当前位置", "角色位置", location_get)
    _def("jurisdiction", "司法管辖", "角色位置",
         _text("actor.state.location.jurisdiction"))
    _def("armistice", "停火区", "角色位置",
         _flag("actor.state.location.armistice", i18n.pick("是", "Yes"), i18n.pick("否", "No")))

    # ---- tracked contract ----
    _def("contract_title", "合约标题", "合约",
         _contract_getter("title"))
    _def("contract_giver", "合约发布方", "合约",
         _contract_getter("giver"))
    _def("contract_objective", "当前目标", "合约",
         _contract_getter("objective"))
    _def("contract_progress", "合约进度", "合约",
         _contract_getter("progress"))
    _def("contract_ends", "合约剩余时间", "合约",
         _contract_getter("ends"))
    _def("contract_id", "合约编号", "合约",
         _contract_getter("id"))

    # ---- ship identity ----
    _def("ship_name", "舰船名称", "舰船",
         _text("vehicle.name"))
    _def("ship_class", "舰船型号", "舰船",
         _text("vehicle.class_name"))
    _def("ship_manufacturer", "制造商", "舰船",
         _text("vehicle.manufacturer"))
    _def("vehicle_type", "载具类型", "舰船",
         _text("vehicle.type"))
    _def("ship_lights", "外部灯光", "舰船",
         _flag("vehicle.lights", i18n.pick("已开", "On"), i18n.pick("已关", "Off")))
    _def("hull", "船体", "舰船", _pct("vehicle.health"))
    _def("doors_open", "舱门", "舰船",
         _text("vehicle.doors.open"))
    _def("doors_lock", "门锁", "舰船",
         _text("vehicle.doors.lock"))
    _def("master_mode", "主模式", "舰船",
         _text("vehicle.master_mode.mode"))
    _def("master_spooled", "主模式就绪", "舰船",
         _flag("vehicle.master_mode.spooled", i18n.pick("是", "Yes"), i18n.pick("否", "No")))
    _def("shield", "护盾", "护盾与告警", _pct("vehicle.shields.level"))

    # ---- flight instruments / state ----
    _def("speed", "航速", "飞行仪表",
         _instrument_getter("speed", _fmt_speed, "cyan"))
    _def("hydrogen", "氢燃料", "飞行仪表",
         _instrument_getter("hydrogen_fuel", lambda _i, v: _pct1(v),
                            "text"))
    _def("quantum", "量子燃料", "飞行仪表",
         _instrument_getter("quantum_fuel", lambda _i, v: _pct1(v), "text"))
    _def("boost", "加力余量", "飞行仪表", _instrument_getter(
        "boost", lambda _i, v: f"{float((v or {}).get('reserves')):.1f}%"
        if (v or {}).get("reserves") is not None else None, "text"))
    _def("boost_output", "加力输出", "飞行仪表", _instrument_getter(
        "boost", lambda _i, v: f"{float((v or {}).get('output')):.1f}%"
        if (v or {}).get("output") is not None else None, "cyan"))
    _def("gforce", "过载 G", "飞行仪表", _instrument_getter(
        "g_meter", lambda _i, v: _fmt_gforce(_i, (v or {}).get("current"))
        if (v or {}).get("current") is not None else None, "text"))
    _def("gforce_max", "过载量程", "飞行仪表", _instrument_getter(
        "g_meter", lambda _i, v: _fmt_gforce_max(_i, (v or {}).get("max"))
        if (v or {}).get("max") is not None else None, "muted"))
    _def("heading", "航向", "飞行仪表",
         _instrument_getter("heading", _fmt_heading, "text"))
    _def("altitude", "海拔", "飞行仪表",
         _instrument_getter("altitude", _fmt_altitude, "text"))
    _def("radar_altitude", "雷达离地", "飞行仪表",
         _instrument_getter("radar_altitude", _fmt_meters, "text"))
    _def("vertical_speed", "垂直速度", "飞行仪表",
         _instrument_getter("vertical_speed", _fmt_speed, "text"))
    _def("air_density", "大气密度", "飞行仪表",
         _instrument_getter("air_density", _fmt_density, "text"))
    _def("gear", "起落架", "飞行状态",
         _text("vehicle.flight.state.gear"))
    _def("vtol", "VTOL", "飞行状态",
         _text("vehicle.flight.state.vtol"))
    _def("transformation", "舰体变形", "飞行状态",
         _text("vehicle.flight.state.transformation"))
    _def("landed", "着陆状态", "飞行状态",
         _flag("vehicle.flight.state.landed", i18n.pick("已着陆", "Landed"),
               i18n.pick("未着陆", "Airborne")))

    # ---- power ----
    for key, label, path in (
        ("power_reactor", "反应堆供电", "powerplants"),
        ("power_engines", "主引擎供电", "engines"),
        ("power_weapons", "武器供电", "weapons"),
        ("power_coolers", "冷却供电", "coolers"),
        ("power_life_support", "生命维持供电", "life_support"),
        ("power_gravity", "重力发生器供电", "gravity_generators"),
        ("power_sensors", "传感器供电", "sensors"),
        ("power_shield_gen", "护盾发生器供电", "shield_generators"),
        ("power_shield_emit", "护盾发射器供电", "shield_emitters"),
    ):
        _def(key, label, "电源系统", _flag(
            f"vehicle.power.{path}", i18n.pick("在线", "Online"),
            i18n.pick("离线", "Offline")))

    # ---- IFCS ----
    for key, label in (
        ("ifcs_coupled", "耦合模式"), ("ifcs_esp", "ESP 瞄准辅助"),
        ("ifcs_gravity", "重力补偿"), ("ifcs_g_safe", "G-Safe"),
        ("ifcs_cruise", "巡航控制"), ("ifcs_speed_limiter", "限速器"),
        ("ifcs_proximity", "近距辅助"), ("ifcs_proximity_landing", "着陆近距辅助"),
        ("ifcs_stability", "稳定辅助"), ("ifcs_core", "IFCS 核心"),
        ("ifcs_wind", "风阻补偿"), ("ifcs_command", "指令姿态"),
    ):
        _def(key, label, "IFCS", _ifcs_getter(label))

    # ---- shield faces and annunciators ----
    for i in range(4):
        _def(f"shield_face_{i + 1}", f"护盾面 {i + 1}", "护盾与告警",
             _arr_getter("vehicle.shields.faces", i, lambda v: _pct1(v)))
    for key, label in (
        ("pwr", "动力告警"), ("wpn", "武器告警"), ("thr", "推进告警"),
        ("shld", "护盾告警"), ("cool", "冷却告警"), ("qdrv", "量子告警"),
        ("radr", "雷达告警"), ("prox", "近距告警"), ("hit", "受击告警"),
        ("misl", "导弹告警"),
    ):
        _def(f"ann_{key}", label, "护盾与告警", _ann_getter(label))

    # ---- weapons ----
    _def("wpn_preset", "武器预设", "武器与对抗",
         _text("weapons.preset_name"))
    _def("wpn_ready", "武器就绪数", "武器与对抗", lambda d: _count_weapons(d, "ready"))
    _def("wpn_powered", "武器通电数", "武器与对抗", lambda d: _count_weapons(d, "powered"))
    _def("wpn_ws", "万向节锁定", "武器与对抗",
         _flag("weapons.settings.gimbals_locked", i18n.pick("已锁", "Locked"),
               i18n.pick("未锁", "Free")))
    _def("wpn_stagger", "交错射击", "武器与对抗",
         _flag("weapons.settings.staggered_fire", i18n.pick("已开", "On"),
               i18n.pick("已关", "Off")))
    _def("wpn_decoy", "诱饵弹", "武器与对抗", lambda d: _cm_amount(d, "诱饵弹"))
    _def("wpn_noise", "噪声场", "武器与对抗", lambda d: _cm_amount(d, "噪声场"))
    for i in range(8):
        _def(f"weapon_{i + 1}", f"武器 {i + 1}", "武器与对抗", _weapon_getter(i))
    _def("turret_light", "炮塔增亮", "武器与对抗",
         _flag("turret.light_amplification"))

    # ---- quantum ----
    _def("qt_state", "量子状态", "量子航行",
         _text("vehicle.quantum_travel.state"))
    _def("qt_spool", "跃迁准备", "量子航行",
         _num("vehicle.quantum_travel.spool", 1, "%"))
    _def("qt_calibration", "校准进度", "量子航行",
         _num("vehicle.quantum_travel.calibration", 1, "%"))
    _def("qt_destination", "量子目标", "量子航行",
         _text("vehicle.quantum_travel.destination"))
    _def("qt_eta", "预计到达", "量子航行",
         _num("vehicle.quantum_travel.eta", 1, " 秒"))
    _def("qt_distance", "剩余距离", "量子航行",
         _num("vehicle.quantum_travel.distance", 0, " m"))

    # ---- debug / network / game ----
    _def("seq", "遥测序号", "游戏与性能",
         _int("header.seq"))
    _def("game_time", "游戏时间", "游戏与性能",
         _text("header.game_time"))
    _def("game_state", "游戏状态", "游戏与性能",
         _text("game.state"))
    _def("game_menu", "菜单打开", "游戏与性能",
         _flag("game.menu_open", i18n.pick("是", "Yes"), i18n.pick("否", "No")))
    _def("game_mode", "游戏模式", "游戏与性能",
         _text("game.mode"))
    _def("debug_fps", "游戏帧率", "游戏与性能",
         _num("game.debug.fps", 1, " fps"))
    _def("debug_frame_ms", "帧耗时", "游戏与性能",
         _num("game.debug.frame_ms", 2, " ms"))
    _def("debug_main_ms", "主线程耗时", "游戏与性能",
         _num("game.debug.main_ms", 2, " ms"))
    _def("debug_render_ms", "渲染线程耗时", "游戏与性能",
         _num("game.debug.render_ms", 2, " ms"))
    _def("debug_gpu_ms", "GPU 耗时", "游戏与性能",
         _num("game.debug.gpu_ms", 1, " ms"))
    _def("debug_vram", "显存", "游戏与性能", lambda d: (
        f"{int((_dig(d, 'game.debug.vram') or {}).get('used', 0))} / "
        f"{int((_dig(d, 'game.debug.vram') or {}).get('budget', 0))} MB"
        if _dig(d, "game.debug.vram") else None))
    _def("debug_ping", "网络延迟", "游戏与性能",
         _num("game.debug.net.ping", 1, " ms"))
    _def("debug_loss", "丢包率", "游戏与性能",
         _num("game.debug.net.loss", 2, "%"))
    _def("debug_in", "入站流量", "游戏与性能",
         _num("game.debug.net.in_kbps", 1, " kbps"))
    _def("debug_out", "出站流量", "游戏与性能",
         _num("game.debug.net.out_kbps", 1, " kbps"))
    _def("debug_server_fps", "服务器帧率", "游戏与性能",
         _num("game.debug.server.fps", 1, " fps"))
    _def("debug_server_min", "服务器最小帧时", "游戏与性能",
         _num("game.debug.server.min_ms", 1, " ms"))
    _def("debug_server_max", "服务器最大帧时", "游戏与性能",
         _num("game.debug.server.max_ms", 1, " ms"))
    _def("debug_hitch", "服务器卡顿次数", "游戏与性能",
         _int("game.debug.server.hitch"))
    _def("debug_shard", "分片", "游戏与性能", lambda d:
         _dig(d, "game.debug.shard_name") or _dig(d, "game.debug.shard_id") or None)
    _def("debug_universe", "宇宙时间", "游戏与性能",
         _text("game.debug.universe_time"))
    _def("events_latest", "最近事件", "事件与力反馈", _event_getter)
    for axis, label in (("angular", "角反馈"), ("linear", "线反馈")):
        for comp in ("x", "y", "z"):
            for quantity, qlabel, qkey in (("resistance", "阻力", "res"),
                                           ("damping", "阻尼", "damp")):
                _def(f"ff_{axis}_{comp}_{qkey}", f"{label} {comp.upper()} {qlabel}",
                     "事件与力反馈", _ff_axes_getter(axis, comp, quantity))
    _def("ff_gunfire", "开火反馈", "事件与力反馈",
         _num("force_feedback.gunfire", 3))
    _def("ff_stick_shaker", "摇杆震动", "事件与力反馈",
         _num("force_feedback.stick_shaker", 3))


def _count_weapons(d, flag):
    ws = ((d.get("weapons") or {}).get("weapons") or [])
    if not ws:
        return None
    n = sum(1 for w in ws if w.get(flag))
    return f"{n} / {len(ws)}", "good" if n else "muted"


def _cm_amount(d, label):
    cms = ((d.get("weapons") or {}).get("countermeasures") or [])
    if not cms:
        return None
    total = sum(int(c.get("amount") or 0) for c in cms if c.get("type") == label)
    return str(total), "warn" if total <= 3 else "text"


_build_specs()

OVERLAY_ITEMS = tuple((key, label) for key, label, _group, _getter in _ITEM_SPECS)
ITEM_LABELS = dict(OVERLAY_ITEMS)
ITEM_KEYS = tuple(k for k, _ in OVERLAY_ITEMS)
ITEM_GROUPS = tuple(
    (group, tuple(key for key, _label, g, _getter in _ITEM_SPECS if g == group))
    for group in _GROUP_ORDER
)
_ITEM_GETTERS = {key: getter for key, _label, _group, getter in _ITEM_SPECS}
CORNERS = (
    ("top_left", "左上"),
    ("top_right", "右上"),
    ("bottom_left", "左下"),
    ("bottom_right", "右下"),
)
CORNER_KEYS = tuple(k for k, _ in CORNERS)
DEFAULT_ITEMS = ("health", "oxygen", "heart_rate", "speed", "hydrogen", "quantum")

FONT_MIN, FONT_MAX = 9, 24
OPACITY_MIN, OPACITY_MAX = 35, 100
MARGIN_MIN, MARGIN_MAX = 0, 1000


def default_config() -> dict:
    return {
        "overlay_enabled": False,
        "overlay_items": list(DEFAULT_ITEMS),
        "overlay_corner": "top_right",
        "overlay_margin_x": 28,
        "overlay_margin_y": 110,
        "overlay_font_size": 13,
        "overlay_opacity": 88,
    }


def _bounded_int(value, default: int, lo: int, hi: int) -> int:
    try:
        v = int(value)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, v))


def sanitize_config(cfg: dict | None) -> dict:
    """把配置里的悬浮窗字段清洗成可安全使用的值；缺省字段用默认值。"""
    cfg = cfg if isinstance(cfg, dict) else {}
    out = default_config()
    if "overlay_enabled" in cfg:
        out["overlay_enabled"] = bool(cfg.get("overlay_enabled"))
    raw_items = cfg.get("overlay_items")
    if isinstance(raw_items, (list, tuple, set)):
        selected = {str(x) for x in raw_items}
        # 保持界面中的固定顺序，并自动丢弃未知或重复的项目。
        out["overlay_items"] = [k for k in ITEM_KEYS if k in selected]
    corner = str(cfg.get("overlay_corner") or out["overlay_corner"])
    out["overlay_corner"] = corner if corner in CORNER_KEYS else out["overlay_corner"]
    out["overlay_margin_x"] = _bounded_int(
        cfg.get("overlay_margin_x"), out["overlay_margin_x"], MARGIN_MIN, MARGIN_MAX)
    out["overlay_margin_y"] = _bounded_int(
        cfg.get("overlay_margin_y"), out["overlay_margin_y"], MARGIN_MIN, MARGIN_MAX)
    out["overlay_font_size"] = _bounded_int(
        cfg.get("overlay_font_size"), out["overlay_font_size"], FONT_MIN, FONT_MAX)
    out["overlay_opacity"] = _bounded_int(
        cfg.get("overlay_opacity"), out["overlay_opacity"], OPACITY_MIN, OPACITY_MAX)
    return out


# ---------------------------------------------------------------------------
# 遥测 → 悬浮窗行
# ---------------------------------------------------------------------------
def _gauge_pct(value) -> float | None:
    if not isinstance(value, dict):
        return None
    pct = value.get("pct")
    try:
        return None if pct is None else float(pct)
    except (TypeError, ValueError):
        return None


def _pct_int(pct) -> str | None:
    if pct is None:
        return None
    try:
        # 与游戏人物面板一致：整数百分比直接截断，不四舍五入。
        return f"{int(float(pct))}%"
    except (TypeError, ValueError):
        return None


def _pct1(value) -> str | None:
    if value is None:
        return None
    try:
        s = f"{float(value):.1f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return None
    return f"{s}%"


def _pct_tone(pct, warn: float = 40.0, bad: float = 20.0) -> str:
    if pct is None:
        return "text"
    try:
        p = float(pct)
    except (TypeError, ValueError):
        return "text"
    if p <= bad:
        return "bad"
    if p <= warn:
        return "warn"
    return "text"


def _fmt_whole(value) -> str | None:
    """与游戏面板一致：正数截断到整数，不先四舍五入。"""
    try:
        return str(int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return None


def build_rows(d: dict | None, selected: list[str] | tuple[str, ...] | None = None) -> list[tuple]:
    """Return [(source label, formatted value, semantic tone)].

    Only fields actually reported by the current real telemetry frame appear;
    selecting an item never synthesises a zero or placeholder value.
    """
    d = d if isinstance(d, dict) else {}
    sel = set(selected) if selected is not None else set(ITEM_KEYS)
    found: dict[str, tuple[str, str]] = {}
    for key in ITEM_KEYS:
        if key not in sel:
            continue
        getter = _ITEM_GETTERS.get(key)
        if getter is None:
            continue
        try:
            out = getter(d)
        except Exception:  # noqa: BLE001 - one malformed field must not blank the overlay
            continue
        if out is None:
            continue
        if isinstance(out, tuple):
            text, tone = out[0], (out[1] if len(out) > 1 else "text")
        else:
            text, tone = out, "text"
        text = str(text) if text is not None else ""
        if not text:
            continue
        found[key] = (text, tone or "text")
    return [(ITEM_LABELS[k], found[k][0], found[k][1]) for k in ITEM_KEYS if k in found]


# ---------------------------------------------------------------------------
# 高对比度复选框：深色主题下默认的 Fusion 未勾选方框几乎看不见
# ---------------------------------------------------------------------------
class OverlayCheckBox(QCheckBox):
    """方框始终清晰可见、整行可点击的 QCheckBox。

    仍继承 QCheckBox，因此键盘操作、焦点、无障碍勾选状态与 Toggle 动作都保留；
    只重写绘制与命中区域，解决默认指示器在深色主题下不可辨认的问题。
    """

    def __init__(self, text: str, parent=None, box_size: int = 18):
        super().__init__(text, parent)
        self._box_size = int(box_size)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(self._box_size + 11)
        self.setFocusPolicy(Qt.StrongFocus)
        T.register_repaint(self)

    def hitButton(self, pos):  # noqa: N802
        # 整行都可点击；默认命中区域可能只覆盖文字与其左侧的小图标。
        return self.isEnabled() and self.rect().contains(pos)

    def enterEvent(self, e):  # noqa: N802
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):  # noqa: N802
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        enabled = self.isEnabled()
        hover = enabled and self.underMouse()

        if hover:
            p.setPen(Qt.NoPen)
            p.setBrush(T.alpha(T.CYAN, 18))
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 5.0, 5.0)

        box = float(self._box_size)
        bx = 2.0
        by = (h - box) / 2.0
        rect = QRectF(bx + 0.5, by + 0.5, box - 1.0, box - 1.0)
        accent = QColor(T.CYAN_B)
        if not enabled:
            accent = QColor(T.DIM)
        if self.isChecked():
            p.setPen(QPen(accent, 1.2))
            p.setBrush(accent)
            p.drawRoundedRect(rect, 4.0, 4.0)
            mark = QColor(T.BLACK) if accent.lightness() > 145 else QColor("#F4FAFF")
            pen = QPen(mark, max(2.0, box * 0.14), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            path = QPainterPath()
            path.moveTo(bx + box * 0.22, by + box * 0.53)
            path.lineTo(bx + box * 0.42, by + box * 0.72)
            path.lineTo(bx + box * 0.79, by + box * 0.28)
            p.drawPath(path)
        else:
            p.setBrush(T.alpha(T.BG0, 238))
            p.setPen(QPen(T.alpha(accent, 255 if hover else 165), 1.5 if hover else 1.2))
            p.drawRoundedRect(rect, 4.0, 4.0)

        tx = bx + box + 10.0
        txt = i18n.tr(self.text())
        if self.hasFocus():
            p.setPen(QPen(T.alpha(T.CYAN_B, 150), 1.0, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 4.0, 4.0)
        p.setFont(self.font())
        p.setPen(QPen(T.TEXT if enabled else T.DIM))
        fm = QFontMetricsF(self.font())
        shown = fm.elidedText(txt, Qt.ElideRight, max(0.0, w - tx - 2.0))
        p.drawText(QRectF(tx, 0.0, w - tx - 2.0, float(h)),
                   int(Qt.AlignLeft | Qt.AlignVCenter), shown)
        p.end()


# ---------------------------------------------------------------------------
# Windows 原生置顶 / 鼠标穿透样式
# ---------------------------------------------------------------------------
_WIN32 = sys.platform == "win32"
if _WIN32:
    _USER32 = ctypes.WinDLL("user32", use_last_error=True)
    _GET_LONG = getattr(_USER32, "GetWindowLongPtrW", _USER32.GetWindowLongW)
    _SET_LONG = getattr(_USER32, "SetWindowLongPtrW", _USER32.SetWindowLongW)
    _LONG_PTR = ctypes.c_ssize_t
    _GET_LONG.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _GET_LONG.restype = _LONG_PTR
    _SET_LONG.argtypes = [ctypes.c_void_p, ctypes.c_int, _LONG_PTR]
    _SET_LONG.restype = _LONG_PTR
    _USER32.SetWindowPos.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    _USER32.SetWindowPos.restype = ctypes.c_int

    _GWL_EXSTYLE = -20
    _WS_EX_TRANSPARENT = 0x00000020
    _WS_EX_TOPMOST = 0x00000008
    _WS_EX_TOOLWINDOW = 0x00000080
    _WS_EX_APPWINDOW = 0x00040000
    _WS_EX_LAYERED = 0x00080000
    _WS_EX_NOACTIVATE = 0x08000000
    _HWND_TOPMOST = ctypes.c_void_p(-1)
    _SWP_NOSIZE = 0x0001
    _SWP_NOMOVE = 0x0002
    _SWP_NOACTIVATE = 0x0010
    _SWP_FRAMECHANGED = 0x0020
    _SWP_NOOWNERZORDER = 0x0200
    _SWP_NOSENDCHANGING = 0x0400
    _BASE_OVERLAY_STYLE = (_WS_EX_LAYERED | _WS_EX_NOACTIVATE
                           | _WS_EX_TOOLWINDOW | _WS_EX_TOPMOST)


class OverlayWindow(QWidget):
    """无边框、置顶的遥测信息窗；默认完全鼠标穿透，拖动模式临时接收鼠标。"""

    position_changed = Signal(dict)
    drag_mode_changed = Signal(bool)

    def __init__(self, parent=None):
        flags = (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                 | Qt.WindowDoesNotAcceptFocus)
        # Windows 下不使用 Qt.WindowTransparentForInput：它会继续屏蔽鼠标事件，
        # 使“临时拖动”无法接收鼠标。Windows 默认穿透完全由 Win32
        # WS_EX_TRANSPARENT 负责，拖动模式再临时移除该样式。
        if sys.platform != "win32":
            flags |= Qt.WindowTransparentForInput
        super().__init__(parent, flags)
        self.setObjectName("starhelmOverlay")
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setFocusPolicy(Qt.NoFocus)
        self.setMouseTracking(False)
        self.setWindowTitle("StarHelm Overlay")
        self.setToolTip("")

        self._enabled = False
        self._items: tuple[str, ...] = tuple(DEFAULT_ITEMS)
        self._corner = "top_right"
        self._margin_x = 28
        self._margin_y = 110
        self._font_size = 13
        self._opacity = 88
        self._last_frame: dict | None = None
        self._rows: list[tuple] = []
        self._layout: dict = {}
        self._screen_rect = QRect()
        self._draggable = False
        self._dragging = False
        self._drag_moved = False
        self._drag_offset = QPoint()
        self._drag_start = QPoint()

        self._top_timer = QTimer(self)
        self._top_timer.setInterval(1500)
        self._top_timer.timeout.connect(self._reassert_topmost)
        self._drag_timer = QTimer(self)
        self._drag_timer.setSingleShot(True)
        self._drag_timer.setInterval(30000)
        self._drag_timer.timeout.connect(self._auto_lock_drag)

        T.register_repaint(self)

    # -- 配置 ---------------------------------------------------------------
    def apply_config(self, cfg: dict | None):
        c = sanitize_config(cfg)
        self._enabled = c["overlay_enabled"]
        self._items = tuple(c["overlay_items"])
        self._corner = c["overlay_corner"]
        self._margin_x = c["overlay_margin_x"]
        self._margin_y = c["overlay_margin_y"]
        self._font_size = c["overlay_font_size"]
        self._opacity = c["overlay_opacity"]
        try:
            self.setWindowOpacity(self._opacity / 100.0)
        except Exception:  # noqa: BLE001 - 极少数窗口系统不支持整体透明度时保持全不透明
            pass
        if not self._enabled:
            self.hide()
            return
        if self._last_frame is not None:
            self.update_frame(self._last_frame)
        if self.isVisible():
            self._ensure_native()

    # -- 遥测 ---------------------------------------------------------------
    def update_frame(self, d: dict | None):
        self._last_frame = d if isinstance(d, dict) else {}
        if not self._enabled:
            self.hide()
            return
        rows = build_rows(self._last_frame, self._items)
        self._rows = rows
        if not rows:
            self.hide()
            return
        self._relayout()
        self.update()
        if not self.isVisible():
            self._apply_native_style()
            self.show()

    def clear(self):
        """回到待机/断流时调用：隐藏并丢弃旧帧，避免在下次连上时闪现过期数据。"""
        self._last_frame = None
        self._rows = []
        self.hide()

    def shown_count(self) -> int:
        return len(self._rows)

    # -- 临时拖动模式 -------------------------------------------------------
    def is_draggable(self) -> bool:
        return bool(self._draggable)

    def set_draggable(self, on: bool):
        """临时解锁/锁定拖动。

        解锁期间移除 WS_EX_TRANSPARENT 并允许鼠标事件；松开拖动或 30 秒无操作后
        自动重新锁定，避免玩家忘记关闭而挡住游戏点击。
        """
        on = bool(on)
        if on and not self.isVisible():
            on = False
        if on == self._draggable:
            if on:
                self._drag_timer.start()
            return
        self._draggable = on
        self._dragging = False
        self._drag_moved = False
        self.setAttribute(Qt.WA_TransparentForMouseEvents, not on)
        self.setCursor(Qt.SizeAllCursor if on else Qt.ArrowCursor)
        if on:
            self._drag_timer.start()
        else:
            self._drag_timer.stop()
        self._apply_native_style()
        self.update()
        if self.isVisible() and self._rows:
            self._relayout()
        self.drag_mode_changed.emit(on)

    def _auto_lock_drag(self):
        if self._draggable and not self._dragging:
            self.set_draggable(False)

    def _position_to_corner(self) -> dict | None:
        scr = QGuiApplication.primaryScreen()
        if scr is None:
            return None
        rect = scr.geometry()
        if not rect.isValid():
            return None
        w, h = self.width(), self.height()
        cx, cy = self.x() + w / 2.0, self.y() + h / 2.0
        left = cx < rect.left() + rect.width() / 2.0
        top = cy < rect.top() + rect.height() / 2.0
        corner = ("top_" if top else "bottom_") + ("left" if left else "right")
        if left:
            mx = self.x() - rect.left()
        else:
            mx = rect.right() - (self.x() + w) + 1
        if top:
            my = self.y() - rect.top()
        else:
            my = rect.bottom() - (self.y() + h) + 1
        mx = max(MARGIN_MIN, min(MARGIN_MAX, int(round(mx))))
        my = max(MARGIN_MIN, min(MARGIN_MAX, int(round(my))))
        return {
            "overlay_corner": corner,
            "overlay_margin_x": mx,
            "overlay_margin_y": my,
        }

    # -- 鼠标 ---------------------------------------------------------------
    # 默认穿透由 Win32 WS_EX_TRANSPARENT 保证；只有临时拖动模式接收鼠标。
    def mousePressEvent(self, e):  # noqa: N802
        if not self._draggable or e.button() != Qt.LeftButton:
            e.ignore()
            return
        self._dragging = True
        self._drag_moved = False
        self._drag_start = e.globalPosition().toPoint()
        self._drag_offset = self._drag_start - self.pos()
        self._drag_timer.stop()
        self.setCursor(Qt.ClosedHandCursor)
        e.accept()

    def mouseReleaseEvent(self, e):  # noqa: N802
        if not self._draggable or not self._dragging or e.button() != Qt.LeftButton:
            e.ignore()
            return
        self._dragging = False
        if self._drag_moved:
            self._drag_moved = False
            fields = self._position_to_corner()
            if fields:
                self._corner = fields["overlay_corner"]
                self._margin_x = fields["overlay_margin_x"]
                self._margin_y = fields["overlay_margin_y"]
            self.set_draggable(False)
            if fields:
                self.position_changed.emit(fields)
        else:
            self._drag_moved = False
            self.setCursor(Qt.SizeAllCursor)
            self._drag_timer.start()
        e.accept()

    def mouseDoubleClickEvent(self, e):  # noqa: N802
        if self._draggable and e.button() == Qt.LeftButton:
            self.mousePressEvent(e)
        else:
            e.ignore()

    def mouseMoveEvent(self, e):  # noqa: N802
        if not self._draggable or not self._dragging:
            e.ignore()
            return
        gp = e.globalPosition().toPoint()
        if not self._drag_moved:
            if (gp - self._drag_start).manhattanLength() < 4:
                e.accept()
                return
            self._drag_moved = True
        scr = QGuiApplication.primaryScreen()
        if scr is None:
            e.accept()
            return
        rect = scr.geometry()
        target = gp - self._drag_offset
        x = max(rect.left(), min(target.x(), rect.right() - self.width() + 1))
        y = max(rect.top(), min(target.y(), rect.bottom() - self.height() + 1))
        if self.pos() != QPoint(x, y):
            self.move(x, y)
        e.accept()

    def wheelEvent(self, e):  # noqa: N802
        e.ignore()

    # -- 原生窗口 -----------------------------------------------------------
    def _hwnd(self) -> int:
        try:
            return int(self.winId())
        except Exception:
            return 0

    def native_style_info(self) -> dict:
        """调试/验证用：返回当前 Win32 扩展样式。非 Windows 返回空字典。"""
        if not _WIN32:
            return {}
        hwnd = self._hwnd()
        if not hwnd:
            return {}
        style = int(_GET_LONG(ctypes.c_void_p(hwnd), _GWL_EXSTYLE))
        return {
            "hwnd": hwnd,
            "exstyle": style,
            "click_through": bool(style & _WS_EX_TRANSPARENT),
            "layered": bool(style & _WS_EX_LAYERED),
            "no_activate": bool(style & _WS_EX_NOACTIVATE),
            "tool_window": bool(style & _WS_EX_TOOLWINDOW),
            "topmost": bool(style & _WS_EX_TOPMOST),
        }

    def _apply_native_style(self) -> bool:
        if not _WIN32:
            return False
        hwnd = self._hwnd()
        if not hwnd:
            return False
        hptr = ctypes.c_void_p(hwnd)
        style = int(_GET_LONG(hptr, _GWL_EXSTYLE))
        new_style = (style | _BASE_OVERLAY_STYLE) & ~_WS_EX_APPWINDOW
        if self._draggable:
            new_style &= ~_WS_EX_TRANSPARENT
        else:
            new_style |= _WS_EX_TRANSPARENT
        if new_style != style:
            ctypes.set_last_error(0)
            _SET_LONG(hptr, _GWL_EXSTYLE, new_style)
        # SetWindowPos 设置 HWND_TOPMOST，SWP_NOACTIVATE 保证绝不抢焦点。
        # 切换穿透样式时必须 SWP_FRAMECHANGED，否则命中测试可能使用缓存样式。
        flags = (_SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOACTIVATE
                 | _SWP_NOOWNERZORDER | _SWP_NOSENDCHANGING)
        if new_style != style:
            flags |= _SWP_FRAMECHANGED
        ok = bool(_USER32.SetWindowPos(hptr, _HWND_TOPMOST, 0, 0, 0, 0, flags))
        return ok

    def _ensure_native(self):
        if not self.isVisible():
            return
        self._apply_native_style()
        try:
            self.setWindowOpacity(self._opacity / 100.0)
        except Exception:
            pass

    def _reassert_topmost(self):
        if not self.isVisible():
            return
        self._apply_native_style()
        # 分辨率/主屏幕变化时重新贴角；不会激活窗口。
        try:
            scr = QGuiApplication.primaryScreen()
            rect = scr.geometry() if scr is not None else QRect()
        except Exception:
            rect = QRect()
        if rect != self._screen_rect:
            self._relayout()

    def showEvent(self, e):  # noqa: N802
        super().showEvent(e)
        self._top_timer.start()
        # Qt 在真正显示时可能重写扩展样式：立即补一次，并在一个事件循环后再补一次。
        QTimer.singleShot(0, self._ensure_native)
        QTimer.singleShot(80, self._ensure_native)

    def hideEvent(self, e):  # noqa: N802
        self._top_timer.stop()
        super().hideEvent(e)
        if self._draggable:
            self.set_draggable(False)

    # -- 布局与绘制 ---------------------------------------------------------
    @staticmethod
    def _text_w(f, text) -> float:
        return QFontMetricsF(f).horizontalAdvance(i18n.tr(str(text)))

    def _metrics(self):
        fs = self._font_size
        return {
            "pad": max(10, int(round(fs * 0.92))),
            "title_h": max(18, int(round(fs * 1.55))),
            "row_h": max(21, int(round(fs * 1.78))),
            "footer_h": max(15, int(round(fs * 1.28))),
            "sep": max(6, int(round(fs * 0.50))),
            "label_gap": max(16, int(round(fs * 1.45))),
            "col_gap": max(14, int(round(fs * 1.10))),
            "title_font": font(fs, 600, spacing=0.5),
            "label_font": font(max(8, fs - 1.0), 500),
            "value_font": font(fs, 600, digit=True),
            "footer_font": font(max(8, fs - 4.0), 400),
        }

    def _footer_text(self) -> str:
        return "拖动模式 · 松开后自动锁定" if self._draggable else "鼠标穿透 · 置顶"

    def _measure(self, rows: list[tuple], cols: int) -> dict:
        m = self._metrics()
        n = len(rows)
        per = int(math.ceil(n / float(cols)))
        chunks = [rows[i * per:(i + 1) * per] for i in range(cols)]
        chunks = [c for c in chunks if c]
        label_w = max((self._text_w(m["label_font"], lab) for lab, _, _ in rows), default=0.0)
        col_widths = []
        for chunk in chunks:
            # 给数值区一个最小宽度，避免 99% ↔ 100% 之类的位数变化让整窗宽度来回跳动。
            vw = max(62.0, max((self._text_w(m["value_font"], val) for _, val, _ in chunk),
                               default=0.0))
            col_widths.append(label_w + m["label_gap"] + vw)
        cols_n = len(chunks)
        content_w = (sum(col_widths) + m["col_gap"] * max(0, cols_n - 1)
                     if cols_n else 0.0)
        title_w = self._text_w(m["title_font"], "实时遥测") + 16.0
        footer_w = self._text_w(m["footer_font"], self._footer_text())
        max_rows = max((len(c) for c in chunks), default=0)
        w = max(176.0, title_w, footer_w, content_w) + m["pad"] * 2
        h = (m["pad"] * 2 + m["title_h"] + m["sep"] * 2
             + m["row_h"] * max_rows + m["footer_h"])
        # 宽度按 4px 取整，减少数值末位变化时窗口边缘的轻微抖动。
        w = int(math.ceil(w / 4.0) * 4)
        return {**m, "cols": cols_n, "chunks": chunks, "col_widths": col_widths,
                "label_w": label_w, "width": w, "height": int(round(h)),
                "screen_max_w": 0, "screen_max_h": 0}

    def _best_layout(self, rows: list[tuple]) -> dict:
        scr = QGuiApplication.primaryScreen()
        rect = scr.geometry() if scr is not None else QRect()
        self._screen_rect = rect
        max_w = max(100, rect.width() - self._margin_x - 8) if rect.isValid() else 400
        max_h = max(100, rect.height() - self._margin_y - 8) if rect.isValid() else 400
        best = None
        # With the complete telemetry catalogue selected, a small font may still
        # need several narrow columns on a 1080p display.  Allow up to 8 and pick
        # the smallest column count that fits both width and height.
        max_cols = max(1, min(8, len(rows)))
        for cols in range(1, max_cols + 1):
            m = self._measure(rows, cols)
            m["screen_max_w"] = max_w
            m["screen_max_h"] = max_h
            if m["height"] <= max_h and m["width"] <= max_w:
                return m
            overflow = max(m["width"] / float(max_w), m["height"] / float(max_h))
            if best is None or overflow < best[0]:
                best = (overflow, m)
        return best[1] if best else self._measure(rows, 1)

    def _relayout(self):
        if not self._rows:
            return
        scr = QGuiApplication.primaryScreen()
        if scr is None:
            return
        rect = scr.geometry()
        self._screen_rect = rect
        m = self._best_layout(self._rows)
        self._layout = m
        w, h = m["width"], m["height"]
        # 极端小屏/超大边距时至少把窗口限制在屏幕内；文字会由 draw_text 自动省略。
        w = min(w, max(120, rect.width()))
        h = min(h, max(80, rect.height()))
        if self.size() != QSize(w, h):
            self.setFixedSize(w, h)
        m["width"], m["height"] = w, h
        if self._dragging:
            # 拖动中不要被每秒 20 帧的遥测更新拉回锚点。
            return

        mx, my = self._margin_x, self._margin_y
        if self._corner in ("top_left", "bottom_left"):
            x = rect.left() + mx
        else:
            x = rect.right() - w - mx + 1
        if self._corner in ("top_left", "top_right"):
            y = rect.top() + my
        else:
            y = rect.bottom() - h - my + 1
        # 边距超过屏幕时也保持整窗可见。
        x = max(rect.left(), min(x, rect.right() - w + 1))
        y = max(rect.top(), min(y, rect.bottom() - h + 1))
        if self.pos() != QPoint(x, y):
            self.move(x, y)

    def _tone_color(self, tone: str) -> QColor:
        return {
            "good": T.GREEN, "warn": T.ORANGE, "bad": T.RED,
            "cyan": T.CYAN_B, "gold": T.GOLD, "muted": T.MUTED,
        }.get(tone, T.TEXT)

    def paintEvent(self, e):  # noqa: N802
        if not self._rows or not self._layout:
            return
        m = self._layout
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)

        # 半透明深色卡片；透明圆角之外由 WA_TranslucentBackground 透出游戏画面。
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 12.0, 12.0)
        p.fillPath(path, T.alpha(T.BG0, 242))
        border_color = T.alpha(T.GOLD, 225) if self._draggable else T.alpha(T.CYAN_B, 105)
        p.setPen(QPen(border_color, 1.4 if self._draggable else 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

        pad = m["pad"]
        x = float(pad)
        y = float(pad)

        # 标题与实时指示点
        title_y = y + (m["title_h"] - m["title_font"].pixelSize()) / 2.0
        led_color = T.GOLD if self._draggable else T.CYAN_B
        T.paint_led(p, x + 3.5, y + m["title_h"] / 2.0, 3.0, led_color, True, True)
        T.draw_text(p, QRectF(x + 13.0, y, w - x * 2 - 13.0, m["title_h"]),
                    "实时遥测", m["title_font"], T.MUTED)

        y += m["title_h"] + m["sep"] * 0.45
        p.setPen(QPen(T.alpha(T.LINE_HI, 140), 1.0))
        p.drawLine(QPoint(pad, int(round(y))), QPoint(w - pad, int(round(y))))
        y += m["sep"] * 0.55

        x = float(pad)
        rows_y = y
        for ci, chunk in enumerate(m["chunks"]):
            cw = m["col_widths"][ci]
            for ri, (label, value, tone) in enumerate(chunk):
                ry = rows_y + ri * m["row_h"]
                T.draw_text(p, QRectF(x, ry, m["label_w"], m["row_h"]),
                            label, m["label_font"], T.MUTED)
                vx = x + m["label_w"] + m["label_gap"]
                vw = cw - m["label_w"] - m["label_gap"]
                T.draw_text(p, QRectF(vx, ry, vw + 0.5, m["row_h"]), value,
                            m["value_font"], self._tone_color(tone),
                            Qt.AlignRight | Qt.AlignVCenter)
                if ri < len(chunk) - 1:
                    ly = ry + m["row_h"] - 0.5
                    p.setPen(QPen(T.alpha(T.LINE, 135), 1.0))
                    p.drawLine(QPointF(x, ly), QPointF(x + cw, ly))
            x += cw + m["col_gap"]

        rows_bottom = rows_y + max((len(c) for c in m["chunks"]), default=0) * m["row_h"]
        foot_y = rows_bottom + m["sep"] * 0.45
        p.setPen(QPen(T.alpha(T.LINE, 150), 1.0))
        p.drawLine(QPoint(pad, int(round(foot_y))), QPoint(w - pad, int(round(foot_y))))
        foot_y += m["sep"] * 0.55
        T.draw_text(p, QRectF(pad, foot_y, w - pad * 2, m["footer_h"]),
                    self._footer_text(), m["footer_font"],
                    T.alpha(T.GOLD, 235) if self._draggable else T.alpha(T.DIM, 235),
                    Qt.AlignHCenter | Qt.AlignVCenter)
        p.end()


# ---------------------------------------------------------------------------
# 设置页
# ---------------------------------------------------------------------------
class OverlayPage(QWidget):
    changed = Signal(dict)
    drag_requested = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = True
        self._status_sig = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:none;}"
            "QScrollBar:vertical{background:transparent;width:10px;margin:2px;}"
            "QScrollBar::handle:vertical{background:#1C3A4A;border-radius:5px;min-height:36px;}"
            "QScrollBar::handle:vertical:hover{background:#2A576C;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}")
        content = QWidget()
        content.setStyleSheet("background:transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        self.checks: dict[str, OverlayCheckBox] = {}
        lab = f"color:{T.MUTED.name()}; font-size:13px;"
        combo_css = (
            f"QComboBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};border-radius:8px;"
            f"color:{T.TEXT.name()};padding:5px 10px;font-size:13px;}}"
            f"QComboBox:focus{{border-color:{T.CYAN_B.name()};}}"
            f"QComboBox QAbstractItemView{{background:{T.BG1.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE.name()};selection-background-color:{T.CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        spin_css = (
            f"QSpinBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};border-radius:8px;"
            f"color:{T.TEXT.name()};padding:5px 8px;font-size:13px;min-width:96px;}}"
            f"QSpinBox:focus{{border-color:{T.CYAN_B.name()};}}")
        primary_css = (
            f"QPushButton{{background:{T.CYAN.name()};border:none;border-radius:8px;"
            f"color:{T.BLACK.name()};padding:0 22px;height:36px;}}"
            f"QPushButton:hover{{background:{T.CYAN_B.name()};}}")
        btn_css = (
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
            f"border-radius:8px;color:{T.MUTED.name()};padding:0 16px;height:34px;}}"
            f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")

        # ---- 总开关与行为说明 ----
        card = Panel("置顶悬浮窗", "鼠标穿透 · 置顶")
        self.chk_on = OverlayCheckBox("启用置顶悬浮窗（仅在实时遥测时显示）", box_size=20)
        self.chk_on.setFont(font(13.5, 500))
        self.chk_on.setMinimumHeight(34)
        card.body.addWidget(self.chk_on)
        self.lb_status = QLabel("当前状态：未启用")
        self.lb_status.setFont(font(12.5, 500))
        self.lb_status.setStyleSheet(f"color:{T.MUTED.name()};")
        card.body.addWidget(self.lb_status)
        self.chk_drag = OverlayCheckBox("允许拖动悬浮窗（拖动后自动锁定）", box_size=18)
        self.chk_drag.setFont(font(13.0, 500))
        self.chk_drag.setMinimumHeight(30)
        self.chk_drag.setEnabled(False)
        self.chk_drag.setToolTip(
            "悬浮窗显示时可勾选：临时解除鼠标穿透，拖到目标位置后松开鼠标即自动锁定；"
            "30 秒无操作也会自动锁定。")
        self.chk_drag.toggled.connect(self._on_drag_toggled)
        card.body.addWidget(self.chk_drag)
        self.lb_tip = QLabel(
            "悬浮窗只显示当前真实遥测里已上报的项目；没有数据的项目自动跳过，"
            "所有选中项目都无数据时自动隐藏。\n"
            "正常游玩时悬浮窗不接收鼠标事件，点击会穿透到游戏；需要移动时，在上方打开"
            "「允许拖动悬浮窗」，拖到想要的位置后松开鼠标会自动锁定并恢复穿透。\n"
            "提示：游戏请使用「窗口化」或「无边框全屏」。独占全屏模式下 Windows 不允许"
            "外部置顶窗口覆盖游戏。")
        self.lb_tip.setFont(font(11.5))
        self.lb_tip.setWordWrap(True)
        self.lb_tip.setStyleSheet(f"color:{T.DIM.name()}; line-height:145%;")
        card.body.addWidget(self.lb_tip)
        root.addWidget(card)

        # ---- 显示项目：完整遥测目录，可搜索、逐项选择、全选/清空 ----
        card2 = Panel("显示项目", i18n.pick(
            f"共 {len(OVERLAY_ITEMS)} 项 · 由你决定",
            f"{len(OVERLAY_ITEMS)} fields · your choice"))
        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索项目（例如：护盾、燃料、网络、合约）")
        self.ed_search.setStyleSheet(
            f"QLineEdit{{background:{T.BG0.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:8px;color:{T.TEXT.name()};padding:6px 10px;font-size:13px;}}"
            f"QLineEdit:focus{{border-color:{T.CYAN_B.name()};}}")
        self.ed_search.textChanged.connect(self._apply_filter)
        search_row.addWidget(self.ed_search, 1)
        self.btn_select_all = QPushButton("全选当前")
        self.btn_clear_all = QPushButton("清空当前")
        for b in (self.btn_select_all, self.btn_clear_all):
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(btn_css)
        self.btn_select_all.clicked.connect(lambda: self._toggle_visible(True))
        self.btn_clear_all.clicked.connect(lambda: self._toggle_visible(False))
        search_row.addWidget(self.btn_select_all)
        search_row.addWidget(self.btn_clear_all)
        card2.body.addLayout(search_row)
        hint = QLabel(
            "这里列出官方遥测帧里全部可显示的字段（含人物、舰船、合约、武器、电源、IFCS、"
            "量子、调试性能与力反馈）。没有上报的字段自动跳过，不会补造 0；你可以只保留关心的项目。")
        hint.setFont(font(11.0))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{T.DIM.name()};")
        card2.body.addWidget(hint)

        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        cols = [QVBoxLayout(), QVBoxLayout()]
        cols[0].setSpacing(8)
        cols[1].setSpacing(8)
        weights = [0, 0]
        self._filter_groups = []
        for group_title, keys in ITEM_GROUPS:
            group_box = QWidget()
            gl = QVBoxLayout(group_box)
            gl.setContentsMargins(0, 0, 0, 0)
            gl.setSpacing(1)
            hdr = QLabel(group_title)
            hdr.setFont(font(12.5, 600))
            hdr.setStyleSheet(f"color:{T.CYAN_B.name()}; padding-bottom:2px;")
            gl.addWidget(hdr)
            group_checks = []
            for key in keys:
                chk = OverlayCheckBox(ITEM_LABELS[key], box_size=18)
                chk.setFont(font(13.0, 500))
                chk.setChecked(key in DEFAULT_ITEMS)
                gl.addWidget(chk)
                self.checks[key] = chk
                group_checks.append((key, chk))
            gl.addStretch(1)
            ci = 0 if weights[0] <= weights[1] else 1
            cols[ci].addWidget(group_box)
            weights[ci] += len(keys) + 1
            self._filter_groups.append((group_box, group_title, group_checks))
        cols[0].addStretch(1)
        cols[1].addStretch(1)
        grid.addLayout(cols[0], 0, 0)
        grid.addLayout(cols[1], 0, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        card2.body.addLayout(grid)
        root.addWidget(card2)

        # ---- 角落/边距/字号/透明度 ----
        card3 = Panel("外观与位置", "")
        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(9)

        def add_row(r, label, widget):
            l = QLabel(label)
            l.setStyleSheet(lab)
            form.addWidget(l, r, 0, Qt.AlignRight | Qt.AlignVCenter)
            form.addWidget(widget, r, 1, Qt.AlignLeft | Qt.AlignVCenter)

        self.cmb_corner = QComboBox()
        for key, label in CORNERS:
            self.cmb_corner.addItem(label, key)
        self.cmb_corner.setStyleSheet(combo_css)
        self.cmb_corner.setMinimumWidth(180)
        add_row(0, "屏幕角落", self.cmb_corner)

        margin_row = QHBoxLayout()
        margin_row.setSpacing(8)
        self.spn_margin_x = QSpinBox()
        self.spn_margin_x.setRange(MARGIN_MIN, MARGIN_MAX)
        self.spn_margin_x.setSuffix(" px")
        self.spn_margin_x.setStyleSheet(spin_css)
        self.spn_margin_y = QSpinBox()
        self.spn_margin_y.setRange(MARGIN_MIN, MARGIN_MAX)
        self.spn_margin_y.setSuffix(" px")
        self.spn_margin_y.setStyleSheet(spin_css)
        self.lb_margin_x = QLabel("水平边距")
        self.lb_margin_x.setStyleSheet(lab)
        self.lb_margin_y = QLabel("垂直边距")
        self.lb_margin_y.setStyleSheet(lab)
        margin_row.addWidget(self.lb_margin_x)
        margin_row.addWidget(self.spn_margin_x)
        margin_row.addSpacing(12)
        margin_row.addWidget(self.lb_margin_y)
        margin_row.addWidget(self.spn_margin_y)
        margin_row.addStretch(1)
        form.addLayout(margin_row, 1, 1)

        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        self.spn_font = QSpinBox()
        self.spn_font.setRange(FONT_MIN, FONT_MAX)
        self.spn_font.setSuffix(" px")
        self.spn_font.setStyleSheet(spin_css)
        self.spn_opacity = QSpinBox()
        self.spn_opacity.setRange(OPACITY_MIN, OPACITY_MAX)
        self.spn_opacity.setSuffix(" %")
        self.spn_opacity.setStyleSheet(spin_css)
        self.lb_font = QLabel("字体大小")
        self.lb_font.setStyleSheet(lab)
        self.lb_opacity = QLabel("不透明度")
        self.lb_opacity.setStyleSheet(lab)
        size_row.addWidget(self.lb_font)
        size_row.addWidget(self.spn_font)
        size_row.addSpacing(12)
        size_row.addWidget(self.lb_opacity)
        size_row.addWidget(self.spn_opacity)
        size_row.addStretch(1)
        form.addLayout(size_row, 2, 1)
        note = QLabel("边距以主屏幕像素为单位，从所选角落向内计算。")
        note.setFont(font(11.5))
        note.setStyleSheet(f"color:{T.DIM.name()};")
        note.setWordWrap(True)
        form.addWidget(note, 3, 0, 1, 2)
        form.setColumnStretch(1, 1)
        card3.body.addLayout(form)
        root.addWidget(card3)
        root.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        # ---- 保存/恢复（固定在页面底部，任何窗口高度下都无需滚动即可点击）----
        action_bar = QWidget()
        action_bar.setObjectName("overlayActionBar")
        action_bar.setStyleSheet(
            f"#overlayActionBar{{background:{T.BG0.name()};"
            f"border-top:1px solid {T.LINE.name()};}}")
        actions = QHBoxLayout(action_bar)
        actions.setContentsMargins(16, 8, 16, 10)
        actions.setSpacing(10)
        self.btn_save = QPushButton("保存并应用悬浮窗设置")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setFont(font(13, 600))
        self.btn_save.setStyleSheet(primary_css)
        self.btn_save.clicked.connect(self._save)
        self.btn_defaults = QPushButton("恢复默认")
        self.btn_defaults.setCursor(Qt.PointingHandCursor)
        self.btn_defaults.setFont(font(12.5, 500))
        self.btn_defaults.setStyleSheet(btn_css)
        self.btn_defaults.clicked.connect(self._reset)
        self.msg = QLabel("")
        self.msg.setFont(font(12.0))
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        actions.addWidget(self.btn_save)
        actions.addWidget(self.btn_defaults)
        actions.addStretch(1)
        actions.addWidget(self.msg)
        outer.addWidget(action_bar)

    def _apply_filter(self, text: str):
        query = (text or "").strip().lower()
        for group_box, group_title, group_checks in getattr(self, "_filter_groups", []):
            any_visible = False
            for key, chk in group_checks:
                label = i18n.tr(ITEM_LABELS[key]).lower()
                group = i18n.tr(group_title).lower()
                hit = (not query) or query in label or query in group or query in key.lower()
                chk.setVisible(hit)
                any_visible = any_visible or hit
            group_box.setVisible(any_visible)

    def _toggle_visible(self, checked: bool):
        for _group_box, _title, group_checks in getattr(self, "_filter_groups", []):
            for _key, chk in group_checks:
                if not chk.isHidden():
                    chk.setChecked(bool(checked))

    def set_overlay_status(self, enabled: bool, visible: bool, count: int, live: bool,
                           draggable: bool = False):
        """更新顶部状态与拖动开关；只有悬浮窗已显示时才允许临时拖动。"""
        enabled, visible, live = bool(enabled), bool(visible), bool(live)
        draggable = bool(draggable)
        try:
            count = int(count)
        except (TypeError, ValueError):
            count = 0
        sig = (enabled, visible, count, live, draggable,
               i18n.get_language(), T.CURRENT_THEME)
        if sig == self._status_sig:
            return
        self._status_sig = sig
        if draggable:
            txt = i18n.tr("拖动模式：请拖动悬浮窗，松开鼠标后自动锁定")
            color = T.GOLD
        elif not enabled:
            txt = i18n.tr("当前状态：未启用")
            color = T.MUTED
        elif visible:
            txt = i18n.pick(f"当前状态：悬浮窗正在显示（{count} 项）",
                            f"Current status: overlay visible ({count} items)")
            color = T.GREEN
        elif live:
            txt = i18n.tr("当前状态：已启用，但当前没有可显示的已选遥测")
            color = T.ORANGE
        else:
            txt = i18n.tr("当前状态：已启用，正在等待实时遥测")
            color = T.GOLD
        self.lb_status.setText(txt)
        self.lb_status.setStyleSheet(f"color:{color.name()};")
        available = visible or draggable
        self.chk_drag.blockSignals(True)
        if not available:
            self.chk_drag.setChecked(False)
        else:
            self.chk_drag.setChecked(draggable)
        self.chk_drag.blockSignals(False)
        self.chk_drag.setEnabled(available)
        self.chk_drag.setCursor(Qt.PointingHandCursor if available else Qt.ArrowCursor)

    # -- 配置读写 -----------------------------------------------------------
    def load(self, cfg: dict | None):
        c = sanitize_config(cfg)
        self._loading = True
        self.chk_on.setChecked(c["overlay_enabled"])
        selected = set(c["overlay_items"])
        for key, chk in self.checks.items():
            chk.setChecked(key in selected)
        i = self.cmb_corner.findData(c["overlay_corner"])
        self.cmb_corner.setCurrentIndex(i if i >= 0 else 0)
        self.spn_margin_x.setValue(c["overlay_margin_x"])
        self.spn_margin_y.setValue(c["overlay_margin_y"])
        self.spn_font.setValue(c["overlay_font_size"])
        self.spn_opacity.setValue(c["overlay_opacity"])
        self.msg.setText("")
        self._loading = False
        self.set_overlay_status(c["overlay_enabled"], False, 0, False)

    def _collect(self) -> dict:
        return {
            "overlay_enabled": self.chk_on.isChecked(),
            "overlay_items": [k for k, _ in OVERLAY_ITEMS if self.checks[k].isChecked()],
            "overlay_corner": self.cmb_corner.currentData() or "top_right",
            "overlay_margin_x": int(self.spn_margin_x.value()),
            "overlay_margin_y": int(self.spn_margin_y.value()),
            "overlay_font_size": int(self.spn_font.value()),
            "overlay_opacity": int(self.spn_opacity.value()),
        }

    def _on_drag_toggled(self, checked: bool):
        if self._loading:
            return
        self.drag_requested.emit(bool(checked))

    def set_position_values(self, corner: str, margin_x: int, margin_y: int):
        """拖动结束后把新位置回填到角落/边距控件。"""
        i = self.cmb_corner.findData(corner)
        self.cmb_corner.setCurrentIndex(i if i >= 0 else 0)
        self.spn_margin_x.setValue(max(MARGIN_MIN, min(MARGIN_MAX, int(margin_x))))
        self.spn_margin_y.setValue(max(MARGIN_MIN, min(MARGIN_MAX, int(margin_y))))

    def _save(self):
        cfg = self._collect()
        if cfg["overlay_enabled"] and not cfg["overlay_items"]:
            self.msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.msg.setText("至少选择一项要显示的内容")
            return
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("已保存并应用")
        self.changed.emit(cfg)

    def _reset(self):
        c = default_config()
        self.load(c)
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("已恢复默认并应用")
        self.changed.emit(c)
