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

from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

import i18n
import core
import theme as T
from pages import Panel
from theme import font


# ---------------------------------------------------------------------------
# 可选项目与默认值
# ---------------------------------------------------------------------------
OVERLAY_ITEMS = (
    ("health", "生命"),
    ("oxygen", "血氧"),
    ("hunger", "食物"),
    ("thirst", "水分"),
    ("drug", "药物浓度"),
    ("heart_rate", "心率"),
    ("body_temp", "体温"),
    ("speed", "航速"),
    ("hydrogen", "氢燃料"),
    ("quantum", "量子燃料"),
    ("boost", "加力余量"),
    ("gforce", "过载 G"),
    ("hull", "船体"),
    ("shield", "护盾"),
    ("location", "当前位置"),
    ("jurisdiction", "司法管辖"),
)
ITEM_LABELS = dict(OVERLAY_ITEMS)
ITEM_KEYS = tuple(k for k, _ in OVERLAY_ITEMS)
ITEM_GROUPS = (
    ("人物状态", ("health", "oxygen", "hunger", "thirst", "drug", "heart_rate", "body_temp")),
    ("载具状态", ("speed", "hydrogen", "quantum", "boost", "gforce", "hull", "shield")),
    ("位置与管辖", ("location", "jurisdiction")),
)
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
    """返回 [(中文源标签, 已格式化值, 语义色键)]；缺数据的项目不会出现在结果里。"""
    d = d if isinstance(d, dict) else {}
    actor = d.get("actor") or {}
    vitals = actor.get("vitals") or {}
    state = actor.get("state") or {}
    vehicle = d.get("vehicle") or {}
    instr = ((vehicle.get("flight") or {}).get("instruments") or {}) if vehicle else {}
    loc = state.get("location") or {}
    sel = set(selected) if selected is not None else set(ITEM_KEYS)
    actor_reported = actor.get("reported") or {}
    vitals_reported = bool(actor_reported.get("vitals", True))
    gauge_present = vitals.get("gauge_present") or {}
    instruments_reported = bool((vehicle.get("flight") or {}).get("instruments_reported", True)) \
        if vehicle else False

    found: dict[str, tuple[str, str]] = {}

    def put(key: str, value, tone: str = "text"):
        if value is None:
            return
        text = str(value)
        if not text:
            return
        found[key] = (text, tone)

    # 人物体征：均直接取当前帧的原始归一化遥测；不推算、不补造。
    if "health" in sel:
        hp = _gauge_pct(vitals.get("health"))
        if vitals_reported and gauge_present.get("health", True):
            hp_n = core.gauge_floor(vitals.get("health"))
            put("health", _pct_int(hp_n if hp_n is not None else hp), _pct_tone(hp))
    if "oxygen" in sel:
        ox = _gauge_pct(vitals.get("oxygen"))
        if vitals_reported and gauge_present.get("oxygen", True):
            ox_n = core.gauge_floor(vitals.get("oxygen"))
            put("oxygen", _pct_int(ox_n if ox_n is not None else ox), _pct_tone(ox))
    if "hunger" in sel:
        p = _gauge_pct(vitals.get("hunger"))
        if vitals_reported and gauge_present.get("hunger", True):
            p_n = core.gauge_floor(vitals.get("hunger"))
            put("hunger", _pct_int(p_n if p_n is not None else p), _pct_tone(p))
    if "thirst" in sel:
        p = _gauge_pct(vitals.get("thirst"))
        if vitals_reported and gauge_present.get("thirst", True):
            p_n = core.gauge_floor(vitals.get("thirst"))
            put("thirst", _pct_int(p_n if p_n is not None else p), _pct_tone(p))
    if "heart_rate" in sel:
        hr = vitals.get("heart_rate_raw")
        if hr is None:
            hr = vitals.get("heart_rate")
        if vitals_reported and hr is not None:
            try:
                hrv = int(float(hr))
                put("heart_rate", i18n.pick(f"{hrv} 次/分钟", f"{hrv} bpm"))
            except (TypeError, ValueError):
                pass
    if "body_temp" in sel:
        bt = vitals.get("body_temperature_raw")
        if bt is None:
            bt = (vitals.get("body_temperature") or {}).get("current")
        if vitals_reported and gauge_present.get("body_temperature", True) and bt is not None:
            try:
                bt_text = _fmt_whole(bt)
                if bt_text is not None:
                    put("body_temp", i18n.pick(f"{bt_text} 摄氏度", f"{bt_text} °C"))
            except (TypeError, ValueError, OverflowError):
                pass
    if "drug" in sel:
        drug = vitals.get("intoxication")
        if vitals_reported and drug is not None:
            try:
                level = max(0, min(3, int(drug)))
                put("drug", i18n.pick(f"{level} 级", f"Level {level}"),
                    "text" if level == 0 else
                    ("gold" if level == 1 else ("warn" if level == 2 else "bad")))
            except (TypeError, ValueError):
                pass

    # 载具：只使用已上报的字段；量子燃料/过载 G/护盾等缺字段时自动跳过。
    if instr and instruments_reported:
        if "speed" in sel:
            speed = instr.get("speed")
            if speed is not None:
                try:
                    put("speed", i18n.pick(f"{float(speed):.1f} 米/秒", f"{float(speed):.1f} m/s"),
                        "cyan")
                except (TypeError, ValueError):
                    pass
        if "hydrogen" in sel:
            hpct = instr.get("hydrogen_fuel")
            put("hydrogen", _pct1(hpct), _pct_tone(hpct))
        if "quantum" in sel:
            qpct = instr.get("quantum_fuel")
            put("quantum", _pct1(qpct), _pct_tone(qpct))
        if "boost" in sel:
            boost = instr.get("boost") or {}
            # 游戏 HUD 的「加力」是剩余加力燃料 reserves；output 只是当前推力输出。
            reserves = boost.get("reserves")
            if reserves is not None:
                try:
                    tone = ("bad" if boost.get("critical")
                            else ("gold" if boost.get("engaged") else "text"))
                    put("boost", _pct1(reserves), tone)
                except Exception:  # noqa: BLE001 - 遥测字段异常时跳过该项
                    pass
        if "gforce" in sel:
            gm = instr.get("g_meter") or {}
            cur = gm.get("current")
            if cur is not None:
                try:
                    cur_f = float(cur)
                    max_f = float(gm.get("max")) if gm.get("max") is not None else None
                    if max_f and cur_f > max_f * 0.85:
                        tone = "bad"
                    elif max_f and cur_f > max_f * 0.6:
                        tone = "warn"
                    else:
                        tone = "text"
                    put("gforce", f"{cur_f:.2f} g", tone)
                except (TypeError, ValueError):
                    pass
    if "hull" in sel:
        hull = vehicle.get("health") if vehicle else None
        put("hull", _pct1(hull), _pct_tone(hull))
    if "shield" in sel:
        shield = (vehicle.get("shields") or {}).get("level") if vehicle else None
        put("shield", _pct1(shield), _pct_tone(shield))

    # 位置与管辖：只显示遥测已上报的层级地点/管辖；没上报就不显示。
    if "location" in sel:
        path = loc.get("path") or []
        if isinstance(path, (list, tuple)):
            place = " / ".join(str(x) for x in path[-2:] if x)
            put("location", place)
    if "jurisdiction" in sel:
        put("jurisdiction", loc.get("jurisdiction"))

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
        max_cols = max(1, min(4, len(rows)))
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

        # ---- 显示项目 ----
        card2 = Panel("显示项目", "")
        grid = QGridLayout()
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(2)
        for ci, (group_title, keys) in enumerate(ITEM_GROUPS):
            hdr = QLabel(group_title)
            hdr.setFont(font(12.5, 600))
            hdr.setStyleSheet(f"color:{T.CYAN_B.name()}; padding-bottom:2px;")
            grid.addWidget(hdr, 0, ci)
            for ri, key in enumerate(keys, start=1):
                chk = OverlayCheckBox(ITEM_LABELS[key], box_size=18)
                chk.setFont(font(13.0, 500))
                chk.setChecked(key in DEFAULT_ITEMS)
                grid.addWidget(chk, ri, ci)
                self.checks[key] = chk
        for ci in range(len(ITEM_GROUPS)):
            grid.setColumnStretch(ci, 1)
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
