# -*- coding: utf-8 -*-
"""星枢视觉主题：配色、字体、通用绘制助手（纯 Qt 自绘）。"""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QPen, QBrush, QLinearGradient,
                           QPainter, QPainterPath)

import i18n

# ---------------------------------------------------------------------------
# 配色（沿用已验证的深青底 + 金/红/紫警示体系）
# ---------------------------------------------------------------------------
BG0 = QColor("#07131D")
BG0_D = QColor("#040D15")
BG1 = QColor("#0B1C29")
BG2 = QColor("#102836")
BG3 = QColor("#143245")
LINE = QColor("#1C3A4A")
LINE_HI = QColor("#2A576C")
CYAN = QColor("#1B9BB5")
CYAN_B = QColor("#59DFFF")
GOLD = QColor("#F0C24B")
ORANGE = QColor("#F39800")
RED = QColor("#E83828")
CREAM = QColor("#F5EFE0")
PURPLE = QColor("#9855ED")
PINK = QColor("#F0507F")
GREEN = QColor("#33D69F")
TEXT = QColor("#DCEBF2")
MUTED = QColor("#7C99A8")
DIM = QColor("#4D6B7A")
BLACK = QColor("#02080D")
TRACK = QColor("#12303F")
RING_TRACK = QColor("#16323F")

FONT_ZH = "Microsoft YaHei UI"
FONT_EN = "Bahnschrift"
FONT_MONO = "Consolas"

VERSION = "1.3.10"
APP_NAME = "星寻者·星枢"
APP_SUB = "星际公民 · 实时遥测驾驶舱"

# ---------------------------------------------------------------------------
# 主题系统：切换底色与强调色（警示色 红/橙/金/绿 与护盾渐变保持不变，保证语义一致）
# ---------------------------------------------------------------------------
THEMES = {
    "深青": {  # 默认：深青底 + 亮青强调
        "BG0": "#07131D", "BG0_D": "#040D15", "BG1": "#0B1C29", "BG2": "#102836",
        "BG3": "#143245", "LINE": "#1C3A4A", "LINE_HI": "#2A576C",
        "CYAN": "#1B9BB5", "CYAN_B": "#59DFFF", "GOLD": "#F0C24B",
        "PURPLE": "#9855ED", "PINK": "#F0507F",
        "TEXT": "#DCEBF2", "MUTED": "#7C99A8", "DIM": "#4D6B7A",
        "TRACK": "#12303F", "RING_TRACK": "#16323F",
    },
    "玄夜": {  # 近黑底 + 电光青
        "BG0": "#05070D", "BG0_D": "#020409", "BG1": "#0A0F1A", "BG2": "#101828",
        "BG3": "#16223A", "LINE": "#1B2740", "LINE_HI": "#2C3E63",
        "CYAN": "#1F86C8", "CYAN_B": "#4FC3FF", "GOLD": "#FFC857",
        "PURPLE": "#8A63F5", "PINK": "#FF5D8F",
        "TEXT": "#E3ECF7", "MUTED": "#8496B3", "DIM": "#51617E",
        "TRACK": "#152036", "RING_TRACK": "#182741",
    },
    "琥珀": {  # 暖棕底 + 琥珀金
        "BG0": "#140E06", "BG0_D": "#0C0803", "BG1": "#1D150B", "BG2": "#271C10",
        "BG3": "#332616", "LINE": "#3E2F1B", "LINE_HI": "#5C4626",
        "CYAN": "#C08A2E", "CYAN_B": "#FFC964", "GOLD": "#F5B942",
        "PURPLE": "#B06AE8", "PINK": "#F06A7F",
        "TEXT": "#F2E8D8", "MUTED": "#A89478", "DIM": "#6E5D45",
        "TRACK": "#2C2113", "RING_TRACK": "#332717",
    },
    "极光": {  # 深紫底 + 极光紫粉
        "BG0": "#0D0716", "BG0_D": "#070410", "BG1": "#140D22", "BG2": "#1B1330",
        "BG3": "#251B42", "LINE": "#2C2148", "LINE_HI": "#443468",
        "CYAN": "#7A4FD0", "CYAN_B": "#B78CFF", "GOLD": "#F0C24B",
        "PURPLE": "#A06BFF", "PINK": "#FF6FA5",
        "TEXT": "#EAE4F7", "MUTED": "#948BB3", "DIM": "#5E5578",
        "TRACK": "#221A3A", "RING_TRACK": "#282045",
    },
}
CURRENT_THEME = "深青"
# 需要跟随主题重绘的控件注册表（弱引用避免泄漏）
import weakref
_repaint_registry = weakref.WeakSet()


def register_repaint(w) -> None:
    _repaint_registry.add(w)


def apply_theme(name: str, accent: str | None = None) -> bool:
    """应用主题；accent 为可选自定义强调色（#RRGGBB）。返回是否成功。"""
    global CURRENT_THEME
    spec = THEMES.get(name)
    if not spec:
        return False
    g = globals()
    for key, hexv in spec.items():
        g[key] = QColor(hexv)
    if accent:
        c = QColor(accent)
        if c.isValid():
            g["CYAN_B"] = c
            g["CYAN"] = c.darker(160)
    CURRENT_THEME = name
    # 同步刷新各模块 from-import 的颜色别名
    import sys
    names = ("BG0", "BG0_D", "BG1", "BG2", "BG3", "LINE", "LINE_HI", "CYAN", "CYAN_B",
             "GOLD", "PURPLE", "PINK", "TEXT", "MUTED", "DIM", "TRACK", "RING_TRACK")
    for modname in ("widgets", "pages", "pages2", "app"):
        mod = sys.modules.get(modname)
        if mod is None:
            continue
        for n in names:
            if hasattr(mod, n):
                setattr(mod, n, g[n])
    for w in list(_repaint_registry):
        try:
            w.update()
        except RuntimeError:
            pass
    return True


def font(size: float, weight: int = 400, digit: bool = False, mono: bool = False,
         spacing: float = 0.0) -> QFont:
    f = QFont(FONT_MONO if mono else (FONT_EN if digit else FONT_ZH))
    f.setPixelSize(max(8, int(round(size))))
    f.setWeight(QFont.Weight(int(weight)))
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def alpha(c, a: int) -> QColor:
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def mix(c1, c2, t: float) -> QColor:
    c1, c2 = QColor(c1), QColor(c2)
    t = max(0.0, min(1.0, t))
    return QColor(int(c1.red() + (c2.red() - c1.red()) * t),
                  int(c1.green() + (c2.green() - c1.green()) * t),
                  int(c1.blue() + (c2.blue() - c1.blue()) * t))


def shield_arc_color(pct: float) -> QColor:
    """护盾弧段色：与星寻者 core.shield_visual 原文逐字一致的插值 + round 取整。

    红 #E83828 → 橙 #F39800（t<0.5），橙 → 米白 #F5EFE0（t>=0.5）。
    自检基准：(1)→#E83A27 (10)→#EA4B20 (50)→#F39800 (100)→#F5EFE0。
    """
    t = max(0.0, min(1.0, float(pct) / 100.0))
    if t < 0.5:  # 红 #E83828 → 橙 #F39800
        u = t / 0.5
        r, g, b = 232 + (243 - 232) * u, 56 + (152 - 56) * u, 40 + (0 - 40) * u
    else:        # 橙 #F39800 → 米白 #F5EFE0
        u = (t - 0.5) / 0.5
        r, g, b = 243 + (245 - 243) * u, 152 + (239 - 152) * u, 0 + (224 - 0) * u
    return QColor(round(r), round(g), round(b))


def shield_arc_scale(pct: float) -> float:
    """弧段张角系数：0.25 + 0.75t（保留 3 位小数，与原文一致；满弧 ±42°）。"""
    t = max(0.0, min(1.0, float(pct) / 100.0))
    return round(0.25 + 0.75 * t, 3)


def shield_selftest() -> bool:
    """按用户提供的 test_core.py 基准自检护盾渐变。"""
    assert shield_arc_color(1).name().upper() == "#E83A27"
    assert shield_arc_color(10).name().upper() == "#EA4B20"
    assert abs(shield_arc_scale(10) - 0.325) < 1e-9
    assert shield_arc_color(50).name().upper() == "#F39800"
    assert shield_arc_color(100).name().upper() == "#F5EFE0"
    assert abs(shield_arc_scale(100) - 1.0) < 1e-9
    return True


def level_color(pct):
    """余量条通用色：耗尽红、偏低橙、注意金、正常亮青。"""
    if pct is None:
        return DIM
    if pct <= 20:
        return RED
    if pct <= 40:
        return ORANGE
    if pct <= 60:
        return GOLD
    return CYAN_B


def fmt(v, nd: int = 1, dash: str = "—") -> str:
    if v is None:
        return dash
    try:
        return f"{float(v):,.{nd}f}"
    except (TypeError, ValueError, OverflowError):
        return dash


def fmt_int(v, dash: str = "—") -> str:
    if v is None:
        return dash
    try:
        # uec 等整型可能超过 float 的 2^53 精确范围：是 int 就原样千分位，避免末尾被四舍五入。
        if isinstance(v, int) and not isinstance(v, bool):
            return f"{v:,}"
        f = float(v)
        if f.is_integer():
            return f"{int(f):,}"
        return f"{int(round(f)):,}"
    except (TypeError, ValueError, OverflowError):
        return dash


# ---------------------------------------------------------------------------
# 通用绘制
# ---------------------------------------------------------------------------
def paint_card(p, rect: QRectF, radius: float = 14.0, bg: QColor = BG1,
               border: QColor = LINE, glow: QColor | None = None) -> None:
    """圆角卡片：深青底 + 轻微玻璃高光 + 1px 边框。"""
    r = QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0.0, mix(bg, QColor("#FFFFFF"), 0.045))
    g.setColorAt(0.35, bg)
    g.setColorAt(1.0, mix(bg, QColor("#000000"), 0.12))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(path)
    # 顶部细高光
    p.save()
    p.setClipPath(path)
    hl = QLinearGradient(r.topLeft(), r.topRight())
    hl.setColorAt(0.0, alpha(QColor("#FFFFFF"), 0))
    hl.setColorAt(0.45, alpha(QColor("#FFFFFF"), 16))
    hl.setColorAt(1.0, alpha(QColor("#FFFFFF"), 0))
    p.setPen(QPen(QBrush(hl), 1.0))
    p.drawLine(QPointF(r.left() + 8, r.top() + 1), QPointF(r.right() - 8, r.top() + 1))
    p.restore()
    if glow is not None:
        p.setPen(QPen(alpha(glow, 150), 1.2))
    else:
        p.setPen(QPen(border, 1.0))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)


def draw_text(p, rect: QRectF, text: str, f: QFont, color: QColor,
              align=Qt.AlignLeft | Qt.AlignVCenter, elide: bool = True) -> QRectF:
    """在矩形内绘制文字；过长时省略号截断。返回实际绘制矩形。"""
    p.save()
    p.setFont(f)
    p.setPen(QPen(color))
    s = i18n.tr(str(text if text is not None else ""))
    if elide:
        fm = QFontMetricsF(f)
        s = fm.elidedText(s, Qt.ElideRight, rect.width())
    p.drawText(rect, int(align), s)
    p.restore()
    return rect


def text_w(f: QFont, s: str) -> float:
    return QFontMetricsF(f).horizontalAdvance(str(i18n.tr(s)))


def paint_chip(p, x: float, y: float, text: str, color: QColor, size: float = 12,
               filled: bool = False, weight: int = 500, h: float = 24, pad: float = 10,
               dot: bool = False) -> float:
    """圆角胶囊标签，返回占用宽度。"""
    text = i18n.tr(text)
    f = font(size, weight)
    tw = text_w(f, text)
    w = tw + pad * 2 + (14 if dot else 0)
    r = QRectF(x, y, w, h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    if filled:
        p.setBrush(QBrush(alpha(color, 46)))
        p.setPen(QPen(alpha(color, 170), 1.0))
    else:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(alpha(color, 120), 1.0))
    p.drawRoundedRect(r, h / 2.0, h / 2.0)
    tx = x + pad
    if dot:
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(x + pad + 3.5, y + h / 2.0), 3.5, 3.5)
        tx += 12
    p.setFont(f)
    p.setPen(QPen(color))
    p.drawText(QRectF(tx, y, tw + 2, h), int(Qt.AlignLeft | Qt.AlignVCenter), text)
    p.restore()
    return w


def paint_led(p, cx: float, cy: float, r: float, color: QColor, on: bool = True,
              glow: bool = True) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    if glow and on:
        for gr, a in ((r * 2.6, 26), (r * 1.8, 46)):
            p.setPen(Qt.NoPen)
            p.setBrush(alpha(color, a))
            p.drawEllipse(QPointF(cx, cy), gr, gr)
    p.setPen(Qt.NoPen)
    p.setBrush(color if on else alpha(color, 70))
    p.drawEllipse(QPointF(cx, cy), r, r)
    if on:
        p.setBrush(alpha(QColor("#FFFFFF"), 150))
        p.drawEllipse(QPointF(cx - r * 0.25, cy - r * 0.28), r * 0.34, r * 0.34)
    p.restore()


def paint_bar(p, x: float, y: float, w: float, h: float, pct, color: QColor,
              track: QColor = None, segments: int = 0) -> None:
    """水平余量条；pct 为 None 时只画空轨道（不臆造数值）。"""
    track = track or TRACK
    r = QRectF(x, y, w, h)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(track)
    p.drawRoundedRect(r, h / 2.0, h / 2.0)
    if pct is not None:
        f = max(0.0, min(1.0, float(pct) / 100.0))
        fw = max(h if f > 0 else 0.0, w * f)
        if fw > 0:
            rr = QRectF(x, y, fw, h)
            p.setBrush(color)
            p.drawRoundedRect(rr, h / 2.0, h / 2.0)
    if segments and segments > 1:
        gap = w / segments
        p.setPen(QPen(alpha(BG1, 230), 1.6))
        for i in range(1, segments):
            p.drawLine(QPointF(x + gap * i, y), QPointF(x + gap * i, y + h))
    p.restore()


def paint_metric_row(p, x: float, y: float, w: float, label: str, value: str,
                     color: QColor = TEXT, value_size: float = 15,
                     label_size: float = 12.5, label_color: QColor = MUTED) -> float:
    """左标签右数值的度量行，返回行高。"""
    draw_text(p, QRectF(x, y, w * 0.55, 26), label, font(label_size), label_color)
    draw_text(p, QRectF(x + w * 0.4, y, w * 0.6, 26), value,
              font(value_size, 600, digit=True), color, Qt.AlignRight | Qt.AlignVCenter)
    return 26.0


def paint_title(p, x: float, y: float, title: str, right: str = "", right_color: QColor = MUTED) -> None:
    draw_text(p, QRectF(x, y, 320, 22), title, font(13.5, 600, spacing=1.2), MUTED)
    if right:
        draw_text(p, QRectF(x, y, 420, 22), right, font(12.5, 500), right_color,
                  Qt.AlignRight | Qt.AlignVCenter)


def arc_path(cx: float, cy: float, r: float, a0: float, a1: float) -> QPainterPath:
    """Qt 角度（逆时针、东为 0°）从 a0 到 a1 的圆弧路径。"""
    path = QPainterPath()
    rect = QRectF(cx - r, cy - r, r * 2, r * 2)
    path.arcMoveTo(rect, a0)
    path.arcTo(rect, a0, a1 - a0)
    return path
