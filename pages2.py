# -*- coding: utf-8 -*-
"""星枢页面（二）：人物、系统、星图、表情、设置、待机页。纯 Qt 自绘。"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QTimer, QObject, QUrl
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QFontMetricsF, QPixmap, QIcon,
                           QPainterPath, QRadialGradient, QDesktopServices, QGuiApplication)
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
                               QLineEdit, QSizePolicy, QScrollArea, QFrame, QComboBox, QCheckBox,
                               QListWidget, QListWidgetItem, QFileDialog)

import theme as T
import log
import voice
import core
import i18n
import scan_reader
from theme import (BG0, BG1, BG2, BG3, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED, CREAM,
                   PURPLE, PINK, GREEN, TEXT, MUTED, DIM, alpha, mix, font, draw_text,
                   paint_card, paint_chip, paint_led, paint_bar, paint_title)
from widgets import RingMeter, AnalogGauge
from pages import Panel, MetricGrid, ChipStrip
from scan_page import ScanPage  # noqa: E402  新版第 04 屏（原版扫描结果/作业控制/矿石蓝图对照）
from starmap_view import StarMapCanvas, StarmapPage  # noqa: E402  可交互星图（平移/缩放/点选/量子路线）
from sponsor import SponsorButton  # noqa: E402  人员记录卡底部的自愿赞助入口

ASSETS = Path(__file__).resolve().parent / "assets"


def _wrap_text_lines(text, fm: QFontMetricsF, max_width: float, max_lines=None):
    """按字体实际宽度折行；超过 max_lines 时只在最后一行加省略号。"""
    text = str(text or "")
    if not text:
        return [""]
    lines, cur = [], ""
    for para in text.split("\n"):
        cur = ""
        if not para:
            lines.append("")
            continue
        for ch in para:
            if not cur or fm.horizontalAdvance(cur + ch) <= max_width:
                cur += ch
            else:
                # 英文等有空格文本优先在词边界换行；中文等无空格文本按字符折行。
                idx = cur.rfind(" ")
                if idx > 0:
                    lines.append(cur[:idx].rstrip())
                    cur = (cur[idx + 1:] + ch).lstrip()
                else:
                    lines.append(cur)
                    cur = ch
        if cur:
            lines.append(cur.rstrip())
    if not lines:
        lines = [""]
    if max_lines is not None and len(lines) > max_lines:
        rest = "".join(lines[max_lines:])
        lines = lines[:max_lines]
        lines[-1] = fm.elidedText(lines[-1] + rest, Qt.ElideRight, max_width)
    return lines


def _paint_wrapped(p: QPainter, x: float, y: float, width: float, text, f, color,
                   line_h: float, max_lines: int) -> int:
    """绘制可折行文字（整句先翻译再折行），返回实际行数。"""
    fm = QFontMetricsF(f)
    lines = _wrap_text_lines(i18n.tr(str(text or "")), fm, width, max_lines)
    p.save()
    p.setFont(f)
    p.setPen(QPen(color))
    for i, line in enumerate(lines):
        p.drawText(QRectF(x, y + i * line_h, width, line_h),
                   int(Qt.AlignLeft | Qt.AlignVCenter), line)
    p.restore()
    return len(lines)


# ===========================================================================
# 人物页（按参考截图重做：左合约+人员记录，右骨骼体征+犯罪统计）
# ===========================================================================
class BodyFigure(QWidget):
    """中央白色骨骼人体简笔图（装饰性矢量，不承载数值）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(150, 210)
        T.register_repaint(self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        s = min(w / 120.0, h / 205.0)
        cx = w / 2.0
        y0 = (h - 205.0 * s) / 2.0

        def pt(x, y):
            return QPointF(cx + x * s, y0 + y * s)

        col = T.mix(T.TEXT, T.CREAM, 0.55)
        p.setPen(QPen(col, max(1.8, 2.6 * s), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(pt(0, 18), 12.5 * s, 14.5 * s)          # 颅骨
        p.drawLine(pt(0, 33), pt(0, 44))                      # 颈椎
        p.drawLine(pt(-19, 47), pt(19, 47))                   # 锁骨
        p.drawLine(pt(0, 44), pt(0, 106))                     # 脊柱
        for yy, rx in ((57, 16), (67, 17), (77, 15.5), (87, 12.5)):
            p.drawArc(QRectF(pt(-rx, yy - 5), pt(rx, yy + 5)), 200 * 16, 140 * 16)  # 肋弓
        p.drawLine(pt(-13, 106), pt(13, 106))                 # 骨盆
        p.drawArc(QRectF(pt(-13, 99), pt(13, 117)), 180 * 16, 180 * 16)
        for sd in (-1, 1):
            p.drawLine(pt(sd * 19, 47), pt(sd * 27, 77))      # 上臂
            p.drawLine(pt(sd * 27, 77), pt(sd * 31, 105))     # 前臂
            p.drawEllipse(pt(sd * 31.5, 110), 3.4 * s, 4.4 * s)
            p.drawLine(pt(sd * 9, 113), pt(sd * 11, 153))     # 股骨
            p.drawLine(pt(sd * 11, 153), pt(sd * 12, 190))    # 胫骨
            p.drawLine(pt(sd * 12, 190), pt(sd * 18, 194))    # 足
        p.setPen(QPen(T.alpha(col, 120), max(1.2, 1.6 * s)))
        p.drawEllipse(pt(0, 62), 4.2 * s, 5.0 * s)            # 心脏位置示意
        p.end()


class ContractPanel(QWidget):
    """追踪合约卡：金色标题 + 倒计时 + 发行方 + 目标 + 分段进度条。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._det = None
        self.setMinimumHeight(238)
        T.register_repaint(self)

    def set_contract(self, det):
        self._det = det
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        paint_card(p, QRectF(0.5, 0.5, w - 1, h - 1), 14, T.BG1)
        x, y = 16.0, 14.0
        draw_text(p, QRectF(x, y, 220, 20), "合约 CONTRACT", font(12.5, 600, spacing=1.5), T.MUTED)
        det = self._det
        if not det:
            draw_text(p, QRectF(x, y + 34, w - 32, 26), "未追踪合约", font(15, 600), T.TEXT)
            draw_text(p, QRectF(x, y + 66, w - 32, 40), "游戏当前未上报合约详情",
                      font(12.5), T.DIM, elide=False)
            p.end()
            return
        ends = det.get("ends_at")
        if ends:
            rem = max(0, int(ends / 1000 - time.time()))
            hh, mm, ss = rem // 3600, rem % 3600 // 60, rem % 60
            rtxt = (f"剩余 {hh}:{mm:02d}:{ss:02d}" if hh else f"剩余 {mm}:{ss:02d}")
            draw_text(p, QRectF(w - 176, y, 160, 20), rtxt, font(12.5, 600, digit=True),
                      T.ORANGE if rem < 300 else T.CYAN_B, Qt.AlignRight | Qt.AlignVCenter)
        title = det.get("title") or "未命名合约"
        # 合约卡放在左列并占满人员记录上方空间后，按实际高度给标题/目标更多行，
        # 底部说明也折行；避免长合约文字只显示一行或被横向裁掉。
        if h >= 330:
            max_title, max_giver, max_obj, max_note = 3, 2, 3, 4
        elif h >= 270:
            max_title, max_giver, max_obj, max_note = 2, 2, 2, 2
        else:
            max_title, max_giver, max_obj, max_note = 2, 1, 1, 1
        ty = y + 26
        ty += _paint_wrapped(p, x, ty, w - 32, title, font(15.0, 700), T.GOLD, 21, max_title) * 21 + 6
        ty += _paint_wrapped(p, x, ty, w - 32, f"发行方：{det.get('giver') or '—'}",
                             font(12.5), T.MUTED, 20, max_giver) * 20 + 4
        ty += _paint_wrapped(p, x, ty, w - 32, "目标：" + str(det.get("objective") or "—"),
                             font(12.5), T.TEXT, 20, max_obj) * 20 + 8
        ty_after = ty
        done, total = int(det.get("completed") or 0), int(det.get("total") or 0)
        draw_text(p, QRectF(x, ty_after, w - 32, 20), f"进度 {done}/{total}", font(12.5, 600),
                  T.GREEN if total and done >= total else T.TEXT)
        segs = max(1, min(total, 12))
        bw = (w - 32 - (segs - 1) * 4) / segs
        for i in range(segs):
            fill = (i + 1) <= round(done * segs / max(1, total))
            rr = QRectF(x + i * (bw + 4), ty_after + 26, bw, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(T.GREEN if fill else T.TRACK)
            p.drawRoundedRect(rr, 3, 3)
        _paint_wrapped(p, x, ty_after + 48, w - 32,
                       "倒计时与进度来自游戏遥测 tracked_contract 字段（详情只在修订帧上报，已做本机缓存）。",
                       font(11), T.DIM, 15, max_note)
        p.end()


class RecordsPanel(QWidget):
    """人员记录卡：本地时间戳 + 遥测角色事件（去重），可清空。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 44, 16, 14)
        lay.setSpacing(6)
        head = QHBoxLayout()
        self.clock = QLabel("")
        self.clock.setFont(font(12, 500, mono=True))
        self.clock.setStyleSheet(f"color:{T.DIM.name()};")
        head.addWidget(self.clock)
        head.addStretch(1)
        self.btn_clear = QPushButton("清空")
        self.btn_clear.setCursor(Qt.PointingHandCursor)
        self.btn_clear.setFixedHeight(24)
        self.btn_clear.setFont(font(11.5, 500))
        self.btn_clear.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};border-radius:12px;"
            f"color:{T.MUTED.name()};padding:0 14px;}}"
            f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_clear.clicked.connect(self._clear)
        head.addWidget(self.btn_clear)
        lay.addLayout(head)
        self.list = QListWidget()
        self.list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;color:{T.TEXT.name()};font-size:12.5px;}}"
            f"QListWidget::item{{padding:3px 0;}}")
        self.list.setFocusPolicy(Qt.NoFocus)
        lay.addWidget(self.list, 1)
        self.empty = QLabel("暂无记录")
        self.empty.setFont(font(12.5))
        self.empty.setStyleSheet(f"color:{T.DIM.name()};")
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty)
        # 自愿赞助入口（完全免费，赞助仅用于后续开发）；放在人员记录卡底部左侧。
        sponsor_row = QHBoxLayout()
        sponsor_row.setContentsMargins(0, 2, 0, 0)
        self.btn_sponsor = SponsorButton()
        sponsor_row.addWidget(self.btn_sponsor)
        sponsor_row.addStretch(1)
        lay.addLayout(sponsor_row)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()
        self._last_events = []
        T.register_repaint(self)

    def _tick(self):
        self.clock.setText(time.strftime("本地 %H:%M:%S"))

    def _clear(self):
        self.list.clear()
        self.empty.show()

    def add_events(self, events):
        events = events or []
        if events and events != self._last_events:
            ts = time.strftime("%H:%M:%S")
            for ev in events:
                it = QListWidgetItem(f"{ts}  {ev}")
                if ev in ("角色死亡", "倒地"):
                    it.setForeground(QColor(T.RED))
                elif ev in ("重生", "角色生成"):
                    it.setForeground(QColor(T.GREEN))
                self.list.insertItem(0, it)
            while self.list.count() > 80:
                self.list.takeItem(self.list.count() - 1)
            self.empty.hide()
        self._last_events = list(events)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_card(p, QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, T.BG1)
        paint_title(p, 16, 12, "人员记录")
        p.end()


# ---------------------------------------------------------------------------
# 生命体征 · 按用户原版第 02 屏「身体状况」重做（矢量素材 raster 自 vitals_icons）
# ---------------------------------------------------------------------------
_VIT_DIR = ASSETS / "vitals_icons"
_VIT_PIX: dict = {}
_VIT_BG = QColor("#182C35")       # 原版画布底色
_VIT_TILE = QColor("#243A45")     # 原版图标卡底色
_VIT_TEXT = QColor("#E8F0F5")
_VIT_PILL = QColor("#0B2438")
_VIT_LINE = QColor("#31A2BF")
_VIT_SOFT = QColor("#9DB4C2")


def _vit_pix(name: str) -> QPixmap:
    pm = _VIT_PIX.get(name)
    if pm is None:
        pm = QPixmap(str(_VIT_DIR / name))
        _VIT_PIX[name] = pm
    return pm


def _vit_trim(v, nd: int) -> str:
    """数值转文本并去掉无意义的尾零（21.0 → 21，36.5 → 36.5）。"""
    try:
        s = f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return "—"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _vit_whole(v) -> str:
    """按游戏面板的整数方式截断显示（温度、百分比、心率、气压），不做四舍五入。"""
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return "—"


class VitalsBoard(QWidget):
    """生命体征面板：按用户原版第 02 屏复刻。

    左「身体状况」：中央原版 X 光骨骼卡 + 六个图标环（生命 / 心率 / 体温 /
    水分（thirst，水滴图形）/ 食物（hunger，食物图形）/ 药物浓度
    （intoxication_level 0–3，胶囊图形））；右「服装与环境状况」：血氧
    （ActorVitals.oxygen，大 O₂ 环）/ 辐射 / 气温 / 呼吸 / 气压 / 重力六个卡。
    所有数值全部来自真实遥测；None 显示 —，不编造。

    素材命名提醒：原始 SVG/PNG 的 oxygen_* 实际是水滴（水分），water_* 实际是
    胶囊（药物浓度），suit_o2_* 是 O₂（血氧）；不要按素材文件名猜字段。
    """

    # 参考原图坐标（666×498 逻辑画布）
    VW, VH = 666.0, 498.0
    _SMALL_X = (24.0, 273.0)
    _SMALL_Y = (71.0, 212.0, 355.0)
    _SMALL_W, _SMALL_H = 66.0, 91.0
    _BIG_X = (411.0, 539.0)
    _BIG_Y = (71.0, 212.0, 355.0)
    _BIG_W, _BIG_H = 95.0, 132.0
    # 四只渐变弧环的 SVG 内圆心（几何来自 SVG 路径实测）
    _RING_C = {
        "oxygen": (35.88 / 72.0, 42.0 / 100.0),
        "food": (35.88 / 72.0, 42.0 / 100.0),
        "water": (35.88 / 72.0, 42.12 / 100.0),
        "suit_o2": (51.88 / 104.0, 49.75 / 145.0),
    }
    _RING_START, _RING_SPAN = 125.0, 292.0   # SVG 弧环覆盖的屏幕角度（°）
    # 心电波形动画：每拍依次「从左到右绘制」→「短暂完整」→「从左到右擦除」，
    # 相位区间按视频里的游戏内效果对齐；相位仍由真实心率推进。
    _HEART_DRAW_END, _HEART_HOLD_END = 0.40, 0.60
    # 官方遥测只给出药物中毒等级 0–3（ActorVitals.intoxication_level），没有百分比。
    # 界面按用户要求显示原始等级数值，不显示等级文字，也不伪造百分比。

    def __init__(self, parent=None):
        super().__init__(parent)
        self._vit = {}
        self._st = {}
        self._env = {}
        self._hr = None
        self._drug_ocr = None
        self._beat_phase = 0.0
        self._beat_last = time.monotonic()
        self._beat_timer = QTimer(self)
        self._beat_timer.setInterval(33)
        self._beat_timer.timeout.connect(self._beat_tick)
        self._beat_timer.start()
        self.setMinimumHeight(380)
        self._apply_tooltip()
        T.register_repaint(self)

    def _apply_tooltip(self):
        zh = (
            "「身体状态」右侧三个环从上到下：水分（thirst）、食物（hunger）、药物浓度。\n"
            "百分比、心率和气压按游戏人物面板的整数截断规则显示，不做四舍五入。\n"
            "药物浓度：官方遥测只提供 0–3 等级；百分比由本机 OCR 从游戏人物面板读取，"
            "需要人物面板可见，不是遥测字段；未读取时显示遥测等级（如 0 级）。\n"
            "右侧大 O₂ 环：血氧饱和度（ActorVitals.oxygen），不是服装氧气。")
        en = (
            "Body status right column, top to bottom: hydration (thirst), food (hunger), "
            "drug concentration.\n"
            "Percentages, heart rate and pressure follow the game panel's integer truncation, "
            "not rounding.\n"
            "Drug concentration: telemetry only provides levels 0–3. The percentage is read "
            "locally by OCR from the game character panel (the panel must be visible) and is "
            "not a telemetry field. Until read, the telemetry level is shown (for example, 0 级).\n"
            "The large O2 ring is blood oxygen (ActorVitals.oxygen), not suit oxygen.")
        self.setToolTip(i18n.pick(zh, en))

    def set_data(self, vit, st, env):
        self._vit, self._st, self._env = vit or {}, st or {}, env or {}
        if getattr(self, "_tooltip_lang", None) != i18n.get_language():
            self._tooltip_lang = i18n.get_language()
            self._apply_tooltip()
        hr = self._vit.get("heart_rate")
        try:
            self._hr = None if hr is None else max(30.0, min(240.0, float(hr)))
        except (TypeError, ValueError):
            self._hr = None
        self.update()

    def set_drug_ocr(self, result):
        """设置游戏人物面板 OCR 的药物浓度百分比；None 表示退回遥测等级。"""
        self._drug_ocr = dict(result or {}) if result else None
        self.update()

    def _beat_tick(self):
        """心跳监测器动画：相位按真实心率推进，每拍绘制、停留、擦除一次并循环。"""
        now = time.monotonic()
        dt = min(0.12, max(0.0, now - self._beat_last))
        self._beat_last = now
        if self._hr is None or not self.isVisible():
            return
        self._beat_phase = (self._beat_phase + dt * self._hr / 60.0) % 1.0
        self.update()

    def _heart_tile(self, p: QPainter, rect: QRectF, hr):
        """心电图标：按真实心率重绘白色心电波形（对齐参考视频里的游戏内效果）。

        两侧白色支架固定不动；每拍先把白色波形从左到右画出来，短暂完整显示后，
        再从左边把它擦掉，然后进入下一拍。只使用白色 heart_trace，不渲染粉色
        扫描带、扫描线或光晕。
        """
        self._tile_bg(p, rect)
        if hr is None:
            p.save()
            p.setOpacity(0.72)
            self._pix(p, "heart.png", rect)
            p.restore()
            return
        # 白色支架固定；白色波形按相位裁剪。绘制与擦除都从左向右推进。
        self._pix(p, "heart_frame.png", rect)
        band_x0, band_w = 0.26, 0.48
        phase = self._beat_phase
        if phase < self._HEART_DRAW_END:
            frac = phase / self._HEART_DRAW_END
            vis_x0, vis_w = band_x0, band_w * frac
        elif phase < self._HEART_HOLD_END:
            vis_x0, vis_w = band_x0, band_w
        else:
            frac = (phase - self._HEART_HOLD_END) / (1.0 - self._HEART_HOLD_END)
            vis_x0, vis_w = band_x0 + band_w * frac, band_w * (1.0 - frac)
        if vis_w > 0.001:
            p.save()
            p.setClipRect(QRectF(rect.x() + rect.width() * vis_x0, rect.y(),
                                 rect.width() * vis_w, rect.height()))
            self._pix(p, "heart_trace.png", rect)
            p.restore()

    # -- 绘画小工具 ---------------------------------------------------------
    @staticmethod
    def _pix(p: QPainter, name: str, rect: QRectF):
        pm = _vit_pix(name)
        if not pm.isNull():
            p.drawPixmap(rect, pm, QRectF(pm.rect()))

    @staticmethod
    def _tile_bg(p: QPainter, rect: QRectF):
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(_VIT_TILE)
        p.drawRoundedRect(rect, 7.0, 7.0)
        p.restore()

    @staticmethod
    def _caption(p: QPainter, rect: QRectF, text: str, color: QColor | None = None):
        """图标卡底部数值：原版参考位置，过长自动缩字号，不截断。"""
        col = color or _VIT_TEXT
        fs = 10
        maxw = rect.width() - 5.0
        f = font(fs, 500)
        while fs > 7 and QFontMetricsF(f).horizontalAdvance(text) > maxw:
            fs -= 1
            f = font(fs, 500)
        band = QRectF(rect.x() + 1, rect.y() + rect.height() - (26 if rect.width() < 80 else 29),
                      rect.width() - 2, 18)
        draw_text(p, band, text, f, col, Qt.AlignCenter, elide=False)

    @staticmethod
    def _header(p: QPainter, rect: QRectF, title: str, leading: bool):
        p.save()
        p.setPen(QPen(_VIT_LINE, 1.0))
        p.setBrush(_VIT_PILL)
        p.drawRoundedRect(rect, rect.height() / 2.0, rect.height() / 2.0)
        pen = QPen(QColor("#A9D6E4"), 1.05)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        cy = rect.center().y()
        if leading:
            icx = rect.x() + 13.0
            p.drawEllipse(QPointF(icx, cy - 3.2), 2.05, 2.05)
            path = QPainterPath()
            path.moveTo(icx - 4.1, cy + 4.5)
            path.cubicTo(icx - 4.1, cy + 0.4, icx + 4.1, cy + 0.4, icx + 4.1, cy + 4.5)
            p.drawPath(path)
            tx = rect.x() + 28.0
        else:
            icx = rect.right() - 13.0
            p.drawEllipse(QPointF(icx, cy), 5.1, 5.1)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#A9D6E4"))
            p.drawEllipse(QPointF(icx, cy - 2.2), 0.9, 0.9)
            p.setPen(QPen(QColor("#A9D6E4"), 1.15))
            p.drawLine(QPointF(icx, cy - 0.5), QPointF(icx, cy + 3.0))
            tx = rect.x() + 14.0
        draw_text(p, QRectF(tx, rect.y(), rect.width() - (tx - rect.x()) - 24, rect.height()), title,
                  font(10.5, 600), QColor("#D9E8F0"), Qt.AlignLeft | Qt.AlignVCenter, elide=False)
        p.restore()

    @staticmethod
    def _health_tile(p: QPainter, rect: QRectF, pct):
        """生命环：原版 drawLifeRing 口径（起点 -85.08° 顺时针，60%=216°）。"""
        VitalsBoard._tile_bg(p, rect)
        x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
        cx, cy = x + w * 0.5, y + h * 0.425
        r = w * (26.0 / 72.0)
        thick = w * (7.0 / 72.0)
        gap = 2.84
        start = -85.08                         # 屏幕角（y 向下）
        arc_r = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        p.save()
        p.setBrush(Qt.NoBrush)
        pen = QPen(QColor("#8E2A45"), thick)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        start_qt = -start                      # 屏幕角 → Qt 角（Qt 逆时针为正）
        p.drawArc(arc_r, int(round(start_qt * 16)), -int(round((360.0 - gap) * 16)))
        v = None
        try:
            v = None if pct is None else max(0.0, min(100.0, float(pct)))
        except (TypeError, ValueError):
            v = None
        arc = 0.0 if v is None else min(v * 3.6, 360.0 - gap)
        if arc > 0.0:
            pen = QPen(QColor("#F0507F"), thick)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawArc(arc_r, int(round(start_qt * 16)), -int(round(arc * 16)))
        # 白色刻度块：固定顶端起点块 + 随生命值移动的亮弧终点块
        tw, th = w * (4.0 / 72.0), w * (8.0 / 72.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        for ang, rot in ((-88.914, 1.086),):
            p.save()
            p.translate(cx + r * math.cos(math.radians(ang)), cy + r * math.sin(math.radians(ang)))
            p.rotate(rot)
            p.drawRoundedRect(QRectF(-tw / 2, -th / 2, tw, th), tw * 0.2, tw * 0.2)
            p.restore()
        if v is not None and v > 0.0:
            lit_end = start + arc
            p.save()
            p.translate(cx + r * math.cos(math.radians(lit_end)), cy + r * math.sin(math.radians(lit_end)))
            p.rotate(lit_end - 86.919)
            p.drawRoundedRect(QRectF(-tw / 2, -th / 2, tw, th), tw * 0.2, tw * 0.2)
            p.restore()
        p.restore()
        VitalsBoard._pix(p, "health_glyph.png", rect)

    def _gradient_ring(self, p: QPainter, rect: QRectF, base: str, pct):
        """渐变弧环（水分/食物/药物浓度/血氧）：亮弧按真实占比从低端顺时针填充。

        base 是历史素材名：oxygen_* = 水滴(水分)，water_* = 胶囊(药物浓度)，
        food_* = 食物，suit_o2_* = O₂(血氧)。用途以本函数的调用点为语义依据。
        """
        self._tile_bg(p, rect)
        ring_name, glyph_name = base + "_ring.png", base + "_glyph.png"
        p.save()
        p.setOpacity(0.23)
        self._pix(p, ring_name, rect)
        p.restore()
        v = None
        try:
            v = None if pct is None else max(0.0, min(100.0, float(pct)))
        except (TypeError, ValueError):
            v = None
        frac = (v or 0.0) / 100.0
        if frac > 0.0:
            p.save()
            if frac < 0.9995:
                fx, fy = self._RING_C[base]
                cx, cy = rect.x() + rect.width() * fx, rect.y() + rect.height() * fy
                rr = max(rect.width(), rect.height())
                wedge = QPainterPath()
                wedge.moveTo(cx, cy)
                wedge.arcTo(QRectF(cx - rr, cy - rr, 2 * rr, 2 * rr),
                            -self._RING_START, -self._RING_SPAN * frac)
                wedge.closeSubpath()
                p.setClipPath(wedge)
            self._pix(p, ring_name, rect)
            p.restore()
        self._pix(p, glyph_name, rect)
        # 白色「长方体」是进度端点块：把原 SVG 的标记拆成单独透明图层，
        # 像生命环的 endBlock 一样随亮弧终点移动（原图 100% 位置：
        # 血氧/食物/服装氧气=右下 57°，水分=左下 125° 起点）。
        fx, fy = self._RING_C[base]
        cx_t, cy_t = rect.x() + rect.width() * fx, rect.y() + rect.height() * fy
        lit_end = self._RING_START + self._RING_SPAN * frac
        orig_deg = 125.0 if base == "water" else 57.0
        p.save()
        if v is None:
            p.setOpacity(0.45)
        p.translate(cx_t, cy_t)
        p.rotate(lit_end - orig_deg)
        p.translate(-cx_t, -cy_t)
        self._pix(p, base + "_marker.png", rect)
        p.restore()

    # -- 主绘制 -------------------------------------------------------------
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing |
                         QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        # 外框：沿用原版画布色，与整页深色底有明确分区
        card = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(card, 14.0, 14.0)
        p.setPen(QPen(QColor("#276D7F"), 1.0))
        p.setBrush(_VIT_BG)
        p.drawPath(path)
        # 以 666×498 虚拟画布等比缩放居中（最小窗口也不裁切）
        s = min(w / self.VW, h / self.VH)
        ox, oy = (w - self.VW * s) / 2.0, (h - self.VH * s) / 2.0
        p.save()
        p.translate(ox, oy)
        p.scale(s, s)

        self._header(p, QRectF(30, 19, 302, 26), "身体状况", True)
        self._header(p, QRectF(392, 19, 258, 26), "服装与环境状况", False)
        vit, env = self._vit, self._env

        def gpct(key):
            g = vit.get(key)
            if isinstance(g, dict):
                return g.get("pct")
            return None

        # ---- 左：身体状况 ----
        hp, ox, hunger, thirst = gpct("health"), gpct("oxygen"), gpct("hunger"), gpct("thirst")
        # 游戏人物面板的百分比是截断整数，不是四舍五入；用原始 current/max 再截断。
        hp_n = core.gauge_floor(vit.get("health"))
        ox_n = core.gauge_floor(vit.get("oxygen"))
        hunger_n = core.gauge_floor(vit.get("hunger"))
        thirst_n = core.gauge_floor(vit.get("thirst"))
        ox_txt = f"{ox_n}%" if ox_n is not None else "—"
        hg_txt = f"{hunger_n}%" if hunger_n is not None else "—"
        th_txt = f"{thirst_n}%" if thirst_n is not None else "—"
        hp_txt = f"{hp_n}%" if hp_n is not None else "—"

        # 左列：生命 / 心率 / 体温
        r = QRectF(self._SMALL_X[0], self._SMALL_Y[0], self._SMALL_W, self._SMALL_H)
        self._health_tile(p, r, hp)
        self._caption(p, r, hp_txt, _VIT_TEXT if hp is None or hp > 20 else QColor("#FF8A7E"))
        r = QRectF(self._SMALL_X[0], self._SMALL_Y[1], self._SMALL_W, self._SMALL_H)
        hr = vit.get("heart_rate_raw")
        if hr is None:
            hr = vit.get("heart_rate")
        self._heart_tile(p, r, hr)
        self._caption(p, r, f"{_vit_whole(hr)} 次/分钟" if hr is not None else "—")
        r = QRectF(self._SMALL_X[0], self._SMALL_Y[2], self._SMALL_W, self._SMALL_H)
        self._pix(p, "temp.png", r)
        bt = vit.get("body_temperature_raw")
        if bt is None:
            bt = (vit.get("body_temperature") or {}).get("current")
        self._caption(p, r, f"{_vit_whole(bt)} 摄氏度" if bt is not None else "—")

        # 中央：原版 X 光骨骼卡
        self._pix(p, "skeleton.png", QRectF(96, 98, 173, 358))

        # 右列（用户核对）：上=水分(水滴素材 oxygen_*)、中=食物(food_*)、下=药物浓度(胶囊素材 water_*)
        # 原始素材命名与游戏内语义不一致，按实际图标语义取字段，不按文件名猜。
        drug = vit.get("intoxication")
        try:
            drug_level = None if drug is None else max(0, min(3, int(drug)))
        except (TypeError, ValueError):
            drug_level = None
        ocr = self._drug_ocr or {}
        try:
            ocr_pct = float(ocr.get("pct")) if ocr.get("pct") is not None else None
        except (TypeError, ValueError):
            ocr_pct = None
        if ocr_pct is not None and 0.0 <= ocr_pct <= 100.0:
            # 游戏人物面板 OCR 的百分比原样显示，不四舍五入。
            drug_txt = str(ocr.get("text") or f"{ocr_pct:g}%")
            drug_pct = ocr_pct
        else:
            # 没有游戏面板 OCR 时，退回遥测原始等级（0–3），并标明“级”。
            drug_txt = (i18n.pick(f"{drug_level} 级", f"Level {drug_level}")
                        if drug_level is not None else "—")
            drug_pct = None if drug_level is None else drug_level * 100.0 / 3.0
        r = QRectF(self._SMALL_X[1], self._SMALL_Y[0], self._SMALL_W, self._SMALL_H)
        self._gradient_ring(p, r, "oxygen", thirst)
        self._caption(p, r, th_txt)
        r = QRectF(self._SMALL_X[1], self._SMALL_Y[1], self._SMALL_W, self._SMALL_H)
        self._gradient_ring(p, r, "food", hunger)
        self._caption(p, r, hg_txt)
        r = QRectF(self._SMALL_X[1], self._SMALL_Y[2], self._SMALL_W, self._SMALL_H)
        self._gradient_ring(p, r, "water", drug_pct)
        self._caption(p, r, drug_txt)

        # ---- 右：服装与环境状况 ----
        # 上排：血氧 / 辐射。用户已确认：右侧大 O₂ 环 = 血氧饱和度（ActorVitals.oxygen），
        # 不是服装氧气；官方 SDK 5.0 没有「服装氧气」字段，不编造。
        r = QRectF(self._BIG_X[0], self._BIG_Y[0], self._BIG_W, self._BIG_H)
        self._gradient_ring(p, r, "suit_o2", ox)
        self._caption(p, r, ox_txt)
        r = QRectF(self._BIG_X[1], self._BIG_Y[0], self._BIG_W, self._BIG_H)
        self._pix(p, "radiation.png", r)
        rad = env.get("radiation")
        if rad is None:
            rad_txt = "—"
        else:
            rad_txt = _vit_trim(rad, 3) + " R/s"
        self._caption(p, r, rad_txt)

        # 中排：舱外气温 / 可呼吸大气
        r = QRectF(self._BIG_X[0], self._BIG_Y[1], self._BIG_W, self._BIG_H)
        self._pix(p, "air_temp.png", r)
        et = env.get("external_temp_raw")
        if et is None:
            et = env.get("external_temp")
        self._caption(p, r, f"{_vit_whole(et)} 摄氏度" if et is not None else "—")
        r = QRectF(self._BIG_X[1], self._BIG_Y[1], self._BIG_W, self._BIG_H)
        self._pix(p, "air_safe.png", r)
        br = env.get("breathable")
        self._caption(p, r, "—" if br is None else ("安全" if br else "危险"),
                      _VIT_TEXT if br is not False else QColor("#FFB36B"))

        # 下排：气压（遥测为 atm → 显示 hPa） / 重力
        r = QRectF(self._BIG_X[0], self._BIG_Y[2], self._BIG_W, self._BIG_H)
        self._pix(p, "pressure.png", r)
        pres = vit.get("pressure_raw")
        if pres is None:
            pres = vit.get("pressure")
        pres_hpa = core.pressure_hpa(pres) if pres is not None else None
        self._caption(p, r, f"{pres_hpa} HPA" if pres_hpa is not None else "—")
        r = QRectF(self._BIG_X[1], self._BIG_Y[2], self._BIG_W, self._BIG_H)
        self._pix(p, "gravity.png", r)
        grav = vit.get("gravity")
        self._caption(p, r, f"{grav:.2f} G" if grav is not None else "—")
        p.restore()
        p.end()


class CrimePanel(QWidget):
    """犯罪统计卡：等级徽章 + 说明 + 分级色带（绿→红）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cs = None
        self.setFixedHeight(74)
        T.register_repaint(self)

    def set_crime(self, cs):
        self._cs = cs
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        paint_card(p, QRectF(0.5, 0.5, w - 1, h - 1), 12, T.BG1)
        draw_text(p, QRectF(16, 8, 200, 18), "犯罪统计", font(12, 600, spacing=1.2), T.MUTED)
        cs = self._cs
        col = T.DIM if cs is None else (T.GREEN if cs == 0 else (T.GOLD if cs <= 1 else (T.ORANGE if cs <= 2 else T.RED)))
        bx, by = 30.0, 46.0
        p.setPen(QPen(col, 1.6))
        p.setBrush(T.alpha(col, 46))
        p.drawPolygon([QPointF(bx, by - 12), QPointF(bx + 12, by), QPointF(bx, by + 12), QPointF(bx - 12, by)])
        draw_text(p, QRectF(bx - 12, by - 10, 24, 20), "—" if cs is None else str(int(cs)),
                  font(12, 700, digit=True), col, Qt.AlignCenter)
        label = "无数据" if cs is None else ("无犯罪记录" if cs == 0 else f"犯罪等级 {int(cs)}")
        draw_text(p, QRectF(52, 30, 220, 32), label, font(14, 600), col)
        bands = (T.GREEN, T.GOLD, T.ORANGE, T.RED, T.PURPLE)
        x0, x1 = max(280.0, w * 0.34), w - 20
        segw = (x1 - x0 - 4 * 5) / 5.0
        active = -1 if cs is None else min(4, max(0, int(cs)))
        for i, bc in enumerate(bands):
            on = (i == active) or (cs is not None and cs > 0 and i < active)
            rr = QRectF(x0 + i * (segw + 5), 40, segw, 12)
            p.setPen(Qt.NoPen)
            p.setBrush(bc if on else T.alpha(bc, 40))
            p.drawRoundedRect(rr, 3, 3)
        draw_text(p, QRectF(x0, 56, x1 - x0, 14), "等级越高，执法响应越强（0 = 无记录）",
                  font(10.5), T.DIM, Qt.AlignRight | Qt.AlignVCenter)
        p.end()


# 游戏人物面板的「药物浓度」区域（1920×1080 下约为 1120,470–1320,680）。
# 先裁整块区域再 OCR，包含上方的 100% 干扰项和“药物浓度”标签；解析时只取标签下方的百分比。
_DRUG_OCR_ROI = (1120.0 / 1920.0, 470.0 / 1080.0, 1320.0 / 1920.0, 680.0 / 1080.0)
_DRUG_PCT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*%")
_DRUG_LABEL_RE = re.compile(r"药|浓|drug|concen", re.I)


class _DrugOcrBridge(QObject):
    done = Signal(object)


def parse_drug_ocr_result(result):
    """从人物面板裁剪区的 OCR 结果取“药物浓度”标签下方的百分比。

    返回 {"text": "9%", "pct": 9.0, "score": ...}；读不到或没有标签时返回 None。
    区域里上方还会出现另一个 100%（相邻食物格），所以必须在标签下方取百分比。
    """
    ocr = (result or {}).get("ocr") or {}
    lines = ocr.get("lines") if isinstance(ocr, dict) else None
    if not lines and isinstance(ocr, dict):
        lines = []
        for v in ocr.get("variants") or []:
            if isinstance(v, dict):
                lines += v.get("lines") or []
    label_ys = []
    pcts = []
    for ln in lines or []:
        if not isinstance(ln, dict):
            continue
        text = str(ln.get("text") or "").strip()
        if not text:
            continue
        try:
            y = float((ln.get("box") or [[0, 0]])[0][1])
        except (TypeError, ValueError, IndexError):
            y = 0.0
        try:
            score = float(ln.get("score") or 0.0)
        except (TypeError, ValueError):
            score = 0.0
        if _DRUG_LABEL_RE.search(text):
            label_ys.append(y)
        m = _DRUG_PCT_RE.search(text)
        if not m:
            continue
        try:
            val = float(m.group(1))
        except ValueError:
            continue
        if 0.0 <= val <= 100.0:
            pcts.append((y, val, score))
    if not label_ys:
        return None
    label_y = max(label_ys)
    below = [p for p in pcts if p[0] > label_y + 2.0]
    if not below:
        return None
    # 该裁剪区域里药物百分比的 y 最大；取最下面的一项。
    _y, val, score = max(below, key=lambda p: p[0])
    text = f"{int(val)}%" if abs(val - round(val)) < 1e-9 else f"{val:g}%"
    return {"text": text, "pct": val, "score": score}


class CharacterPage(QWidget):
    drug_ocr_changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        # 左列：合约卡 + 人员记录
        left = QVBoxLayout()
        left.setSpacing(12)
        self.contract = ContractPanel()
        # 合约占满人员记录上方的全部空间（用户：把合约往下拉一点，文字不要被挡住）。
        left.addWidget(self.contract, 1)
        self.records = RecordsPanel()
        # 人员记录固定高度并贴在左列底部（用户标注：移到底部方框位置）。
        self.records.setFixedHeight(270)
        self.records.btn_sponsor.clicked.connect(self._open_sponsor)
        left.addWidget(self.records)
        root.addLayout(left, 4)

        # 右列：体征面板 + 状态胶囊 + 犯罪统计
        right = QVBoxLayout()
        right.setSpacing(10)
        # 药物浓度百分比：遥测只有 0–3 等级，百分比从游戏人物面板 OCR 读取。
        ocr_row = QHBoxLayout()
        ocr_row.setSpacing(8)
        self.btn_drug_ocr = QPushButton()
        self.btn_drug_ocr.setCursor(Qt.PointingHandCursor)
        self.btn_drug_ocr.setFixedHeight(28)
        self.btn_drug_ocr.setStyleSheet(
            f"QPushButton{{background:{T.BG2.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE_HI.name()};border-radius:6px;padding:0 10px;}}"
            f"QPushButton:hover{{background:{T.BG3.name()};}}")
        self.btn_drug_ocr.clicked.connect(lambda: self._read_drug_ocr(auto=False))
        self.chk_drug_auto = QCheckBox()
        self.chk_drug_auto.setStyleSheet(f"QCheckBox{{color:{T.TEXT.name()};}}")
        self.chk_drug_auto.toggled.connect(self._on_drug_auto_toggled)
        self.lb_drug_ocr = QLabel()
        self.lb_drug_ocr.setStyleSheet(f"color:{T.MUTED.name()};")
        self.lb_drug_ocr.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        ocr_row.addWidget(self.btn_drug_ocr)
        ocr_row.addWidget(self.chk_drug_auto)
        ocr_row.addWidget(self.lb_drug_ocr, 1)
        right.addLayout(ocr_row)
        self.board = VitalsBoard()
        right.addWidget(self.board, 1)
        self.chips1 = ChipStrip([], h=52)
        self.chips2 = ChipStrip([], h=52)
        right.addWidget(self.chips1)
        right.addWidget(self.chips2)
        self.crime = CrimePanel()
        right.addWidget(self.crime)
        root.addLayout(right, 8)

        self._drug_ocr = None
        self._drug_ocr_busy = False
        self._drug_ocr_error = ""
        self._ocr_lang = None
        self._drug_ocr_bridge = _DrugOcrBridge(self)
        self._drug_ocr_bridge.done.connect(self._on_drug_ocr_done)
        self._drug_timer = QTimer(self)
        self._drug_timer.setInterval(15000)
        self._drug_timer.timeout.connect(self._auto_drug_ocr)
        self._retranslate_ocr()

    # ------------------------------------------------------------------
    # 药物浓度：游戏人物面板 OCR（不是遥测字段）
    # ------------------------------------------------------------------
    def _open_sponsor(self):
        """打开自愿赞助窗口（本地收款码图片，不联网、不影响任何功能）。"""
        try:
            from sponsor import SponsorDialog
            SponsorDialog(self).exec()
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("打开自愿赞助窗口失败: %s", ex)

    def _retranslate_ocr(self):
        self._ocr_lang = i18n.get_language()
        self.btn_drug_ocr.setText(i18n.pick("读取药物浓度（游戏面板）", "Read drug concentration (game panel)"))
        self.chk_drug_auto.setText(i18n.pick("自动（15 秒）", "Auto (15 s)"))
        self.btn_drug_ocr.setToolTip(i18n.pick(
            "打开游戏内的人物面板（身体状态），保持药物浓度区域可见，再点此读取。\n"
            "只截取屏幕上的药物浓度文字并用本机 OCR 识别，不上传图片；识别的百分比不是遥测字段。",
            "Open the in-game character panel (Body Status), keep the drug concentration area visible, "
            "then click here. Only the on-screen drug concentration text is cropped and read by local "
            "OCR; images are never uploaded. The OCR percentage is not a telemetry field."))
        self.chk_drug_auto.setToolTip(i18n.pick(
            "在「人物」页显示且游戏人物面板可见时，每 15 秒用本机 OCR 读取一次药物浓度百分比；"
            "会占用少量 CPU。需要游戏画面在主屏幕。",
            "While the Character page and the in-game character panel are visible, read the drug "
            "concentration percentage with local OCR every 15 seconds; uses some CPU. The game "
            "must be on the primary screen."))
        self._update_drug_ocr_label()

    def _update_drug_ocr_label(self):
        if self._drug_ocr:
            when = time.strftime("%H:%M:%S", time.localtime(self._drug_ocr.get("ts") or time.time()))
            self.lb_drug_ocr.setText(i18n.pick(
                f"药物浓度 OCR：{self._drug_ocr.get('text', '—')}（{when}）",
                f"Drug concentration OCR: {self._drug_ocr.get('text', '—')} ({when})"))
            self.lb_drug_ocr.setStyleSheet(f"color:{T.CYAN_B.name()};")
            tip = i18n.pick(
                "百分比来自游戏人物面板的本机 OCR 截图，不是遥测值；遥测只有 0–3 等级。",
                "The percentage comes from local OCR of the game character panel, not telemetry; "
                "telemetry only has levels 0–3.")
            if self._drug_ocr_error:
                tip += "\n" + self._drug_ocr_error
            self.lb_drug_ocr.setToolTip(tip)
        elif self._drug_ocr_error:
            self.lb_drug_ocr.setText(i18n.pick("药物浓度 OCR：本次未读到", "Drug concentration OCR: no reading"))
            self.lb_drug_ocr.setStyleSheet(f"color:{T.ORANGE.name()};")
            self.lb_drug_ocr.setToolTip(self._drug_ocr_error)
        else:
            self.lb_drug_ocr.setText(i18n.pick(
                "药物浓度 OCR：未读取（遥测只有 0–3 等级）",
                "Drug concentration OCR: not read (telemetry has only levels 0–3)"))
            self.lb_drug_ocr.setStyleSheet(f"color:{T.MUTED.name()};")
            self.lb_drug_ocr.setToolTip(i18n.pick(
                "点击左侧按钮读取游戏人物面板上的药物浓度百分比；需要游戏人物面板可见。",
                "Click the button on the left to read the drug concentration percentage from the "
                "in-game character panel; the panel must be visible."))

    def _on_drug_auto_toggled(self, checked: bool):
        if checked:
            self._drug_timer.start()
        else:
            self._drug_timer.stop()

    def _auto_drug_ocr(self):
        if not self.isVisible() or self._drug_ocr_busy:
            return
        self._read_drug_ocr(auto=True)

    def _read_drug_ocr(self, auto=False):
        if self._drug_ocr_busy:
            return
        self._drug_ocr_busy = True
        self.btn_drug_ocr.setEnabled(False)
        self.lb_drug_ocr.setText(i18n.pick("药物浓度 OCR：正在读取游戏画面…",
                                           "Drug concentration OCR: reading game screen..."))
        self.lb_drug_ocr.setStyleSheet(f"color:{T.MUTED.name()};")
        try:
            screen = QGuiApplication.primaryScreen()
            if screen is None:
                raise RuntimeError("primary screen unavailable")
            pm = screen.grabWindow(0)
            if pm.isNull() or pm.width() < 200 or pm.height() < 200:
                raise RuntimeError("primary screen capture failed")
            w, h = pm.width(), pm.height()
            x0, y0, x1, y1 = _DRUG_OCR_ROI
            crop = pm.copy(int(round(x0 * w)), int(round(y0 * h)),
                           max(1, int(round((x1 - x0) * w))),
                           max(1, int(round((y1 - y0) * h))))
            cache = scan_reader._ensure_cache_dir()
            if cache is None:
                raise RuntimeError("OCR cache directory unavailable")
            path = cache / f"drug_ocr_{time.time_ns()}.png"
            if not crop.save(str(path), "PNG"):
                raise RuntimeError("failed to save screen crop")
        except Exception as ex:  # noqa: BLE001
            self._drug_ocr_busy = False
            self.btn_drug_ocr.setEnabled(True)
            self._drug_ocr_error = i18n.pick(
                f"截取游戏画面失败：{type(ex).__name__}: {ex}",
                f"Game screen capture failed: {type(ex).__name__}: {ex}")
            self._update_drug_ocr_label()
            return

        def work():
            try:
                result = scan_reader.run_ocr(str(path), roi_px=None, variants=True)
            except Exception as ex:  # noqa: BLE001
                result = {"ok": False, "error": f"{type(ex).__name__}: {ex}"}
            try:
                self._drug_ocr_bridge.done.emit({"result": result, "path": str(path), "auto": auto})
            except RuntimeError:
                pass

        threading.Thread(target=work, name="drug-ocr", daemon=True).start()

    def _on_drug_ocr_done(self, payload):
        self._drug_ocr_busy = False
        self.btn_drug_ocr.setEnabled(True)
        p = Path(str((payload or {}).get("path") or ""))
        try:
            if str(p) and p.is_file():
                p.unlink()
        except OSError:
            pass
        result = (payload or {}).get("result") or {}
        parsed = parse_drug_ocr_result(result) if result.get("ok") else None
        if not result.get("ok") or parsed is None:
            detail = str(result.get("error") or "")
            if result.get("ok") and parsed is None:
                detail = i18n.pick(
                    "未在裁剪区找到「药物浓度」标签下方的百分比；请打开游戏人物面板并保持药物浓度区域可见。",
                    "No percentage was found below the Drug concentration label in the crop. Open the "
                    "in-game character panel and keep the drug concentration area visible.")
            self._drug_ocr_error = detail or i18n.pick("OCR 未读到药物浓度", "OCR could not read drug concentration")
            self._update_drug_ocr_label()
            return
        self._drug_ocr_error = ""
        self._drug_ocr = {
            "text": parsed["text"], "pct": parsed["pct"], "score": parsed.get("score"),
            "ts": time.time(), "source": "game-panel-ocr",
        }
        self.board.set_drug_ocr(self._drug_ocr)
        self._update_drug_ocr_label()
        try:
            self.drug_ocr_changed.emit(dict(self._drug_ocr))
        except RuntimeError:
            pass

    def showEvent(self, e):
        super().showEvent(e)
        if hasattr(self, "chk_drug_auto") and self.chk_drug_auto.isChecked():
            self._drug_timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        if hasattr(self, "_drug_timer"):
            self._drug_timer.stop()

    def update_frame(self, d: dict | None):
        d = d or {}
        if self._ocr_lang != i18n.get_language():
            self._retranslate_ocr()
        a = d.get("actor") or {}
        vit = a.get("vitals") or {}
        st = a.get("state") or {}
        env = a.get("environment") or {}
        self.board.set_data(vit, st, env)
        self.contract.set_contract((st.get("tracked_contract") or {}).get("details"))
        self.records.add_events(d.get("events"))
        self.crime.set_crime(st.get("crime_stat"))

        loc = st.get("location") or {}
        path = loc.get("path") or []
        hp = (vit.get("health") or {}).get("pct")
        med = "—" if hp is None else ("良好" if hp >= 80 else ("受伤" if hp >= 40 else "危重"))
        med_col = T.DIM if hp is None else (T.GREEN if hp >= 80 else (T.ORANGE if hp >= 40 else T.RED))
        rad = env.get("radiation")
        if rad is None:
            rad_txt, rad_col = "—", T.DIM
        elif rad <= 0.0:
            rad_txt, rad_col = "正常", T.GREEN
        elif rad < 0.01:
            rad_txt, rad_col = "低剂量", T.GREEN
        elif rad < 0.1:
            rad_txt, rad_col = "注意", T.ORANGE
        else:
            rad_txt, rad_col = "超标", T.RED
        op_mode = st.get("operator_mode") or "—"
        if op_mode in ("—", "未知") and st.get("operator_mode_present") is False:
            # 官方文档：operator_mode 只在就座时上报；步行/EVA 时区分“未上报”与“未知”。
            op_mode = i18n.pick("未上报（仅就座时）", "Not reported (seated only)")
        self.chips1.set_items([
            ("医疗情况", med, med_col),
            ("辐射暴露", rad_txt, rad_col),
            ("可呼吸大气", ("是" if env.get("breathable") else "否") if a else "—",
             T.GREEN if env.get("breathable") else T.ORANGE),
            ("操作模式", op_mode, T.GOLD),
        ] if a else [])
        self.chips2.set_items([
            ("当前状态", st.get("locomotion") or "—", T.CYAN_B),
            ("机组角色", st.get("crew_role") or "—", T.TEXT),
            ("当前位置", path[-1] if path else "—", T.TEXT),
            ("司法管辖", loc.get("jurisdiction") or ("停战区" if loc.get("armistice") else "—"), T.MUTED),
        ] if a else [])


# ===========================================================================
# 系统页（连接诊断与性能，只读）
# ===========================================================================
_RSI_STATUS_URL = "https://status.robertsspaceindustries.com/"


class _StatusBridge(QObject):
    """后台抓取 RSI 官方状态页 JSON 的线程→UI 信号桥。"""
    done = Signal(object)


_RSI_SYS_ZH = {"Platform": "平台（Platform）", "Persistent Universe": "持续宇宙（PU）",
               "Arena Commander": "竞技场指挥官（AC）"}
_RSI_STATUS_ZH = {
    "operational": ("正常", "ok"), "degraded_performance": ("性能下降", "warn"),
    "under_maintenance": ("维护中", "warn"), "maintenance": ("维护中", "warn"),
    "degraded": ("降级", "warn"), "partial_outage": ("部分中断", "bad"),
    "major_outage": ("严重中断", "bad"), "full_outage": ("完全中断", "bad"),
}


def _rsi_label_kind(st: str, fallback_label="", fallback_kind=""):
    zh, kind = _RSI_STATUS_ZH.get(str(st or "").lower(), (fallback_label or (st or "未知"),
                                                           fallback_kind or "unknown"))
    return zh, kind


class SystemsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        col1 = QVBoxLayout()
        col1.setSpacing(12)
        self.p_conn = Panel("连接", "")
        self.conn_rows = MetricGrid([], cols=1, row_h=32)
        self.p_conn.body.addWidget(self.conn_rows)
        self.conn_note = QLabel("")
        self.conn_note.setFont(font(12.0))
        self.conn_note.setWordWrap(True)
        self.conn_note.setStyleSheet("color:#7C99A8;")
        self.p_conn.body.addWidget(self.conn_note)
        col1.addWidget(self.p_conn)

        self.p_stream = Panel("数据流", "")
        self.stream_rows = MetricGrid([], cols=2, row_h=30)
        self.p_stream.body.addWidget(self.stream_rows)
        col1.addWidget(self.p_stream)

        # 原「量子航行」面板与飞船页/星图重复，这里换成外部官网（RSI Status）的服务器状态。
        self.p_rs = Panel("官方服务器状态", "RSI Status · 外部官网")
        self.rs_rows = MetricGrid([], cols=1, row_h=28)
        self.p_rs.body.addWidget(self.rs_rows)
        self.rs_note = QLabel("尚未获取官方状态…")
        self.rs_note.setFont(font(11.0))
        self.rs_note.setWordWrap(True)
        self.rs_note.setStyleSheet("color:#7C99A8;")
        self.p_rs.body.addWidget(self.rs_note)
        rs_btns = QHBoxLayout()
        rs_btns.setSpacing(8)
        self.btn_rs_refresh = QPushButton("刷新")
        self.btn_rs_open = QPushButton("打开官方状态页")
        for b in (self.btn_rs_refresh, self.btn_rs_open):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(26)
            b.setFont(font(11.5, 500))
            b.setStyleSheet(
                f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};border-radius:13px;"
                f"color:{T.MUTED.name()};padding:0 12px;}}"
                f"QPushButton:hover{{color:{T.CYAN_B.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_rs_refresh.clicked.connect(lambda: self.refresh_status(force=True))
        self.btn_rs_open.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(_RSI_STATUS_URL)))
        rs_btns.addWidget(self.btn_rs_refresh)
        rs_btns.addWidget(self.btn_rs_open)
        rs_btns.addStretch(1)
        self.p_rs.body.addLayout(rs_btns)
        col1.addWidget(self.p_rs, 1)
        col1.addStretch(1)
        root.addLayout(col1, 4)

        col2 = QVBoxLayout()
        col2.setSpacing(12)
        self.p_client = Panel("客户端性能", "Game Telemetry Debug Info")
        self.client_rows = MetricGrid([], cols=1, row_h=30)
        self.p_client.body.addWidget(self.client_rows)
        col2.addWidget(self.p_client)

        self.p_server = Panel("服务器与网络", "")
        self.server_rows = MetricGrid([], cols=1, row_h=30)
        self.p_server.body.addWidget(self.server_rows)
        self.server_note = QLabel("分片区域由分片 ID 推断（Google Cloud 区域命名），非官方字段；"
                                  "游戏未提供服务器人数。")
        self.server_note.setFont(font(11.0))
        self.server_note.setWordWrap(True)
        self.server_note.setStyleSheet("color:#4D6B7A;")
        self.p_server.body.addWidget(self.server_note)
        col2.addWidget(self.p_server)

        self.p_game = Panel("游戏会话", "")
        self.game_rows = MetricGrid([], cols=1, row_h=30)
        self.p_game.body.addWidget(self.game_rows)
        col2.addWidget(self.p_game)
        col2.addStretch(1)
        root.addLayout(col2, 4)

        self._rs_data = None
        self._rs_busy = False
        self._rs_bridge = _StatusBridge(self)
        self._rs_bridge.done.connect(self._on_rs_status)
        self._rs_timer = QTimer(self)
        self._rs_timer.setInterval(5 * 60 * 1000)   # 每 5 分钟自动刷新
        self._rs_timer.timeout.connect(lambda: self.refresh_status(force=True))
        self._rs_timer.start()
        self._apply_rs_rows()
        QTimer.singleShot(400, self.refresh_status)   # 启动后异步获取一次

    # ---- RSI 官方服务器状态 ------------------------------------------------
    def refresh_status(self, force: bool = False):
        if self._rs_busy:
            return
        self._rs_busy = True
        max_age = 0.0 if force else 60.0

        def work():
            try:
                import server_status
                data = server_status.fetch_status(max_age=max_age)
            except Exception as ex:  # noqa: BLE001
                data = {"ok": False, "error": f"{type(ex).__name__}: {ex}"}
            try:
                self._rs_bridge.done.emit(data)
            except RuntimeError:
                pass

        # daemon 线程：关闭窗口时即使网络请求还没结束也不会阻止进程退出/QThread 报错。
        threading.Thread(target=work, name="rsi-status", daemon=True).start()

    def _on_rs_status(self, data):
        self._rs_busy = False
        self._rs_data = data or {"ok": False, "error": "空响应"}
        self._apply_rs_rows()

    def _apply_rs_rows(self):
        d = self._rs_data
        if not d:
            rows = [("官方总体状态", "尚未获取", DIM), ("平台（Platform）", "—", DIM),
                    ("持续宇宙（PU）", "—", DIM), ("竞技场指挥官（AC）", "—", DIM),
                    ("最近公告", "—", DIM)]
            self.rs_note.setText("正在获取 RSI Status 官方服务器状态…")
            self.rs_note.setStyleSheet("color:#7C99A8;")
            self.rs_rows.set_rows(rows)
            return

        ok = bool(d.get("ok"))
        summary = d.get("summary") or ""
        if summary:
            zh, kind = _rsi_label_kind(summary, d.get("summary_label") or "", d.get("status_kind") or "")
            scol = {"ok": GREEN, "warn": ORANGE, "bad": RED}.get(kind, MUTED)
            sval = zh if ok else f"{zh}（上次缓存）"
        else:
            scol, sval = (ORANGE, "获取失败") if not ok else (MUTED, "—")
        rows = [("官方总体状态", sval, scol)]
        systems = {str(x.get("name")): x for x in (d.get("systems") or []) if isinstance(x, dict)}
        for key in ("Platform", "Persistent Universe", "Arena Commander"):
            x = systems.get(key) or {}
            st = x.get("status") or ""
            if st:
                zh, kind = _rsi_label_kind(st, x.get("status_label") or "", x.get("status_kind") or "")
                col = {"ok": GREEN, "warn": ORANGE, "bad": RED}.get(kind, MUTED)
                val = zh if ok else f"{zh}（缓存）"
            else:
                col, val = DIM, "—"
            rows.append((_RSI_SYS_ZH.get(key, key), val, col))
        issues = d.get("issues") or []
        if issues:
            it = issues[0]
            title = str(it.get("title") or "—")
            resolved = it.get("resolved")
            rows.append(("最近公告", title + ("（已解决）" if resolved else "（未解决）"),
                         MUTED if resolved else ORANGE))
        else:
            rows.append(("最近公告", "最近无公告" if ok else "—", DIM))
        self.rs_rows.set_rows(rows)
        if ok:
            ts = d.get("fetched_at")
            ttxt = time.strftime("%H:%M:%S", time.localtime(ts)) if ts else "—"
            stale = "（缓存）" if d.get("stale") else ""
            self.rs_note.setText(f"来源：RSI Status 官方状态页（外部官网）· 最近获取 {ttxt} {stale}。"
                                 "这是平台/PU/AC 的总体服务状态，不代表当前分片的实时负载。")
            self.rs_note.setStyleSheet("color:#7C99A8;")
        else:
            err = str(d.get("error") or "网络不可用")[:160]
            self.rs_note.setText(f"无法获取官方状态：{err}。可点击「打开官方状态页」查看。")
            self.rs_note.setStyleSheet(f"color:{ORANGE.name()};")

    def update_frame(self, d: dict | None, status: dict | None = None, fps: float | None = None,
                     last_seq=None, last_age=None):
        d = d or {}
        st = status or {}
        g = d.get("game") or {}
        dbg = g.get("debug") or {}
        v = d.get("vehicle") or {}
        a = d.get("actor") or {}

        conn_rows = [
            ("遥测服务", "127.0.0.1:2942", TEXT),
            ("连接状态", "已连接" if st.get("connected") else "未连接", GREEN if st.get("connected") else ORANGE),
            ("口令来源", st.get("passphrase_source") or "—", MUTED),
            ("归一化帧率", f"{fps:.1f} 帧/秒" if fps else "—", CYAN_B if fps else DIM),
            ("最近帧序号", str(last_seq) if last_seq is not None else "—", TEXT),
            ("数据年龄", f"{last_age:.1f} 秒" if last_age is not None else "—", TEXT if (last_age or 9) < 2 else ORANGE),
        ]
        self.conn_rows.set_rows(conn_rows)
        if st.get("error"):
            self.conn_note.setText("⚠ " + st["error"])
            self.conn_note.setStyleSheet("color:#F39800;")
        else:
            self.conn_note.setText("只读本机回环端口，不读写游戏内存、不修改游戏文件、不上传任何数据。口令从游戏 profiles 的 attributes.xml 只读发现。")
            self.conn_note.setStyleSheet("color:#7C99A8;")

        hdr = d.get("header") or {}
        srows = [
            ("帧序号", str(hdr.get("seq", "—")), TEXT),
            ("游戏时间戳", str(hdr.get("game_time", "—")), MUTED),
            ("载具子帧", "有" if d.get("vehicle") else "无", GREEN if d.get("vehicle") else DIM),
            ("人物子帧", "有" if d.get("actor") else "无", GREEN if d.get("actor") else DIM),
            ("武器子帧", "有" if d.get("weapons") else "无", GREEN if d.get("weapons") else DIM),
            ("炮塔子帧", "有" if d.get("turret") else "无", GREEN if d.get("turret") else DIM),
            ("事件数", str(len(d.get("events") or [])), TEXT),
            ("力反馈", "有" if d.get("force_feedback") else "无", GREEN if d.get("force_feedback") else DIM),
        ]
        self.stream_rows.set_rows(srows)

        if dbg:
            vram = dbg.get("vram") or {}
            net = dbg.get("net") or {}
            srv = dbg.get("server") or {}
            crows = [
                ("客户端 FPS", T.fmt(dbg.get("fps"), 1), CYAN_B if (dbg.get("fps") or 0) >= 30 else ORANGE),
                ("帧耗时", f"{T.fmt(dbg.get('frame_ms'), 2)} ms", TEXT),
                ("主线程 / 渲染", f"{T.fmt(dbg.get('main_ms'), 1)} / {T.fmt(dbg.get('render_ms'), 1)} ms", TEXT),
                ("GPU 耗时", f"{T.fmt(dbg.get('gpu_ms'), 1)} ms", TEXT),
                ("显存 已用 / 预算", f"{T.fmt_int(vram.get('used'))} / {T.fmt_int(vram.get('budget'))} MB", TEXT),
                ("网络 延迟 / 丢包", f"{T.fmt(net.get('ping'), 1)} ms / {T.fmt(net.get('loss'), 2)}%", TEXT),
                ("网络 下行 / 上行", f"{T.fmt(net.get('in_kbps'), 1)} / {T.fmt(net.get('out_kbps'), 1)} kb/s", TEXT),
            ]
            rrows = [
                ("服务器 FPS", T.fmt(srv.get("fps"), 1), TEXT),
                ("服务器帧耗时 最小 / 最大",
                 f"{T.fmt(srv.get('min_ms'), 1)} / {T.fmt(srv.get('max_ms'), 1)} ms", TEXT),
                ("卡顿次数", T.fmt_int(srv.get("hitch")), TEXT),
            ]
        else:
            crows = [("调试信息", "游戏未上报（需在游戏内开启 Game Telemetry Debug Info）", DIM)]
            rrows = [("服务器 FPS", "—", DIM), ("服务器帧耗时", "—", DIM), ("卡顿次数", "—", DIM)]
        # 分片信息：ID 来自 GameDebugInfo.shard_id，名称来自 shard_name（游戏不一定上报）。
        shard = core.shard_info(dbg.get("shard_id")) if dbg else None
        sid = (dbg.get("shard_id") or "—") if dbg else "—"
        sname = dbg.get("shard_name") if dbg else None
        region_txt = "—"
        region_col = DIM
        if shard:
            region_txt = shard.get("region_label") or "—"
            if shard.get("shard_no"):
                region_txt += f" · 分片 {shard['shard_no']}"
            region_col = CYAN_B if shard.get("region") != "未识别" else MUTED
        rrows += [
            ("分片 ID", sid, TEXT if dbg and dbg.get("shard_id") else DIM),
            ("分片名称", sname if sname else ("未上报（遥测未提供）" if dbg else "—"),
             TEXT if sname else MUTED),
            ("分片区域（由 ID 推断）", region_txt, region_col),
        ]
        self.client_rows.set_rows(crows)
        self.server_rows.set_rows(rrows)

        grows = [
            ("游戏状态", g.get("state") or "—", TEXT),
            ("暂停菜单", ("已打开" if g.get("menu_open") else "已关闭") if d.get("game") else "—",
             GOLD if g.get("menu_open") else MUTED),
            ("游戏模式", g.get("mode") or "—", MUTED),
            ("玩家", (a.get("state") or {}).get("player_name") or "—", TEXT),
        ]
        self.game_rows.set_rows(grows)


# ===========================================================================
# 星图页
# ===========================================================================
class _LegacyStarMapCanvas(QWidget):
    """星系轨道示意图：读取 assets/starmap.json 绘制，当前星系/地点高亮。"""

    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self._data = data
        self._system = next(iter(data.keys())) if data else ""
        self._highlight = []
        self.setMinimumSize(420, 360)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_system(self, key: str):
        if key in self._data:
            self._system = key
            self.update()

    def set_location_path(self, path: list):
        self._highlight = [str(x) for x in (path or [])]
        # 自动跟随当前星系
        head = self._highlight[0] if self._highlight else ""
        for k, s in self._data.items():
            if s.get("name") and s["name"] in head:
                if self._system != k:
                    self._system = k
                break
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(BG0)
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        # 星点背景（确定性伪随机，仅装饰）
        seed = 20261224
        for i in range(140):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x = (seed % 10000) / 10000.0 * w
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            y = (seed % 10000) / 10000.0 * h
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            rr = 0.5 + (seed % 100) / 100.0 * 1.1
            p.setBrush(alpha(QColor("#9FD8EA"), 30 + (seed % 60)))
            p.drawEllipse(QPointF(x, y), rr, rr)

        sysd = self._data.get(self._system)
        if not sysd:
            draw_text(p, QRectF(0, 0, w, h), "无星图数据", font(14), DIM, Qt.AlignCenter)
            p.end()
            return
        bodies = sysd.get("bodies") or []
        if not bodies:
            p.end()
            return
        cx, cy = w / 2.0, h / 2.0
        xs = [b["x"] for b in bodies]
        ys = [b["y"] for b in bodies]
        rs = [b["r"] for b in bodies]
        spanx = max(abs(min(xs)), abs(max(xs))) * 2 or 1
        spany = max(abs(min(ys)), abs(max(ys))) * 2 or 1
        scale = min((w * 0.42) / max(spanx / 2, 1), (h * 0.42) / max(spany / 2, 1))
        # 中心恒星
        gl = QColor(CYAN_B)
        p.setPen(Qt.NoPen)
        for gr, a in ((26, 18), (16, 34), (9, 70)):
            p.setBrush(alpha(GOLD, a))
            p.drawEllipse(QPointF(cx, cy), gr, gr)
        p.setBrush(GOLD)
        p.drawEllipse(QPointF(cx, cy), 4.5, 4.5)

        # 轨道环：过天体当前位置的椭圆
        for b in bodies:
            if b.get("kind") == "gateway":
                continue
            bx, by = cx + b["x"] * scale, cy - b["y"] * scale
            orbit = math.hypot(b["x"], b["y"]) * scale
            if orbit < 8:
                continue
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(alpha(CYAN, 48), 1.0))
            p.drawEllipse(QPointF(cx, cy), orbit, orbit)

        kind_col = {"planet": CYAN_B, "lagrange": GOLD, "gateway": PURPLE, "other": QColor("#7FD3C4")}
        f_name = font(11.5, 500)
        for b in bodies:
            bx, by = cx + b["x"] * scale, cy - b["y"] * scale
            kind = b.get("kind") or "other"
            col = kind_col.get(kind, TEXT)
            r = 4.0 + min(6.0, (b.get("r") or 10) / 14.0) if kind == "planet" else (3.2 if kind == "lagrange" else 4.6)
            if kind == "gateway":
                # 星门用菱形
                p.setBrush(alpha(PURPLE, 70))
                p.setPen(QPen(PURPLE, 1.4))
                p.drawPolygon([QPointF(bx, by - 6), QPointF(bx + 6, by), QPointF(bx, by + 6), QPointF(bx - 6, by)])
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(QPointF(bx, by), r, r)
                if kind == "planet":
                    p.setBrush(alpha(col, 40))
                    p.drawEllipse(QPointF(bx, by), r * 1.9, r * 1.9)
            # 命中高亮
            nm = str(b.get("name") or "")
            hit = any(h and (h == nm or h in nm or nm in h) for h in self._highlight) and kind != "lagrange"
            if hit:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(GOLD, 1.6))
                p.drawEllipse(QPointF(bx, by), 13, 13)
                p.setPen(QPen(alpha(GOLD, 170), 1.0))
                p.drawLine(QPointF(bx + 13, by), QPointF(bx + 26, by))
            if kind == "planet" or hit or kind == "gateway":
                label = nm
                if kind == "gateway":
                    label = nm
                draw_text(p, QRectF(bx + 14, by + 8, 110, 16), label, f_name,
                          GOLD if hit else (col if kind != "lagrange" else MUTED))
        # 左下角图例
        lx, ly = 14, h - 96
        legend = [("行星", CYAN_B), ("拉格朗日点", GOLD), ("跃迁星门", PURPLE), ("其他天体", QColor("#7FD3C4"))]
        for i, (lb, c) in enumerate(legend):
            yy = ly + i * 20
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(lx + 5, yy + 8), 4, 4)
            draw_text(p, QRectF(lx + 16, yy, 130, 16), lb, font(11.5), MUTED)
        p.end()


class _LegacyStarmapPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {}
        try:
            self._data = json.loads((ASSETS / "starmap.json").read_text(encoding="utf-8"))
        except Exception:
            self._data = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        title = QLabel("星图")
        title.setFont(font(15, 600))
        title.setStyleSheet("color:#7C99A8; letter-spacing:2px;")
        bar.addWidget(title)
        bar.addSpacing(10)
        self._btns = {}
        for k, s in self._data.items():
            b = QPushButton(s.get("name", k))
            b.setCheckable(True)
            b.setFont(font(12.5, 500))
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(30)
            b.setStyleSheet(
                "QPushButton{background:#102836;border:1px solid #1C3A4A;border-radius:15px;color:#9FBBC9;padding:0 16px;}"
                "QPushButton:hover{border-color:#2A576C;color:#DCEBF2;}"
                "QPushButton:checked{background:rgba(27,155,181,64);border-color:#59DFFF;color:#59DFFF;}")
            b.clicked.connect(lambda _=False, kk=k: self._select(kk))
            self._btns[k] = b
            bar.addWidget(b)
        bar.addStretch(1)
        self.info = QLabel("")
        self.info.setFont(font(12.5))
        self.info.setStyleSheet("color:#7C99A8;")
        bar.addWidget(self.info)
        root.addLayout(bar)
        self.canvas = StarMapCanvas(self._data)
        root.addWidget(self.canvas, 1)
        if self._data:
            first = next(iter(self._data))
            self._select(first)
        note = QLabel("轨道图为各星系天体相对位置示意图（数据来源：本地 assets/starmap.json 收录的玩家社区公开导出数据），不代表实时位置；金色圆环标记为角色当前所在星系内的匹配地点。")
        note.setFont(font(11.5))
        note.setWordWrap(True)
        note.setStyleSheet("color:#4D6B7A;")
        root.addWidget(note)

    def _select(self, key):
        self.canvas.set_system(key)
        for k, b in self._btns.items():
            b.setChecked(k == key)
        s = self._data.get(key) or {}
        self.info.setText(f"{s.get('name', '')}星系 · {len(s.get('bodies') or [])} 个天体")

    def update_frame(self, d: dict | None):
        d = d or {}
        a = d.get("actor") or {}
        path = ((a.get("state") or {}).get("location") or {}).get("path") or []
        self.canvas.set_location_path(path)
        for k, b in self._btns.items():
            b.setChecked(k == self.canvas._system)
        s = self._data.get(self.canvas._system) or {}
        where = path[0] if path else ""
        self.info.setText(f"{s.get('name', '')}星系 · {len(s.get('bodies') or [])} 个天体" + (f"  ·  当前位置：{where}" if where else ""))


# ===========================================================================
# 表情页
# ===========================================================================
EMOTE_ICONS = {
    "emote_agree": "👍", "emote_angry": "😠", "emote_atease": "🧍", "emote_attention": "🙋",
    "emote_blah": "🗣️", "emote_bored": "😑", "emote_bow": "🙇", "emote_burp": "😮",
    "emote_cheer": "🎉", "emote_chicken": "🐔", "emote_clap": "👏", "emote_come": "🫳",
    "emote_cry": "😢", "emote_dance": "💃", "emote_disagree": "👎", "emote_failure": "🤦",
    "emote_flex": "💪", "emote_flirt": "😘", "emote_gasp": "😲", "emote_gloat": "😏",
    "emote_greet": "🤝", "emote_laugh": "😄", "emote_launch": "🚀", "emote_point": "👉",
    "emote_rude": "😤", "emote_salute": "🫡", "emote_sit": "🪑", "emote_sleep": "😴",
    "emote_smell": "👃", "emote_taunt": "😜", "emote_threaten": "😡", "emote_wait": "⏳",
    "emote_wave": "👋", "emote_whistle": "🎵",
}


class EmoteButton(QPushButton):
    def __init__(self, text: str, icon_char: str = "", parent=None):
        super().__init__((icon_char + "  " + text) if icon_char else text, parent)
        self.setCheckable(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(56)
        self.setFont(font(15.5, 500))
        self.setEnabled(False)
        T.register_repaint(self)

    def update(self, *a):
        self.restyle()
        super().update(*a)

    def restyle(self):
        self.setStyleSheet(
            f"QPushButton{{background:{T.BG2.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:10px;color:{T.TEXT.name()};}}"
            f"QPushButton:hover{{background:{T.BG3.name()};border-color:{T.LINE_HI.name()};}}"
            f"QPushButton:pressed{{background:{T.CYAN.name()};color:{T.BLACK.name()};}}"
            f"QPushButton:disabled{{background:{T.BG1.name()};border-color:{T.LINE.name()};"
            f"color:{T.DIM.name()};}}")


class EmotesPage(QWidget):
    emote = Signal(str)

    def __init__(self, emote_names: list, emote_zh: dict, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)
        head = QHBoxLayout()
        t = QLabel("角色表情")
        t.setFont(font(15, 600))
        t.setStyleSheet("color:#7C99A8; letter-spacing:2px;")
        head.addWidget(t)
        self.status = QLabel("等待游戏上报可触发动作")
        self.status.setFont(font(12.5))
        self.status.setStyleSheet("color:#7C99A8;")
        head.addStretch(1)
        head.addWidget(self.status)
        root.addLayout(head)
        self.buttons = {}
        grid = QGridLayout()
        grid.setSpacing(10)
        # 6 列 × 最大 6 行：按钮比旧版（7 列 / 40px 高 / 13px 字）明显放大，仍一屏放得下。
        for i, name in enumerate(emote_names):
            b = EmoteButton(emote_zh.get(name, name), EMOTE_ICONS.get(name, ""))
            b.setToolTip(name)
            b.clicked.connect(lambda _=False, n=name: self.emote.emit(n))
            grid.addWidget(b, i // 6, i % 6)
            self.buttons[name] = b
        root.addLayout(grid)
        note = QLabel("点击表情会通过官方遥测服务的 TriggerGameAction 触发游戏内置表情动作；仅在游戏内开启「Game Telemetry Actions」且角色未处于禁触发场景时可用。按钮置灰表示游戏当前没有上报该动作。")
        note.setFont(font(11.5))
        note.setWordWrap(True)
        note.setStyleSheet("color:#4D6B7A;")
        root.addWidget(note)
        root.addStretch(1)

    def set_actions(self, actions: list):
        names = {a.get("name") for a in (actions or [])}
        for n, b in self.buttons.items():
            b.setEnabled(n in names)
        n_ok = sum(1 for n in self.buttons if n in names)
        self.status.setText(f"可触发 {n_ok} / {len(self.buttons)} 个表情动作")

    def show_result(self, name: str, text: str, ok: bool):
        self.status.setText(f"{self.buttons[name].text()}：{text}" if name in self.buttons else text)
        self.status.setStyleSheet(f"color:{'#33D69F' if ok else '#F39800'};")
        QTimer.singleShot(2600, self._reset_status)

    def _reset_status(self):
        n_ok = sum(1 for b in self.buttons.values() if b.isEnabled())
        self.status.setText(f"可触发 {n_ok} / {len(self.buttons)} 个表情动作")
        self.status.setStyleSheet("color:#7C99A8;")


# ===========================================================================
# 设置页
# ===========================================================================
class SettingsPage(QWidget):
    reconnect = Signal(dict)
    appearance = Signal(str, str)
    language = Signal(str)

    def __init__(self, version: str, parent=None):
        super().__init__(parent)
        self._loading = True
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

        card = Panel("遥测连接设置", "")
        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        lab = "color:#9FBBC9; font-size:13px;"
        edit_css = ("QLineEdit{background:#0B1E2B;border:1px solid #1C3A4A;border-radius:8px;color:#DCEBF2;"
                    "padding:6px 10px;font-size:13px;} QLineEdit:focus{border-color:#59DFFF;}")

        def add_row(r, label, w):
            l = QLabel(label)
            l.setStyleSheet(lab)
            form.addWidget(l, r, 0, Qt.AlignRight | Qt.AlignVCenter)
            form.addWidget(w, r, 1)

        self.ed_host = QLineEdit("127.0.0.1")
        self.ed_host.setStyleSheet(edit_css)
        add_row(0, "遥测服务地址", self.ed_host)
        self.ed_port = QLineEdit("2942")
        self.ed_port.setStyleSheet(edit_css)
        add_row(1, "端口", self.ed_port)
        self.ed_pw = QLineEdit()
        self.ed_pw.setEchoMode(QLineEdit.Password)
        self.ed_pw.setPlaceholderText("留空 = 自动从运行中的游戏配置读取口令")
        self.ed_pw.setStyleSheet(edit_css)
        add_row(2, "遥测口令", self.ed_pw)
        self.ed_attr = QLineEdit()
        self.ed_attr.setPlaceholderText("留空 = 自动在游戏目录查找 attributes.xml")
        self.ed_attr.setStyleSheet(edit_css)
        add_row(3, "attributes.xml 路径", self.ed_attr)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("保存并重连")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setFixedHeight(36)
        self.btn_save.setFont(font(13, 600))
        self.btn_save.setStyleSheet(
            "QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;padding:0 22px;}"
            "QPushButton:hover{background:#59DFFF;}")
        self.btn_save.clicked.connect(self._save)
        btn_row.addWidget(self.btn_save)
        self.btn_reset = QPushButton("恢复默认")
        self.btn_reset.setCursor(Qt.PointingHandCursor)
        self.btn_reset.setFixedHeight(36)
        self.btn_reset.setFont(font(13, 500))
        self.btn_reset.setStyleSheet(
            "QPushButton{background:transparent;border:1px solid #2A576C;border-radius:8px;color:#9FBBC9;padding:0 18px;}"
            "QPushButton:hover{color:#DCEBF2;border-color:#59DFFF;}")
        self.btn_reset.clicked.connect(self._reset)
        btn_row.addWidget(self.btn_reset)
        btn_row.addStretch(1)
        self.save_msg = QLabel("")
        self.save_msg.setFont(font(12.5))
        self.save_msg.setStyleSheet("color:#33D69F;")
        btn_row.addWidget(self.save_msg)
        form.addLayout(btn_row, 4, 1)
        form.setColumnStretch(1, 1)
        card.body.addLayout(form)
        root.addWidget(card)

        # ---- 外观与主题（语音已独立成「语音」设置页）----
        card_ap = Panel("外观与主题", "")
        ap = QGridLayout()
        ap.setHorizontalSpacing(12)
        ap.setVerticalSpacing(10)

        def ap_row(r, label, w):
            l = QLabel(label)
            l.setStyleSheet(lab)
            ap.addWidget(l, r, 0, Qt.AlignRight | Qt.AlignVCenter)
            ap.addWidget(w, r, 1)

        combo_css = (
            f"QComboBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};border-radius:8px;"
            f"color:{T.TEXT.name()};padding:5px 10px;font-size:13px;}}"
            f"QComboBox:focus{{border-color:{T.CYAN_B.name()};}}"
            f"QComboBox QAbstractItemView{{background:{T.BG1.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE.name()};selection-background-color:{T.CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        self.cmb_theme = QComboBox()
        # 显示文本可被本地化，真正保存的主题名放在 userData 里（中文原名）。
        for _theme_name in T.THEMES:
            self.cmb_theme.addItem(_theme_name, _theme_name)
        self.cmb_theme.setStyleSheet(combo_css)
        self.cmb_theme.currentIndexChanged.connect(self._on_appearance_changed)
        ap_row(0, "界面主题", self.cmb_theme)
        self.ed_accent = QLineEdit()
        self.ed_accent.setPlaceholderText("#RRGGBB，留空 = 使用主题默认强调色")
        self.ed_accent.setStyleSheet(edit_css)
        self.ed_accent.editingFinished.connect(self._on_appearance_changed)
        ap_row(1, "自定义强调色", self.ed_accent)
        self.lb_appearance = QLabel("选择主题或修改强调色后立即预览并保存；语音提示已移到左侧「语音」设置页。")
        self.lb_appearance.setFont(font(11.5))
        self.lb_appearance.setStyleSheet(f"color:{T.DIM.name()};")
        self.lb_appearance.setWordWrap(True)
        ap.addWidget(self.lb_appearance, 2, 0, 1, 2)
        lrow = QHBoxLayout()
        lrow.setSpacing(10)
        self.btn_log_dir = QPushButton("打开日志目录")
        self.btn_log_zip = QPushButton("导出诊断包")
        for b in (self.btn_log_dir, self.btn_log_zip):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(30)
            b.setFont(font(12.5, 500))
            b.setStyleSheet(
                f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
                f"border-radius:8px;color:{T.MUTED.name()};padding:0 16px;}}"
                f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_log_dir.clicked.connect(self._open_logs)
        self.btn_log_zip.clicked.connect(self._export_logs)
        lrow.addWidget(self.btn_log_dir)
        lrow.addWidget(self.btn_log_zip)
        self.log_msg = QLabel("")
        self.log_msg.setFont(font(12))
        self.log_msg.setStyleSheet(f"color:{T.MUTED.name()};")
        self.log_msg.setWordWrap(True)
        lrow.addWidget(self.log_msg, 1)
        lw = QWidget()
        lw.setLayout(lrow)
        ap_row(4, "程序日志", lw)
        ap.setColumnStretch(1, 1)
        card_ap.body.addLayout(ap)
        tip = QLabel("外观变更即时生效并写入本机配置；导出的诊断包（日志 + 脱敏配置 + 环境信息）可直接提交到 GitHub 仓库的 Issues 便于排查错误。")
        tip.setFont(font(11.5))
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{T.DIM.name()};")
        card_ap.body.addWidget(tip)
        root.addWidget(card_ap)

        # ---- 界面语言（即时切换 + 离线翻译）----
        card_lang = Panel("界面语言", "")
        lg = QGridLayout()
        lg.setHorizontalSpacing(12)
        lg.setVerticalSpacing(10)
        lb_lang = QLabel("显示语言")
        lb_lang.setStyleSheet(lab)
        lg.addWidget(lb_lang, 0, 0, Qt.AlignRight | Qt.AlignVCenter)
        self.cmb_language = QComboBox()
        for _code, _name in i18n.LANGUAGES.items():
            self.cmb_language.addItem(_name, _code)
        self.cmb_language.setStyleSheet(combo_css)
        self.cmb_language.setMinimumWidth(220)
        self.cmb_language.currentIndexChanged.connect(self._on_language_changed)
        lg.addWidget(self.cmb_language, 0, 1)
        self.lang_msg = QLabel("")
        self.lang_msg.setFont(font(12))
        self.lang_msg.setStyleSheet(f"color:{T.GREEN.name()};")
        lg.addWidget(self.lang_msg, 0, 2)
        hint_lang = QLabel(
            "切换后立即生效并保存，无需重启。英文界面由程序内置的离线翻译提供，"
            "不会联网；部分游戏专有名词、玩家名或社区数据名可能仍保留中文。")
        hint_lang.setFont(font(11.5))
        hint_lang.setStyleSheet(f"color:{T.DIM.name()};")
        hint_lang.setWordWrap(True)
        lg.addWidget(hint_lang, 1, 0, 1, 3)
        lg.setColumnStretch(1, 1)
        card_lang.body.addLayout(lg)
        root.addWidget(card_lang)

        card2 = Panel("在游戏里开启遥测", "")
        steps = QLabel(
            "1. 进入游戏：Options → Comms, FOIP, VR & Head Tracking → 滚到最下方。\n"
            "2. 将 Game Telemetry 设为 Yes；可选开启 Game Telemetry Actions（允许本程序触发表情）与\n"
            "    Game Telemetry Debug Info（每帧附带性能与网络统计）。\n"
            "3. 口令为空时游戏会自动生成并保存到 profile；点击 Game Telemetry Passphrase 可复制。\n"
            "4. 也可以把以下配置写入 StarCitizen/LIVE/user.cfg（本程序不会修改游戏文件）：\n"
            "     server.game.telemetry.enabled = 1\n"
            "     server.game.telemetry.stream.interval.ms = 50\n"
            "     server.game.telemetry.debug.displayinfo = 1\n"
            "     server.game.telemetry.trigger.actions.enabled = 1")
        steps.setFont(font(13.0))
        steps.setStyleSheet("color:#9FBBC9; line-height:150%;")
        steps.setWordWrap(True)
        steps.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card2.body.addWidget(steps)
        root.addWidget(card2)

        card3 = Panel("关于", "")
        about = QLabel(
            f"{T.APP_NAME} {version} —— 星际公民实时遥测驾驶舱（非官方社区工具）。\n"
            "数据来源：星际公民客户端本机遥测服务（gRPC，127.0.0.1:2942，SDK 5.0 协议 sc.game.telemetry.v1）。\n"
            "本程序只读本机回环端口，不读取游戏内存、不注入、不修改游戏文件、不上传任何数据。\n"
            "界面为纯 Qt 自绘；舰影图鉴与星图坐标来自本地已收录资源，未收录的舰船不显示舰影。\n"
            "扫描页矿脉档案来自 SCMDB（scmdb.net，已获作者书面授权），为离线参考数据，非实时扫描结果。\n"
            "感谢社区参考：玩家社区公开导出的数据（面板信息架构）、星寻者（弧形护盾视觉）、SCMDB（采矿数据）。")
        about.setFont(font(13.0))
        about.setStyleSheet("color:#9FBBC9; line-height:150%;")
        about.setWordWrap(True)
        card3.body.addWidget(about)
        root.addWidget(card3)
        root.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)

    def load(self, cfg: dict):
        self._loading = True
        self.ed_host.setText(cfg.get("host") or "127.0.0.1")
        self.ed_port.setText(str(cfg.get("port") or 2942))
        self.ed_pw.setText(cfg.get("passphrase") or "")
        self.ed_attr.setText(cfg.get("attributes_path") or "")
        theme_name = cfg.get("theme") or T.CURRENT_THEME
        i = self.cmb_theme.findData(theme_name)
        self.cmb_theme.setCurrentIndex(i if i >= 0 else 0)
        self.ed_accent.setText(cfg.get("accent") or "")
        lang = cfg.get("language") or i18n.get_language()
        j = self.cmb_language.findData(lang)
        self.cmb_language.setCurrentIndex(j if j >= 0 else 0)
        self._loading = False

    def _reset(self):
        self._loading = True
        self.ed_host.setText("127.0.0.1")
        self.ed_port.setText("2942")
        self.ed_pw.setText("")
        self.ed_attr.setText("")
        self.cmb_theme.setCurrentIndex(0)
        self.ed_accent.setText("")
        self._loading = False
        self._save()

    def _on_appearance_changed(self, *_):
        """主题/强调色即时生效并保存（语音设置已独立到 VoicePage，不再混在这里）。"""
        if getattr(self, "_loading", True):
            return
        accent = self.ed_accent.text().strip()
        if accent and not QColor(accent).isValid():
            self.save_msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.save_msg.setText("强调色无效，应为 #RRGGBB")
            return
        self.save_msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.save_msg.setText("外观已应用并保存")
        self.appearance.emit(self.cmb_theme.currentData() or "深青", accent)
        QTimer.singleShot(2600, lambda: self.save_msg.setText(""))

    def _on_language_changed(self, *_):
        """界面语言：立即切换并保存（独立于重连，不会打断遥测）。"""
        if getattr(self, "_loading", True):
            return
        lang = self.cmb_language.currentData() or "zh"
        self.language.emit(lang)
        self.lang_msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.lang_msg.setText("语言已切换并保存")
        QTimer.singleShot(2600, lambda: self.lang_msg.setText(""))

    def _save(self):
        try:
            port = int(self.ed_port.text().strip() or "2942")
            if not (1 <= port <= 65535):
                raise ValueError
        except ValueError:
            self.save_msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.save_msg.setText("端口无效")
            return
        accent = self.ed_accent.text().strip()
        if accent and not QColor(accent).isValid():
            self.save_msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.save_msg.setText("强调色无效，应为 #RRGGBB")
            return
        cfg = {
            "host": self.ed_host.text().strip() or "127.0.0.1",
            "port": port,
            "passphrase": self.ed_pw.text(),
            "attributes_path": self.ed_attr.text().strip(),
            "theme": self.cmb_theme.currentData() or "深青",
            "accent": accent,
            "language": self.cmb_language.currentData() or i18n.get_language(),
        }
        self.save_msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.save_msg.setText("已应用，正在重连…")
        self.reconnect.emit(cfg)
        QTimer.singleShot(2600, lambda: self.save_msg.setText(""))

    def _open_logs(self):
        try:
            log.open_dir()
            self.log_msg.setText(f"日志目录：{log.LOG_DIR}")
        except Exception as ex:  # noqa: BLE001
            self.log_msg.setText(f"打开失败：{ex}")

    def _export_logs(self):
        dest, _ = QFileDialog.getSaveFileName(
            self, i18n.tr("导出诊断包"), str(Path.home() / "Desktop" /
                                   time.strftime("starhelm_diag_%Y%m%d_%H%M%S.zip")),
            i18n.tr("ZIP 压缩包 (*.zip)"))
        if not dest:
            return
        try:
            path = log.export_zip(Path(dest).parent)
            self.log_msg.setText(f"已导出：{path}（可提交到 GitHub Issues）")
        except Exception as ex:  # noqa: BLE001
            self.log_msg.setText(f"导出失败：{ex}")


# ===========================================================================
# 待机页内容（未检测到遥测数据时）
# ===========================================================================
class StandbyContent(QWidget):
    """待机窗口：只有连接状态与服务自检，不展示任何臆造的仪表数值。"""

    reconnect = Signal()
    quit_app = Signal()
    open_page = Signal(str)   # 不依赖遥测直接打开页面：character / settings / ""（全部页面）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(560, 410)
        self.setWindowTitle(f"{T.APP_NAME} · 等待遥测数据")
        self._logo = QPixmap(str(ASSETS / "app_icon.png"))
        if self._logo.isNull():
            self._logo = None
        self._status = {"connected": False, "error": "", "passphrase_source": ""}
        self._phase = "starting"
        # 等待遥测时也能直接进入页面（尤其人物页的「自愿赞助」和设置页）。
        self.btn_open_character = QPushButton("人物 / 赞助", self)
        self.btn_open_settings = QPushButton("设置", self)
        self.btn_open_all = QPushButton("全部页面", self)
        style = (
            f"QPushButton{{background:{BG2.name()};border:1px solid {LINE_HI.name()};"
            f"border-radius:7px;color:{T.TEXT.name()};padding:0 8px;}}"
            f"QPushButton:hover{{background:{BG3.name()};border-color:{CYAN_B.name()};}}"
            f"QPushButton:focus{{border-color:{CYAN_B.name()};}}")
        for i, b in enumerate((self.btn_open_character, self.btn_open_settings, self.btn_open_all)):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.TabFocus)
            b.setFixedSize(150, 30)
            b.move(45 + i * 160, 366)
            b.setFont(font(11.5, 600))
            b.setStyleSheet(style)
            b.setToolTip("不需要遥测连接，直接打开该页面；实时数值显示为「未上报」。")
        self.btn_open_character.clicked.connect(lambda: self.open_page.emit("character"))
        self.btn_open_settings.clicked.connect(lambda: self.open_page.emit("settings"))
        self.btn_open_all.clicked.connect(lambda: self.open_page.emit(""))

    def set_status(self, st: dict, phase: str):
        self._status = dict(st or {})
        self._phase = phase
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        # 背景
        p.fillRect(0, 0, w, h, BG0)
        p.setPen(QPen(LINE, 1.0))
        p.drawRect(QRectF(0.5, 0.5, w - 1, h - 1))
        # 顶部品牌条
        p.setPen(Qt.NoPen)
        p.setBrush(BG2)
        p.drawRect(QRectF(0, 0, w, 78))
        p.setBrush(CYAN)
        p.drawRect(QRectF(0, 76, w, 2))
        # 徽标：正式 logo（缺图时回退金色圆标）
        if self._logo is not None:
            p.drawPixmap(25, 18, 42, 42, self._logo)
        else:
            p.setBrush(alpha(GOLD, 40))
            p.setPen(QPen(GOLD, 1.6))
            p.drawEllipse(QPointF(46, 39), 21, 21)
            draw_text(p, QRectF(25, 18, 42, 42), "枢", font(21, 700), GOLD, Qt.AlignCenter)
        draw_text(p, QRectF(80, 18, 340, 30), T.APP_NAME, font(22, 700), TEXT)
        draw_text(p, QRectF(80, 48, 400, 18), T.APP_SUB + "  ·  v" + T.VERSION, font(12.5), MUTED)

        st = self._status
        connected = bool(st.get("connected"))
        err = st.get("error") or ""
        src = st.get("passphrase_source") or ""

        # 状态灯
        col = GREEN if connected else (ORANGE if err else CYAN_B)
        paint_led(p, 46, 122, 7, col, on=True)
        if self._phase == "ready":
            head = "已检测到遥测数据"
            sub = "正在打开驾驶舱…"
        elif connected:
            head = "已连接遥测服务，等待数据帧"
            sub = "游戏尚未上报载具或角色数据（可能仍在加载、主菜单或未进入游戏）"
        elif err:
            head = "尚未检测到遥测数据"
            sub = err
        else:
            head = "正在检测本机遥测服务"
            sub = "正在读取游戏口令并连接 127.0.0.1:2942…"
        draw_text(p, QRectF(64, 104, w - 90, 36), head, font(17, 600), TEXT)
        draw_text(p, QRectF(64, 140, w - 90, 44), sub, font(12.5), ORANGE if (err and not connected) else MUTED,
                  elide=False)

        # 自检三项
        y0 = 202
        rows = [
            ("遥测口令", "已自动读取" if src else ("等待发现" if not err else "未找到"),
             GREEN if src else (ORANGE if err else MUTED)),
            ("服务地址", "127.0.0.1:2942", MUTED),
            ("数据状态", "等待真实数据帧" if not err else "未收到数据", CYAN_B if not err else ORANGE),
        ]
        for i, (k, v, c) in enumerate(rows):
            y = y0 + i * 28
            p.setPen(QPen(alpha(LINE, 200), 1))
            p.drawLine(QPointF(32, y - 4), QPointF(w - 32, y - 4))
            draw_text(p, QRectF(32, y, 110, 22), k, font(12.5), DIM)
            draw_text(p, QRectF(150, y, w - 182, 22), v, font(12.5, 500), c)

        # 底部提示
            draw_text(p, QRectF(32, 292, w - 64, 20),
                      "未检测到遥测数据前不显示任何仪表数值，也不会生成模拟数据。", font(11.5), DIM)
            draw_text(p, QRectF(32, 312, w - 64, 20),
                      "请启动星际公民并开启 Game Telemetry（设置页有步骤说明）。", font(11.5), DIM)
            draw_text(p, QRectF(32, 338, w - 64, 20),
                      "无需遥测，可直接打开页面：", font(11.0, 600), CYAN_B)
            p.end()

    def mouseDoubleClickEvent(self, e):
        self.reconnect.emit()


# ===========================================================================
# 扫描页（离线矿脉档案 + 实时位置/事件；协议未上报扫描数据，绝不伪造实时扫描结果）
# ===========================================================================
_RARITY_ZH = {"common": "常见", "uncommon": "少见", "rare": "稀有",
              "epic": "史诗", "legendary": "传奇"}
_SYS_ZH = {"Stanton": "斯坦顿", "Pyro": "派罗", "Nyx": "尼克斯"}


class _LegacyScanPage(QWidget):
    """扫描界面：左侧扫描结果（实时区 + 选定矿脉组成），右侧矿脉档案/精炼厂/产地。

    数据底：assets/scmdb_mining.json（SCMDB，已获作者书面授权，署名 scmdb.net）
    中文名：assets/ore_names_zh.json。官方遥测协议（SDK 5.0）未上报采矿扫描帧，
    因此本页矿物档案为离线参考，实时区只显示真实位置与角色事件。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = {}
        self._zh = {}
        self._elements = []
        self._comp_by_guid = {}
        try:
            self._db = json.loads((ASSETS / "scmdb_mining.json").read_text(encoding="utf-8"))
            self._zh = (json.loads((ASSETS / "ore_names_zh.json").read_text(encoding="utf-8"))
                        .get("names") or {})
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("加载矿脉档案失败: %s", ex)
        self._elements = self._db.get("elements") or []
        for c in self._db.get("compositions") or []:
            self._comp_by_guid[c.get("id")] = c
        self._events_seen = []

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        banner = QLabel("离线矿脉档案 · 非实时扫描结果 —— 官方遥测协议（SDK 5.0）未上报采矿扫描数据，"
                        "以下矿物/矿脉/精炼厂信息为 SCMDB 离线参考；实时区仅显示遥测真实上报的位置与事件。")
        banner.setFont(font(12.5, 600))
        banner.setWordWrap(True)
        banner.setStyleSheet(f"color:{T.GOLD.name()};background:{T.BG1.name()};"
                             f"border:1px solid {T.LINE.name()};border-radius:10px;padding:8px 12px;")
        root.addWidget(banner)

        cols = QHBoxLayout()
        cols.setSpacing(12)

        # ---- 左列：扫描结果 ----
        left = QVBoxLayout()
        left.setSpacing(12)
        card_rt = Panel("扫描结果 · 实时", "遥测实时上报")
        self.rt_grid = MetricGrid([
            ("当前位置", "—", T.TEXT),
            ("司法管辖", "—", T.MUTED),
                ("最近事件", "暂无事件", T.MUTED),
        ], cols=1, row_h=30)
        card_rt.body.addWidget(self.rt_grid)
        left.addWidget(card_rt)

        card_comp = Panel("矿脉组成 · 离线档案", "")
        self.comp_title = QLabel("选择矿物后显示其矿脉组成")
        self.comp_title.setFont(font(14, 700))
        self.comp_title.setStyleSheet(f"color:{T.GOLD.name()};")
        card_comp.body.addWidget(self.comp_title)
        self.comp_bars = QWidget()
        self.comp_bars.setMinimumHeight(64)
        T.register_repaint(self.comp_bars)
        self.comp_bars.paintEvent = self._paint_comp_bars
        card_comp.body.addWidget(self.comp_bars)
        self.comp_list = QListWidget()
        self.comp_list.setFont(font(12.5))
        self.comp_list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;color:{T.TEXT.name()};}}"
            f"QListWidget::item{{padding:3px 2px;}}")
        self.comp_list.setMinimumHeight(150)
        card_comp.body.addWidget(self.comp_list, 1)
        self._comp_parts = []
        left.addWidget(card_comp, 1)
        lw = QWidget()
        lw.setLayout(left)
        cols.addWidget(lw, 5)

        # ---- 右列：矿物选择 + 档案 + 精炼厂 + 产地 ----
        right = QVBoxLayout()
        right.setSpacing(12)
        card_sel = Panel("矿脉档案 · 选择矿物", "")
        self.cmb_ore = QComboBox()
        self.cmb_ore.setFont(font(13))
        self.cmb_ore.setStyleSheet(
            f"QComboBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:8px;color:{T.TEXT.name()};padding:6px 10px;}}"
            f"QComboBox QAbstractItemView{{background:{T.BG1.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE.name()};selection-background-color:{T.CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        for el in self._elements:
            self.cmb_ore.addItem(self._ore_label(el))
        self.cmb_ore.currentIndexChanged.connect(self._select_ore)
        card_sel.body.addWidget(self.cmb_ore)
        self.ore_grid = MetricGrid([
            ("密度", "—", T.TEXT),
            ("扫描特征", "—", T.CYAN_B),
            ("地面扫描特征", "—", T.MUTED),
            ("稀有度", "—", T.GOLD),
            ("不稳定度", "—", T.ORANGE),
            ("抗性", "—", T.MUTED),
        ], cols=2, row_h=30)
        card_sel.body.addWidget(self.ore_grid)
        right.addWidget(card_sel)

        card_ref = Panel("精炼厂 · 离线档案", "")
        self.ref_list = QListWidget()
        self.ref_list.setFont(font(12.5))
        self.ref_list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;color:{T.TEXT.name()};}}"
            f"QListWidget::item{{padding:3px 2px;}}")
        for r in self._db.get("refineries") or []:
            sys_zh = _SYS_ZH.get(r.get("system"), r.get("system") or "")
            self.ref_list.addItem(f"{r.get('name', '')}    ·    {sys_zh}星系")
        card_ref.body.addWidget(self.ref_list)
        right.addWidget(card_ref, 1)

        card_loc = Panel("矿脉产地 · 离线档案", "")
        self.loc_list = QListWidget()
        self.loc_list.setFont(font(12.5))
        self.loc_list.setStyleSheet(
            f"QListWidget{{background:transparent;border:none;color:{T.TEXT.name()};}}"
            f"QListWidget::item{{padding:3px 2px;}}")
        card_loc.body.addWidget(self.loc_list)
        right.addWidget(card_loc, 1)
        rw = QWidget()
        rw.setLayout(right)
        cols.addWidget(rw, 6)
        root.addLayout(cols, 1)

        ver = self._db.get("gameVersion") or ""
        foot = QLabel(f"数据来源：SCMDB (scmdb.net) · 游戏版本 {ver} · 离线参考，非实时扫描结果。"
                      "矿脉组成百分比为游戏数据文件的理论区间，实际扫描值以游戏内为准。")
        foot.setFont(font(11.5))
        foot.setWordWrap(True)
        foot.setStyleSheet(f"color:{T.DIM.name()};")
        root.addWidget(foot)

        if self._elements:
            self._select_ore(0)

    # -- 工具 ---------------------------------------------------------------
    def _ore_label(self, el: dict) -> str:
        raw = (el.get("materialName") or el.get("name") or "").strip()
        base = re.sub(r"\s*\((Ore|Raw|Pure)\)\s*$", "", raw, flags=re.I)
        zh = self._zh.get(base.lower()) or self._zh.get(raw.lower())
        return f"{zh}  {base}" if zh else base

    def _select_ore(self, idx: int):
        if not (0 <= idx < len(self._elements)):
            return
        el = self._elements[idx]
        raw = (el.get("materialName") or el.get("name") or "").strip()
        base = re.sub(r"\s*\((Ore|Raw|Pure)\)\s*$", "", raw, flags=re.I)
        zh = self._zh.get(base.lower()) or self._zh.get(raw.lower()) or base
        self.comp_title.setText(f"{zh}（{base}）· 矿脉组成")
        rar = el.get("rarity")
        self.ore_grid.set_rows([
            ("密度", f"{T.fmt(el.get('density'), 2)} g/cm³", T.TEXT),
            ("扫描特征", T.fmt_int(el.get("scanSignature")), T.CYAN_B),
            ("地面扫描特征", T.fmt_int(el.get("groundScanSignature")), T.MUTED),
            ("稀有度", _RARITY_ZH.get(rar, "未标注"), T.GOLD),
            ("不稳定度", T.fmt(el.get("instability"), 1), T.ORANGE),
            ("抗性", T.fmt(el.get("resistance"), 2), T.MUTED),
        ])
        # 找到含该元素的矿脉组成（按 elementGuid 或名称匹配）
        eid = el.get("id")
        comps = []
        for c in self._db.get("compositions") or []:
            for part in c.get("parts") or []:
                if part.get("elementGuid") == eid or (
                        part.get("elementName") or "").startswith(base):
                    comps.append(c)
                    break
        comp = comps[0] if comps else None
        self._comp_parts = (comp or {}).get("parts") or []
        self.comp_list.clear()
        if comp:
            self.comp_title.setText(f"{zh}（{base}）· {comp.get('name', '')}")
            for part in self._comp_parts:
                en = part.get("elementName") or ""
                eb = re.sub(r"\s*\((Ore|Raw|Pure)\)\s*$", "", en, flags=re.I)
                ez = self._zh.get(eb.lower()) or eb
                lo, hi = part.get("minPercent"), part.get("maxPercent")
                prob = part.get("probability")
                txt = f"{ez}    {T.fmt(lo, 1)}% – {T.fmt(hi, 1)}%"
                if prob is not None and prob < 1.0:
                    txt += f"    出现概率 {T.fmt(prob * 100, 0)}%"
                self.comp_list.addItem(txt)
        else:
            self.comp_list.addItem("未收录该矿物的矿脉组成数据")
        self.comp_bars.update()
        # 产地：匹配 compositionGuid
        self.loc_list.clear()
        cids = {c.get("id") for c in comps}
        seen = set()
        for loc in self._db.get("locations") or []:
            hit = False
            for g in loc.get("groups") or []:
                for dep in g.get("deposits") or []:
                    if dep.get("compositionGuid") in cids:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                key = (loc.get("locationName"), loc.get("system"))
                if key in seen:
                    continue
                seen.add(key)
                sys_zh = _SYS_ZH.get(loc.get("system"), loc.get("system") or "")
                self.loc_list.addItem(f"{loc.get('locationName', '')}    ·    {sys_zh}星系")
        if self.loc_list.count() == 0:
            self.loc_list.addItem("未收录该矿物的产地数据")

    def _paint_comp_bars(self, e):
        """组成分段块：每个 part 一段，宽度按区间中值占比，白色分段（参考截图样式）。"""
        p = QPainter(self.comp_bars)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.comp_bars.width(), self.comp_bars.height()
        p.setPen(Qt.NoPen)
        p.setBrush(T.BG2)
        p.drawRoundedRect(QRectF(0, 0, w, h), 10, 10)
        parts = self._comp_parts
        if not parts:
            T.draw_text(p, QRectF(12, 0, w - 24, h), "暂无组成数据", font(12.5), T.DIM)
            p.end()
            return
        mids = [max(0.0, ((pt.get("minPercent") or 0) + (pt.get("maxPercent") or 0)) / 2)
                for pt in parts]
        total = sum(mids) or 1.0
        x = 10.0
        gap = 4.0
        avail = w - 20 - gap * (len(parts) - 1)
        for i, m in enumerate(mids):
            seg_w = max(6.0, avail * m / total)
            col = T.mix(T.TEXT, T.CREAM, 0.6) if i % 2 == 0 else T.mix(T.CYAN_B, T.TEXT, 0.35)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, h * 0.28, seg_w, h * 0.44), 4, 4)
            x += seg_w + gap
        p.end()

    # -- 实时帧 -------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        a = d.get("actor") or {}
        st = a.get("state") or {}
        loc = st.get("location") or {}
        path = loc.get("path") or []
        where = " / ".join(path) if path else "—"
        juris = loc.get("jurisdiction") or ("停战区" if loc.get("armistice") else "—")
        evs = d.get("events") or []
        if evs and evs != self._events_seen:
            self._events_seen = list(evs)
        ev_txt = "、".join(self._events_seen[-3:]) if self._events_seen else "暂无事件"
        self.rt_grid.set_rows([
            ("当前位置", where, T.TEXT),
            ("司法管辖", juris, T.MUTED),
            ("最近事件", ev_txt, T.CYAN_B if self._events_seen else T.MUTED),
        ])
