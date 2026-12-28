# -*- coding: utf-8 -*-
"""扫描页 · 按用户原版「桌面端 04 · 作业扫描」重做。

三块内容：
  1. 左：扫描面板读数（屏幕 OCR，需人工确认）或 SCMDB 离线矿脉理论档案（显著标注非实时）
  2. 右上：作业操作。操作模式来自官方 actor.state.operator_mode（仅就座时上报）；
     可用按钮通过官方 TriggerGameAction 触发（先读取 ListTriggerableActions）。
  3. 右下：矿石蓝图对照（完整可用的离线索引：37 种矿石 / 1717 项蓝图）

官方 SDK 5.0 遥测没有扫描目标、矿石成分、采矿打捞明细或扫描面板读数；
遥测只能提供 operator_mode。屏幕 OCR 只用于读取游戏扫描面板上这些遥测没有的读数。
本页不伪造实时扫描结果、按钮可用性或激活态。
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF, QSize, Signal, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFontMetricsF
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
                               QLineEdit, QComboBox, QTableWidget, QTableWidgetItem, QHeaderView,
                               QAbstractItemView, QSizePolicy, QDialog)

import theme as T
import i18n
from theme import (BG1, BG2, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED, CREAM, PURPLE, PINK,
                   GREEN, TEXT, MUTED, DIM, alpha, mix, font, draw_text, paint_card)
import log
import ore_blueprints
import localization
import core

ASSETS = Path(__file__).resolve().parent / "assets"

_RARITY_ZH = {"common": "常见", "uncommon": "少见", "rare": "稀有",
              "epic": "史诗", "legendary": "传奇"}
_CATEGORY_ZH = {
    "Armour": "护甲", "Personal weapon": "单兵武器", "Ship weapon": "舰船武器",
    "Cooler": "冷却器", "Power plant": "电源", "Radar": "雷达", "Shield": "护盾",
    "Quantum drive": "量子引擎", "Ammo": "弹药", "Attachment": "配件",
    "Mining laser": "采矿激光", "Tractor beam": "牵引光束", "Refuelling": "加油",
    "Salvage": "打捞", "Mission item": "任务物品", "Mining module": "采矿模块",
    "Utility": "通用设备", "Ore pod": "矿石舱",
}
_QUICK_ORES = ["Iron", "Laranite", "Titanium", "Copper"]
_PART_COLORS = [QColor("#E83828"), QColor("#F5EFE0"), CYAN_B, GOLD, PURPLE, GREEN, ORANGE]


def _base_ore_name(raw: str) -> str:
    return re.sub(r"\s*\((Ore|Raw|Pure)\)\s*$", "", raw or "", flags=re.I).strip()


class _ScanPanel(QWidget):
    """与原版一致的深色金标题卡片（只用于扫描页，不改其他页的 Panel 配色）。"""

    def __init__(self, title: str = "", right: str = "", parent=None, pad: int = 16,
                 title_h: int = 38, bg: QColor = BG1, radius: float = 14.0, spacing: int = 8):
        super().__init__(parent)
        self._title, self._right, self._right_color = title, right, MUTED
        self._pad, self._title_h = pad, title_h
        self._bg, self._radius = bg, radius
        top = (title_h + pad - 2) if title else pad
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(pad, top, pad, pad)
        self.body.setSpacing(spacing)
        T.register_repaint(self)

    def set_right(self, text: str, color: QColor | None = None):
        self._right = text
        if color is not None:
            self._right_color = color
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_card(p, QRectF(0.5, 0.5, self.width() - 1, self.height() - 1),
                   self._radius, self._bg)
        if self._title:
            draw_text(p, QRectF(self._pad, 12, self.width() - self._pad * 2 - 150, 22),
                      self._title, font(15.0, 700, spacing=0.8), GOLD)
        if self._right:
            draw_text(p, QRectF(self._pad, 13, self.width() - self._pad * 2, 20), self._right,
                      font(11.5, 500), self._right_color, Qt.AlignRight | Qt.AlignVCenter)
        p.end()


class _ModeButton(QPushButton):
    """官方动作按钮：点击由 ScanPage 发出 TriggerGameAction 请求。

    - 只有游戏 ListTriggerableActions 列出且已就座时才启用；
    - 只有遥测 operator_mode 明确报告为该模式时才高亮；
    - 未启用/未知模式用中性灰色，不再让“采矿模式”看起来像激活状态。
    """

    def __init__(self, label: str, action_name: str, mode_key: str | None = None, parent=None):
        super().__init__(label, parent)
        self._action_name = action_name
        self._mode_key = mode_key
        self._active = False
        self.setMinimumHeight(42)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setEnabled(False)
        self.setToolTip("")
        T.register_repaint(self)

    def action_name(self) -> str:
        return self._action_name

    def set_active(self, on: bool):
        on = bool(on)
        if on != self._active:
            self._active = on
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        if self._active:
            p.setPen(QPen(GOLD, 1.4))
            p.setBrush(alpha(GOLD, 32))
            col = GOLD
        elif not self.isEnabled():
            p.setPen(QPen(alpha(LINE_HI, 150), 1.0))
            p.setBrush(QColor("#09141D"))
            col = DIM
        else:
            p.setPen(QPen(alpha(CYAN_B, 120), 1.0))
            p.setBrush(alpha(CYAN_B, 18))
            col = TEXT
        p.drawRoundedRect(r, 6.0, 6.0)
        draw_text(p, QRectF(4, 0, self.width() - 8, self.height()), self.text(),
                  font(12.5, 600 if self._active else 500), col, Qt.AlignCenter, elide=True)
        p.end()


class _OreChip(QPushButton):
    """快捷矿石标签：选中金边；支持鼠标点击换矿石（完整可用的离线联动）。"""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(font(11.5, 600))
        self.setFixedHeight(30)
        T.register_repaint(self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        if self.isChecked():
            p.setPen(QPen(GOLD, 1.2))
            p.setBrush(alpha(GOLD, 24))
            col = GOLD
        else:
            p.setPen(QPen(alpha(LINE_HI, 120), 1.0))
            p.setBrush(alpha(CYAN, 10))
            col = MUTED
        p.drawRoundedRect(r, 6.0, 6.0)
        draw_text(p, QRectF(4, 0, self.width() - 8, self.height()), self.text(), self.font(),
                  col, Qt.AlignCenter, elide=False)
        p.end()


class ScanResultCard(QWidget):
    """原版「扫描结果」面板：金色标题、抗性 / 不稳定性、组成分段条与明细行。

    显示的是当前选中矿石的 SCMDB 离线理论档案（非实时扫描），底部遥测实况才随帧更新。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._info = {}
        self._scan = None
        self._live = {"mode": "—", "where": "—", "events": "暂无事件"}
        self.setMinimumHeight(420)
        T.register_repaint(self)

    def set_ore(self, info: dict):
        self._info = info or {}
        self.update()

    def set_live(self, mode: str, where: str, events: str):
        self._live = {"mode": mode or "—", "where": where or "—",
                      "events": events or i18n.pick("暂无事件", "No events yet")}
        self.update()

    def set_scan_reading(self, data):
        """屏幕 OCR 读取到的扫描结果（None 恢复 SCMDB 离线档案显示）。"""
        self._scan = data or None
        self.update()

    # 屏幕 OCR 结果分支：真实读到的质量/抗性/不稳定性/组成 + 底部遥测实况
    def _paint_ocr(self, p, x, ww, w, h):
        d = self._scan or {}
        def num(v, dec=0):
            try:
                return f"{float(v):.{dec}f}" if v is not None else "—"
            except (TypeError, ValueError):
                return "—"
        mass = num(d.get("mass"), 0)
        res = (num(d.get("resistance_pct"), 1) + "%") if d.get("resistance_pct") is not None else "—"
        inst = num(d.get("instability"), 2)
        scu = (num(d.get("composition_scu"), 2) + " SCU") if d.get("composition_scu") is not None else "—"
        y = 56.0
        cw = (ww - 14.0) / 2.0
        self._kv(p, x, y, cw, "质量", mass, TEXT)
        self._kv(p, x + cw + 14.0, y, cw, "抗性", res, GOLD)
        self._kv(p, x, y + 34.0, cw, "不稳定性", inst, GOLD)
        self._kv(p, x + cw + 14.0, y + 34.0, cw, "组成", scu, TEXT)
        ts = d.get("ts") or time.time()
        src = str(d.get("source") or "屏幕 OCR")
        draw_text(p, QRectF(x, y + 68.0, ww, 18.0),
                  f"来源：{src} · 读取 {time.strftime('%H:%M:%S', time.localtime(ts))} · 机器识别，需人工确认",
                  font(10.2, 500), DIM, elide=True)
        p.setPen(QPen(alpha(GOLD, 140), 1.0))
        p.drawLine(QPointF(x, y + 94.0), QPointF(w - x, y + 94.0))
        comp = d.get("composition") or []
        draw_text(p, QRectF(x, y + 102.0, ww * 0.6, 24.0), "组成", font(14.0, 700), GOLD)
        comp_sum = sum(max(0.0, float(c.get("pct") or 0)) for c in comp) if comp else 0.0
        right_txt = f"OCR 读取 · {len(comp)} 项" if comp else "OCR 未读到组成明细"
        draw_text(p, QRectF(x + ww * 0.35, y + 103.0, ww * 0.65, 22.0), right_txt,
                  font(11.0, 500), MUTED, Qt.AlignRight | Qt.AlignVCenter)
        by = y + 134.0
        bh = 23.0
        if comp:
            gap = 4.0
            avail = ww - gap * (len(comp) - 1)
            bx = x
            # 以识别到的百分比直接按 100% 宽度绘制；若总和 > 100 则按比例压缩
            scale = min(1.0, 100.0 / comp_sum) if comp_sum > 0 else 1.0
            for i, c in enumerate(comp):
                pct = max(0.0, float(c.get("pct") or 0)) * scale
                sw = max(6.0, avail * pct / 100.0) if pct > 0 else 2.0
                col = _PART_COLORS[i % len(_PART_COLORS)]
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(bx, by, sw, bh), 3.0, 3.0)
                bx += sw + gap
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(T.TRACK)
            p.drawRoundedRect(QRectF(x, by, ww, bh), 4.0, 4.0)
            draw_text(p, QRectF(x, by, ww, bh), "可在读取窗口手动补充组成", font(11), DIM,
                      Qt.AlignCenter, elide=False)
        ly = y + 170.0
        for i, c in enumerate(comp[:4]):
            col = _PART_COLORS[i % len(_PART_COLORS)]
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x + 2, ly + 9, 8, 8), 2, 2)
            nm = str(c.get("name") or "—")
            draw_text(p, QRectF(x + 18, ly, ww * 0.46, 26.0), nm, font(12.3, 500), TEXT, elide=True)
            pct = c.get("pct")
            draw_text(p, QRectF(x + ww * 0.46, ly, ww * 0.28, 26.0),
                      (f"{float(pct):.2f}%" if pct is not None else "—"),
                      font(12.3, 600, digit=True), GOLD, Qt.AlignRight | Qt.AlignVCenter)
            q = c.get("quality")
            draw_text(p, QRectF(x + ww * 0.76, ly, ww * 0.24, 26.0),
                      (f"品质 {int(q)}" if q is not None else "品质 —"),
                      font(11.0, 500, digit=True), MUTED, Qt.AlignRight | Qt.AlignVCenter)
            ly += 31.0
        if len(comp) > 4:
            draw_text(p, QRectF(x + 18, ly, ww - 18, 22.0), f"… 另有 {len(comp) - 4} 项",
                      font(11.0), DIM)
            ly += 24.0
        if comp:
            draw_text(p, QRectF(x, ly + 2, ww, 20.0),
                      "以上为屏幕 OCR 识别值（非遥测），矿物名/小数点可能误读，已可人工校正。",
                      font(10.3), DIM, elide=True)
            ly += 26.0

        # ---- 底部：唯一随遥测帧更新的真实字段 ----
        live_y = max(ly + 16.0, h - 132.0)
        if live_y + 118.0 > h:
            live_y = max(ly + 6.0, h - 112.0)
        p.setPen(QPen(alpha(LINE_HI, 180), 1.0))
        p.drawLine(QPointF(x, live_y), QPointF(w - x, live_y))
        draw_text(p, QRectF(x, live_y + 8, ww, 20),
                  "遥测实况 · 仅此区随帧更新", font(11.0, 600, spacing=0.5), MUTED)
        live = self._live
        mode = live.get("mode") or "—"
        mode_col = CYAN_B if mode in ("扫描", "采矿", "打捞", "量子导航", "加油",
                                      "Scan", "Mining", "Salvage", "Quantum Nav", "Refuel") else TEXT
        rows = (("操作模式", mode, mode_col), ("当前位置", live.get("where") or "—", TEXT),
                ("最近事件", live.get("events") or i18n.pick("暂无事件", "No events yet"), MUTED))
        ry = live_y + 32.0
        label_w = 108.0 if i18n.get_language() == "en" else 80.0
        for label, val, col in rows:
            draw_text(p, QRectF(x, ry, label_w, 22), label, font(11.0, 500), DIM)
            draw_text(p, QRectF(x + label_w - 2, ry, ww - label_w + 2, 22), val, font(12.3, 500), col,
                      Qt.AlignLeft | Qt.AlignVCenter)
            ry += 25.0
        p.end()

    @staticmethod
    def _kv(p: QPainter, x: float, y: float, w: float, label: str, value: str,
            value_color: QColor = GOLD):
        draw_text(p, QRectF(x, y, w * 0.45, 28), label, font(13.0, 500), MUTED)
        draw_text(p, QRectF(x + w * 0.36, y, w * 0.64, 28), value, font(13.0, 600),
                  value_color, Qt.AlignRight | Qt.AlignVCenter)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        paint_card(p, QRectF(0.5, 0.5, w - 1.0, h - 1.0), 14, BG1)
        x, ww = 20.0, w - 40.0
        # 标题 + 金线（原版第 04 屏）
        draw_text(p, QRectF(x, 12, 260, 26),
                  i18n.pick("扫描结果" if self._scan else "矿脉理论档案",
                            "Scan Result" if self._scan else "Ore Archive"),
                  font(16.0, 700, spacing=1.2), GOLD)
        draw_text(p, QRectF(w - 190, 14, 170, 24),
                  ("屏幕 OCR · 需人工确认" if self._scan else "SCMDB 离线档案 · 非实时"), font(10.8, 500),
                  DIM, Qt.AlignRight | Qt.AlignVCenter)
        p.setPen(QPen(alpha(GOLD, 170), 1.0))
        p.drawLine(QPointF(x, 47), QPointF(w - x, 47))
        if self._scan:
            self._paint_ocr(p, x, ww, w, h)
            return

        info = self._info
        if not info:
            draw_text(p, QRectF(x, 62, ww, 30), "未选择矿石", font(13.0), DIM)
        else:
            zh, en = info.get("zh") or "", info.get("en") or ""
            if i18n.get_language() == "en":
                name = en or zh or "—"
            else:
                name = f"{zh}  {en}".strip() if zh and zh != en else (en or zh or "—")
            y0 = 58.0
            self._kv(p, x, y0, ww, "已选矿石", name, TEXT)
            self._kv(p, x, y0 + 36, ww, "抗性", info.get("resistance_text") or "—", GOLD)
            self._kv(p, x, y0 + 72, ww, "不稳定性", info.get("instability_text") or "—", GOLD)
        p.setPen(QPen(alpha(GOLD, 140), 1.0))
        p.drawLine(QPointF(x, 191), QPointF(w - x, 191))

        # 组成分段条
        draw_text(p, QRectF(x, 200, ww * 0.6, 24), "组成", font(14.0, 700), GOLD)
        parts = info.get("parts") or []
        right_txt = f"理论区间 · {len(parts)} 段" if parts else "无组成数据"
        draw_text(p, QRectF(x + ww * 0.35, 201, ww * 0.65, 22), right_txt, font(11.0, 500),
                  MUTED, Qt.AlignRight | Qt.AlignVCenter)
        by = 231.0
        bh = 23.0
        if parts:
            mids = [max(0.01, (float(pt.get("lo") or 0) + float(pt.get("hi") or 0)) / 2.0)
                    for pt in parts]
            total = sum(mids) or 1.0
            gap = 4.0
            avail = ww - gap * (len(parts) - 1)
            bx = x
            for i, pt in enumerate(parts):
                sw = max(8.0, avail * mids[i] / total)
                col = _PART_COLORS[i % len(_PART_COLORS)]
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(bx, by, sw, bh), 3.0, 3.0)
                bx += sw + gap
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(T.TRACK)
            p.drawRoundedRect(QRectF(x, by, ww, bh), 4.0, 4.0)
            draw_text(p, QRectF(x, by, ww, bh), "该矿石暂无矿脉组成档案", font(11), DIM,
                      Qt.AlignCenter, elide=False)

        # 组成明细行（最多 4 行；保留 SCMDB 的 min–max 理论区间）
        ly = 270.0
        if parts:
            for i, pt in enumerate(parts[:4]):
                col = _PART_COLORS[i % len(_PART_COLORS)]
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRoundedRect(QRectF(x + 2, ly + 9, 8, 8), 2, 2)
                draw_text(p, QRectF(x + 18, ly, ww * 0.58, 26), pt.get("name") or "—",
                          font(12.5, 500), TEXT)
                rng = f"{float(pt.get('lo') or 0):.1f}% – {float(pt.get('hi') or 0):.1f}%"
                draw_text(p, QRectF(x + ww * 0.50, ly, ww * 0.50, 26), rng,
                          font(12.3, 600, digit=True), GOLD, Qt.AlignRight | Qt.AlignVCenter)
                ly += 31.0
            if len(parts) > 4:
                draw_text(p, QRectF(x + 18, ly, ww - 18, 22), f"… 另有 {len(parts) - 4} 段组成",
                          font(11), DIM)
                ly += 24.0
            draw_text(p, QRectF(x, ly + 2, ww, 20),
                      "以上为 SCMDB 理论区间，不是本帧扫描结果。", font(10.5), DIM)
            ly += 26.0
        else:
            ly += 32.0

        # ---- 底部：唯一随遥测帧更新的真实字段 ----
        live_y = max(ly + 16.0, h - 132.0)
        if live_y + 118.0 > h:
            live_y = max(ly + 6.0, h - 112.0)
        p.setPen(QPen(alpha(LINE_HI, 180), 1.0))
        p.drawLine(QPointF(x, live_y), QPointF(w - x, live_y))
        draw_text(p, QRectF(x, live_y + 8, ww, 20),
                  "遥测实况 · 仅此区随帧更新", font(11.0, 600, spacing=0.5), MUTED)
        live = self._live
        mode = live.get("mode") or "—"
        mode_col = CYAN_B if mode in ("扫描", "采矿", "打捞", "量子导航", "加油",
                                      "Scan", "Mining", "Salvage", "Quantum Nav", "Refuel") else TEXT
        rows = (("操作模式", mode, mode_col), ("当前位置", live.get("where") or "—", TEXT),
                ("最近事件", live.get("events") or i18n.pick("暂无事件", "No events yet"), MUTED))
        ry = live_y + 32.0
        label_w = 108.0 if i18n.get_language() == "en" else 80.0
        for label, val, col in rows:
            draw_text(p, QRectF(x, ry, label_w, 22), label, font(11.0, 500), DIM)
            draw_text(p, QRectF(x + label_w - 2, ry, ww - label_w + 2, 22), val, font(12.3, 500), col,
                      Qt.AlignLeft | Qt.AlignVCenter)
            ry += 25.0
        p.end()


class ScanPage(QWidget):
    """原版第 04 屏「作业扫描」：扫描结果 + 作业控制 + 矿石蓝图对照。"""

    action = Signal(str, int)   # 官方动作名、hold_ms（当前全部为单击 0）

    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = {}
        self._zh = {}
        self._elements = []
        self._compositions = []
        self._idx = None
        self._current_ore = None
        self._events_seen = []
        self._last_scan = None
        self._available_actions = set()
        self._actions_loaded = False
        self._actor = False
        self._in_seat = False
        self._result_seq = 0
        try:
            self._db = json.loads((ASSETS / "scmdb_mining.json").read_text(encoding="utf-8"))
            self._zh = (json.loads((ASSETS / "ore_names_zh.json").read_text(encoding="utf-8"))
                        .get("names") or {})
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("加载 SCMDB 矿脉档案失败: %s", ex)
        self._elements = self._db.get("elements") or []
        self._compositions = self._db.get("compositions") or []
        try:
            self._idx = ore_blueprints.OreBlueprintIndex(str(ASSETS / "ore_blueprints.json"))
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("加载矿石蓝图索引失败: %s", ex)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        banner = QLabel(
            "官方遥测（SDK 5.0）只上报 operator_mode，不提供扫描目标/矿石成分/扫描面板读数；"
            "扫描面板读数需点「读取扫描面板（OCR）」从屏幕或游戏截图读取（本机 OCR，需人工确认，可能误读）。"
            "下方作业按钮通过官方 ListTriggerableActions / TriggerGameAction 触发，"
            "需在游戏内开启 Game Telemetry Actions；游戏未提供的动作不会显示为可点击。"
            "未读取扫描面板时左栏为 SCMDB 离线理论档案，不是实时扫描结果。")
        banner.setFont(font(12.5, 600))
        banner.setWordWrap(True)
        banner.setStyleSheet(f"color:{GOLD.name()};background:{BG1.name()};"
                             f"border:1px solid {LINE.name()};border-radius:10px;padding:8px 12px;")
        root.addWidget(banner)
        arow = QHBoxLayout()
        arow.setSpacing(8)
        self.lb_ocr = QLabel("尚未读取扫描面板")
        self.lb_ocr.setFont(font(11.3, 500))
        self.lb_ocr.setStyleSheet(f"color:{MUTED.name()};")
        self.lb_ocr.setWordWrap(True)
        arow.addWidget(self.lb_ocr, 1)
        btn_ocr = QPushButton("读取扫描面板（OCR）")
        btn_ocr.setCursor(Qt.PointingHandCursor)
        btn_ocr.setFont(font(12.0, 600))
        btn_ocr.setStyleSheet(
            f"QPushButton{{background:{T.BG2.name()};border:1px solid {T.CYAN_B.name()};border-radius:8px;"
            f"color:{T.CYAN_B.name()};padding:6px 14px;}} QPushButton:hover{{background:{T.BG3.name()};}}")
        btn_ocr.clicked.connect(self._open_scan_reader)
        arow.addWidget(btn_ocr)
        btn_clear = QPushButton("清除读数")
        btn_clear.setCursor(Qt.PointingHandCursor)
        btn_clear.setFont(font(12.0, 500))
        btn_clear.setToolTip("清除屏幕 OCR 读数，左栏恢复显示 SCMDB 离线理论档案")
        btn_clear.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};border-radius:8px;"
            f"color:{T.MUTED.name()};padding:6px 10px;}} QPushButton:hover{{color:{T.TEXT.name()};}}")
        btn_clear.clicked.connect(self._clear_scan_reading)
        arow.addWidget(btn_clear)
        btn_mining = QPushButton("矿头与碎裂建议（手动输入扫描数据）")
        btn_mining.setCursor(Qt.PointingHandCursor)
        btn_mining.setFont(font(12.0, 600))
        btn_mining.setStyleSheet(
            f"QPushButton{{background:{T.BG2.name()};border:1px solid {T.GOLD.name()};border-radius:8px;"
            f"color:{T.GOLD.name()};padding:6px 14px;}} QPushButton:hover{{background:{T.BG3.name()};}}")
        btn_mining.clicked.connect(self._open_mining_assist)
        arow.addWidget(btn_mining)
        root.addLayout(arow)

        cols = QHBoxLayout()
        cols.setSpacing(12)
        self.result = ScanResultCard()
        cols.addWidget(self.result, 5)

        right = QVBoxLayout()
        right.setSpacing(12)
        self.work_panel = _ScanPanel("作业操作 · 官方遥测动作", "操作模式：—")
        self.lb_mode = QLabel("当前操作模式：—")
        self.lb_mode.setFont(font(17.0, 700))
        self.lb_mode.setStyleSheet(f"color:{MUTED.name()};")
        self.lb_mode.setWordWrap(True)
        self.work_panel.body.addWidget(self.lb_mode)
        self.lb_actions = QLabel("官方动作列表：等待游戏上报（需开启 Game Telemetry Actions）")
        self.lb_actions.setFont(font(10.8))
        self.lb_actions.setWordWrap(True)
        self.lb_actions.setStyleSheet(f"color:{DIM.name()};")
        self.work_panel.body.addWidget(self.lb_actions)
        grid_host = QWidget()
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self._mode_btns = {}
        self._action_btns = []
        # 全部是 5.0.0 实际 ListTriggerableActions 返回的官方动作名；不把没有官方动作的
        # “调节器 / 牵引光束开关”等原版按钮伪装成可点击按钮。
        rows = [
            [("飞行模式", "v_set_flight_mode", "飞行"),
             ("扫描模式", "v_set_scan_mode", "扫描"),
             ("触发扫描", "v_scanning_trigger_scan", None),
             ("采矿模式", "v_set_mining_mode", "采矿"),
             ("切换激光类型", "v_toggle_mining_laser_type", None)],
            [("打捞模式", "v_set_salvage_mode", "打捞"),
             ("扫描焦距 +", "v_inc_scan_focus_level", None),
             ("扫描焦距 -", "v_dec_scan_focus_level", None),
             ("牵引距离 +", "tractor_beam_vehicle_increase_distance", None),
             ("牵引距离 -", "tractor_beam_vehicle_decrease_distance", None)],
        ]
        for r, row in enumerate(rows):
            for c, (label, action_name, key) in enumerate(row):
                b = _ModeButton(label, action_name, key)
                b.clicked.connect(lambda _=False, n=action_name: self.action.emit(n, 0))
                grid.addWidget(b, r, c)
                grid.setColumnStretch(c, 1)
                if key:
                    self._mode_btns[key] = b
                self._action_btns.append(b)
        self.work_panel.body.addWidget(grid_host)
        note = QLabel("点击按钮会通过官方 TriggerGameAction 触发一次（等同按下对应的游戏操作）。"
                      "只有游戏列出、且当前已就座的飞船动作可点击；未就座或游戏拒绝时按钮置灰/显示回执。"
                      "遥测没有扫描目标、矿石成分或扫描焦距读数，这些只能由上方 OCR 读取并人工核对。")
        note.setFont(font(10.8))
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{DIM.name()};")
        self.work_panel.body.addWidget(note)
        self._refresh_action_states()
        right.addWidget(self.work_panel)

        source = ""
        if self._idx is not None:
            src = self._idx.source or ""
            if src.lower().startswith("scmdb live "):
                src = "SCMDB " + src[len("scmdb live "):]
            elif not src.upper().startswith("SCMDB"):
                src = "SCMDB " + src
            source = f"数据源：{src} · {self._idx.blueprint_count} 项蓝图"
        self.bp_panel = _ScanPanel("矿石蓝图对照 · 离线查询", source)
        self._build_blueprint_panel()
        right.addWidget(self.bp_panel, 1)
        cols.addLayout(right, 9)
        root.addLayout(cols, 1)

        first = "Iron" if self._idx is not None and self._idx.resolve("Iron") else None
        if first is None and self._idx is not None and self._idx.ores():
            first = self._idx.ores()[0]
        if first:
            self._select_ore(first)
        else:
            self.result.set_ore({})
        self.update_frame(None)

    def _open_mining_assist(self):
        try:
            from mining_assist import MiningAssistantDialog
            d = self._last_frame or {}
            ship = ((d.get("vehicle") or {}).get("class_name") or "")
            MiningAssistantDialog(self, ship, initial=self._last_scan).exec()
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("打开矿头助手失败: %s", ex)

    def _open_scan_reader(self):
        try:
            from scan_reader import ScanOcrDialog
            d = self._last_frame or {}
            ship = ((d.get("vehicle") or {}).get("class_name") or "")
            dlg = ScanOcrDialog(self, initial=self._last_scan, ship_class=ship)
            if dlg.exec() == QDialog.Accepted and dlg.result_data:
                self._last_scan = dlg.result_data
                self.result.set_scan_reading(self._last_scan)
                self._update_ocr_label()
                if dlg.open_assist:
                    self._open_mining_assist()
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("打开扫描 OCR 读取窗口失败: %s", ex)

    def _update_ocr_label(self):
        d = self._last_scan
        if not d:
            self.lb_ocr.setText("尚未读取扫描面板")
            self.lb_ocr.setStyleSheet(f"color:{MUTED.name()};")
            return
        def f(v, dec=0):
            return "—" if v is None else f"{float(v):.{dec}f}"
        txt = (f"最近 OCR：质量 {f(d.get('mass'))} · 抗性 {f(d.get('resistance_pct'),1)}% · "
               f"不稳定性 {f(d.get('instability'),2)} · 组成 {f(d.get('composition_scu'),2)} SCU"
               f"（{time.strftime('%H:%M:%S', time.localtime(d.get('ts') or time.time()))}，需人工确认）")
        self.lb_ocr.setText(txt)
        self.lb_ocr.setStyleSheet(f"color:{T.CYAN_B.name()};")

    def _clear_scan_reading(self):
        self._last_scan = None
        self.result.set_scan_reading(None)
        self._update_ocr_label()

    # ------------------------------------------------------------------
    def _build_blueprint_panel(self):
        body = self.bp_panel.body
        chips = QHBoxLayout()
        chips.setSpacing(6)
        self._chips = {}
        for ore in _QUICK_ORES:
            if self._idx is None or self._idx.resolve(ore) is None:
                continue
            b = _OreChip(self._ore_name(ore))
            b.clicked.connect(lambda checked=False, o=ore: self._select_ore(o))
            self._chips[ore] = b
            chips.addWidget(b)
        chips.addStretch(1)
        body.addLayout(chips)

        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel("全部矿石")
        lbl.setFont(font(11.0, 500))
        lbl.setStyleSheet(f"color:{MUTED.name()};")
        row.addWidget(lbl)
        self.cmb_ore = QComboBox()
        self.cmb_ore.setFont(font(12.0))
        self.cmb_ore.setMinimumWidth(190)
        self.cmb_ore.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.cmb_ore.setStyleSheet(
            f"QComboBox{{background:{T.BG2.name()};border:1px solid {LINE.name()};border-radius:7px;"
            f"color:{TEXT.name()};padding:5px 10px;}}"
            f"QComboBox QAbstractItemView{{background:{BG1.name()};color:{TEXT.name()};"
            f"border:1px solid {LINE.name()};selection-background-color:{CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        if self._idx is not None:
            ranked = sorted(self._idx.ores(), key=lambda o: (-len(self._idx.by_ore[o]), self._ore_name(o)))
            for o in ranked:
                self.cmb_ore.addItem(f"{self._ore_name(o)} · {len(self._idx.by_ore[o])} 项", o)
        self.cmb_ore.currentIndexChanged.connect(self._on_combo)
        row.addWidget(self.cmb_ore, 2)
        self.ed_search = QLineEdit()
        self.ed_search.setFont(font(12.0))
        self.ed_search.setPlaceholderText("搜索蓝图 / 类别 / 制造商…")
        self.ed_search.setClearButtonEnabled(True)
        self.ed_search.setStyleSheet(
            f"QLineEdit{{background:{T.BG2.name()};border:1px solid {LINE.name()};border-radius:7px;"
            f"color:{TEXT.name()};padding:6px 10px;}}"
            f"QLineEdit:focus{{border-color:{CYAN_B.name()};}}")
        self.ed_search.textChanged.connect(self._refresh_blueprints)
        row.addWidget(self.ed_search, 2)
        self.bp_summary = QLabel("")
        self.bp_summary.setFont(font(11.0, 500))
        self.bp_summary.setStyleSheet(f"color:{MUTED.name()};")
        self.bp_summary.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.bp_summary.setMinimumWidth(118)
        row.addWidget(self.bp_summary)
        body.addLayout(row)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["蓝图名称", "尺寸", "类别", "制造商", "需求量"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setWordWrap(False)
        self.table.setFont(font(12.3))
        hh = self.table.horizontalHeader()
        hh.setFont(font(11.3, 500))
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        hh.setFixedHeight(32)
        hh.setSectionResizeMode(QHeaderView.Fixed)
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for col, width in ((1, 56), (2, 108), (3, 170), (4, 92)):
            self.table.setColumnWidth(col, width)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setStyleSheet(
            f"QTableWidget{{background:transparent;border:none;color:{TEXT.name()};outline:0;}}"
            f"QTableWidget::item{{padding:0 8px;border:none;}}"
            f"QHeaderView::section{{background:rgba(20,50,69,140);color:{MUTED.name()};border:none;"
            f"padding:7px 8px;}}"
            f"QScrollBar:vertical{{background:transparent;width:8px;margin:2px 0;}}"
            f"QScrollBar::handle:vertical{{background:{LINE_HI.name()};border-radius:4px;min-height:24px;}}"
            f"QScrollBar::add-line,QScrollBar::sub-line{{height:0;}}"
            f"QScrollBar::add-page,QScrollBar::sub-page{{background:transparent;}}")
        body.addWidget(self.table, 1)

        foot = QLabel("SCMDB 离线蓝图 · 按原始顺序列示，可搜索筛选 · 1 SCU = 100 CSCU"
                      "（不足 1 SCU 显示 CSCU）· 只读参考，不注入游戏。")
        foot.setFont(font(10.5))
        foot.setWordWrap(True)
        foot.setStyleSheet(f"color:{DIM.name()};")
        body.addWidget(foot)

    # ------------------------------------------------------------------
    def _ore_zh(self, ore: str) -> str:
        return (self._zh.get((ore or "").lower())
                or (self._idx.ore_zh(ore) if self._idx is not None else None) or ore)

    def _ore_name(self, ore: str) -> str:
        """界面显示用矿石名：英文界面直接用档案里的英文名（无则回落中文名）。"""
        if i18n.get_language() == "en":
            return (ore or "").strip() or self._ore_zh(ore)
        return self._ore_zh(ore)

    def _element_for(self, ore: str):
        low = (ore or "").strip().lower()
        for el in self._elements:
            mat = (el.get("materialName") or "").strip().lower()
            full = (el.get("name") or "").strip().lower()
            if low == mat or low == full or low == _base_ore_name(el.get("name") or "").lower():
                return el
        return None

    def _build_ore_info(self, ore: str) -> dict:
        el = self._element_for(ore)
        info = {"zh": self._ore_zh(ore), "en": ore, "resistance_text": "—",
                "instability_text": "—", "parts": []}
        if not el:
            return info
        res, inst = el.get("resistance"), el.get("instability")
        info["resistance_text"] = f"{float(res):.2f}" if res is not None else "—"
        info["instability_text"] = f"{float(inst):.1f}" if inst is not None else "—"
        if i18n.get_language() == "en":
            info["rarity"] = el.get("rarity") or "—"
        else:
            info["rarity"] = _RARITY_ZH.get(el.get("rarity"), el.get("rarity") or "—")
        info["density"] = el.get("density")
        info["scan_signature"] = el.get("scanSignature")
        # 选「目标矿石最大占比最高」的矿脉组成，优先目标作为主矿的矿脉。
        best, best_key = None, None
        target_id = el.get("id")
        target_base = _base_ore_name(el.get("name") or "").lower()
        for comp in self._compositions:
            hit = []
            for pt in comp.get("parts") or []:
                pb = _base_ore_name(pt.get("elementName") or "").lower()
                if pt.get("elementGuid") == target_id or (pb and pb == target_base):
                    hit.append(float(pt.get("maxPercent") or 0))
            if hit:
                key = (max(hit), len(comp.get("parts") or []))
                if best_key is None or key > best_key:
                    best, best_key = comp, key
        parts = []
        for pt in (best or {}).get("parts") or []:
            raw = pt.get("elementName") or ""
            base = _base_ore_name(raw)
            parts.append({"name": self._ore_name(base) or "—",
                          "lo": pt.get("minPercent"), "hi": pt.get("maxPercent"),
                          "probability": pt.get("probability")})
        info["parts"] = parts
        info["composition_name"] = (best or {}).get("name") or ""
        return info

    def _select_ore(self, ore: str):
        if self._idx is None:
            return
        key = self._idx.resolve(ore)
        if key is None:
            return
        self._current_ore = key
        # 快捷标签状态
        for o, b in self._chips.items():
            checked = (o == key)
            txt = f"{self._ore_name(o)} · {len(self._idx.by_ore[o])} 项蓝图" if checked else self._ore_name(o)
            b.setText(txt)
            b.setChecked(checked)
            # 宽度用实际显示的（可能已翻译的）文本测量，避免英文按钮被截断。
            b.setFixedWidth(int(QFontMetricsF(b.font()).horizontalAdvance(i18n.tr(txt))) + 30)
        # 全部矿石下拉
        idx = self.cmb_ore.findData(key)
        if idx >= 0 and idx != self.cmb_ore.currentIndex():
            self.cmb_ore.blockSignals(True)
            self.cmb_ore.setCurrentIndex(idx)
            self.cmb_ore.blockSignals(False)
        # 换矿石清空搜索
        if self.ed_search.text():
            self.ed_search.blockSignals(True)
            self.ed_search.clear()
            self.ed_search.blockSignals(False)
        self.result.set_ore(self._build_ore_info(key))
        self._refresh_blueprints()

    def _on_combo(self, idx: int):
        if idx >= 0:
            ore = self.cmb_ore.itemData(idx)
            if ore:
                self._select_ore(ore)

    def _refresh_blueprints(self, *_):
        if not hasattr(self, "table"):
            return
        rows = []
        if self._idx is not None and self._current_ore:
            rows = self._idx.blueprints_for_ore(self._current_ore)
        total = len(rows)
        q = self.ed_search.text().strip().lower()
        if q:
            filtered = []
            for r in rows:
                cat = localization.LOC.category(r.get("category") or "")
                maker = localization.manufacturer(r.get("manufacturer") or "")
                hay = " ".join(str(x or "") for x in (
                    r.get("display_name"), r.get("name"), r.get("category"), cat,
                    r.get("manufacturer"), maker, r.get("display_size"), r.get("display_amount"))).lower()
                if q in hay:
                    filtered.append(r)
            rows = filtered
        self.bp_summary.setText(f"显示 {len(rows)} / {total} 项" if q else f"共 {total} 项蓝图")
        self.table.setUpdatesEnabled(False)
        self.table.clearContents()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            if i18n.get_language() == "en":
                name = r.get("name") or r.get("display_name") or "—"
            else:
                name = r.get("display_name") or r.get("name") or "—"
            size = r.get("display_size") or "—"
            cat = localization.LOC.category(r.get("category") or "—")
            mfr = localization.manufacturer(r.get("manufacturer") or "—")
            amount = r.get("display_amount") or "—"
            if i18n.get_language() == "en" and str(amount).endswith(" 件"):
                amount = str(amount)[:-2] + " pcs"
            vals = [(name, TEXT, font(12.3, 500), Qt.AlignLeft | Qt.AlignVCenter),
                    (size, GOLD, font(12.0, 600), Qt.AlignCenter),
                    (cat, MUTED, font(12.0), Qt.AlignLeft | Qt.AlignVCenter),
                    (mfr, MUTED, font(12.0), Qt.AlignLeft | Qt.AlignVCenter),
                    (amount, TEXT, font(12.2, 500, digit=True), Qt.AlignRight | Qt.AlignVCenter)]
            for c, (txt, col, f, align) in enumerate(vals):
                it = QTableWidgetItem(str(txt))
                it.setFont(f)
                it.setForeground(QColor(col))
                it.setTextAlignment(int(align))
                if i % 2 == 1:
                    it.setBackground(QBrush(alpha(CYAN, 14)))
                self.table.setItem(i, c, it)
        self.table.setUpdatesEnabled(True)
        if self.table.rowCount():
            self.table.scrollToTop()

    # ------------------------------------------------------------------
    def set_actions(self, actions: list):
        """官方 ListTriggerableActions 的结果；只启用游戏实际提供的动作。"""
        if actions is None:
            self._available_actions = set()
            self._actions_loaded = False
            self._refresh_action_states()
            return
        self._available_actions = {
            str(a.get("name")) for a in (actions or [])
            if isinstance(a, dict) and a.get("name")
        }
        self._actions_loaded = True
        self._refresh_action_states()

    def _refresh_action_states(self):
        if not hasattr(self, "lb_actions"):
            return
        usable = self._actor and self._in_seat
        usable_count = 0
        for b in self._action_btns:
            name = b.action_name()
            avail = name in self._available_actions
            ok = bool(usable and avail)
            b.setEnabled(ok)
            if ok:
                usable_count += 1
            if not self._actions_loaded:
                tip = i18n.pick(
                    "官方动作列表尚未上报：请在游戏内开启 Game Telemetry Actions 并等待连接。",
                    "The official action list has not been reported yet. Enable Game Telemetry Actions in the game and wait for the connection.")
            elif not avail:
                tip = i18n.pick(
                    f"游戏当前未提供此动作（{name}）。请确认 Game Telemetry Actions 已开启，或该动作在当前版本不可用。",
                    f"The game is not providing this action ({name}). Check Game Telemetry Actions or the current game version.")
            elif not self._actor:
                tip = i18n.pick("等待玩家遥测；收到实时遥测后才能触发。",
                                "Waiting for player telemetry; actions require live telemetry.")
            elif not self._in_seat:
                tip = i18n.pick("当前未就座，飞船动作不可用；上船就座后可用。",
                                "Not seated. Ship actions become available when seated.")
            else:
                tip = i18n.pick(f"官方动作：{name}。单击通过 TriggerGameAction 触发一次。",
                                f"Official action: {name}. Click to trigger it once with TriggerGameAction.")
            b.setToolTip(tip)
        n = len(self._action_btns)
        n_all = len(self._available_actions)
        if not self._actions_loaded:
            msg = i18n.pick("官方动作列表：等待游戏上报（需开启 Game Telemetry Actions）",
                            "Official actions: waiting for the game (enable Game Telemetry Actions)")
            col = DIM
        elif not self._actor:
            msg = i18n.pick(f"官方动作列表：已加载 {n_all} 项；等待玩家遥测",
                            f"Official action list: {n_all} actions loaded; waiting for player telemetry")
            col = MUTED
        elif not self._in_seat:
            msg = i18n.pick(f"官方动作列表：已加载 {n_all} 项；当前未就座，飞船动作已禁用",
                            f"Official action list: {n_all} actions loaded; not seated, ship actions disabled")
            col = MUTED
        else:
            msg = i18n.pick(f"官方动作列表：已加载 {n_all} 项；本页可用 {usable_count}/{n} 项",
                            f"Official action list: {n_all} actions loaded; {usable_count}/{n} usable on this page")
            col = CYAN_B if usable_count else MUTED
        self.lb_actions.setText(msg)
        self.lb_actions.setStyleSheet(f"color:{col.name()};")

    def show_action_result(self, action_name: str, text: str, ok: bool):
        if not hasattr(self, "lb_actions"):
            return
        self._result_seq += 1
        seq = self._result_seq
        label = i18n.tr(core.ACTION_ZH.get(action_name, action_name))
        self.lb_actions.setText(i18n.pick(f"{label}：{text}", f"{label}: {text}"))
        self.lb_actions.setStyleSheet(f"color:{'#33D69F' if ok else '#F39800'};")
        QTimer.singleShot(3200, lambda: self._clear_result(seq))

    def _clear_result(self, seq: int):
        if seq == self._result_seq:
            self._refresh_action_states()

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        self._last_frame = d
        a = d.get("actor") or {}
        st = a.get("state") or {}
        mode = st.get("operator_mode") or "—"
        present = st.get("operator_mode_present")
        if present is None:
            # 兼容较早保存的帧：没有 present 字段时按显示值判断。
            present = bool(mode and mode not in ("—", "未知"))
        else:
            present = bool(present)
        self._actor = bool(a)
        self._in_seat = bool(d.get("vehicle"))
        if present and mode != "—":
            mode_zh, mode_en = mode, i18n.tr(mode)
        elif a:
            mode_zh, mode_en = "未上报（仅就座时）", "Not reported (seated only)"
        else:
            mode_zh = mode_en = "—"
        for key, btn in self._mode_btns.items():
            btn.set_active(bool(a) and present and mode == key)
        mode_txt = i18n.pick(mode_zh, mode_en)
        active = bool(a) and present and mode in self._mode_btns
        col = GOLD if active else (CYAN_B if (a and present) else MUTED)
        self.work_panel.set_right(i18n.pick(f"操作模式：{mode_txt}", f"Operator mode: {mode_txt}"), col)
        self.lb_mode.setText(i18n.pick(f"当前操作模式：{mode_txt}", f"Current operator mode: {mode_txt}"))
        self.lb_mode.setStyleSheet(f"color:{col.name()};")
        key = (self._actor, self._in_seat, self._actions_loaded, len(self._available_actions),
               i18n.get_language())
        if key != getattr(self, "_refresh_key", None):
            self._refresh_key = key
            self._refresh_action_states()
        loc = st.get("location") or {}
        path = loc.get("path") or []
        where = " / ".join(path) if path else "—"
        evs = d.get("events") or []
        if evs and evs != self._events_seen:
            self._events_seen = list(evs)
        ev_txt = ("、".join(self._events_seen[-3:]) if self._events_seen
                  else i18n.pick("暂无事件", "No events yet"))
        self.result.set_live(mode_txt if a else "—", where, ev_txt)
