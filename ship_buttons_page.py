# -*- coding: utf-8 -*-
"""Dedicated sidebar page for choosing the Ship Controls buttons.

Each candidate is a checkable light-button.  Selected buttons appear in the
Ship page's "Ship Controls" card; the card itself gets its lamp state from live
telemetry, not from this page.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QPainter, QPen, QColor, QFontMetricsF
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                               QPushButton, QScrollArea, QFrame, QLineEdit, QSizePolicy)

import i18n
import ship_actions
import theme as T
from pages import Panel
from theme import font, paint_led, alpha


class ShipButtonChoice(QPushButton):
    """Checkable light-button used on the configuration page."""

    def __init__(self, label: str, parent=None):
        super().__init__(label, parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFont(font(12.0, 600))
        T.register_repaint(self)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        checked = self.isChecked()
        hover = self.underMouse()
        if checked:
            bg, border, fg = alpha(T.CYAN, 44), T.CYAN_B, T.TEXT
        elif hover:
            bg, border, fg = alpha(T.CYAN, 18), T.CYAN_B, T.TEXT
        else:
            bg, border, fg = T.BG1, T.LINE, T.MUTED
        p.setPen(QPen(border, 1.2 if checked else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 7.0, 7.0)
        paint_led(p, 15.0, h / 2.0, 3.8, T.CYAN_B if checked else T.DIM, on=checked)
        fm = QFontMetricsF(self.font())
        avail = max(8.0, w - 31.0)
        shown = fm.elidedText(i18n.tr(self.text()), Qt.ElideRight, avail)
        p.setFont(self.font())
        p.setPen(fg)
        p.drawText(QRectF(27.0, 0.0, avail, float(h)),
                   int(Qt.AlignLeft | Qt.AlignVCenter), shown)
        p.end()


class ShipButtonsPage(QWidget):
    changed = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._loading = True
        self.choices: dict[str, ShipButtonChoice] = {}
        self._groups: list[tuple[QWidget, str, list[tuple[str, ShipButtonChoice]]]] = []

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

        self.panel = Panel("飞船控制按钮", "")
        hint = QLabel(
            "选择哪些飞船按钮显示在飞船页的「飞船控制」栏。按钮亮起表示官方遥测当前为该状态"
            "（例如舱门已开、灯已开、起落架已展开）；你在游戏里手动开关，按钮也会跟着亮灭。"
            "呼叫空管、扫描脉冲等没有持续状态的动作为瞬时按钮，点击后短暂亮起。"
            "按钮仍受官方动作白名单与就座状态约束。")
        hint.setFont(font(11.5))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{T.DIM.name()}; line-height:145%;")
        self.panel.body.addWidget(hint)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索飞船按钮（例如：起落架、护盾、扫描）")
        self.ed_search.setStyleSheet(
            f"QLineEdit{{background:{T.BG0.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:8px;color:{T.TEXT.name()};padding:6px 10px;font-size:13px;}}"
            f"QLineEdit:focus{{border-color:{T.CYAN_B.name()};}}")
        self.ed_search.textChanged.connect(self._apply_filter)
        toolbar.addWidget(self.ed_search, 1)
        self.btn_select_all = QPushButton("全选当前")
        self.btn_clear_all = QPushButton("清空当前")
        for b in (self.btn_select_all, self.btn_clear_all):
            b.setCursor(Qt.PointingHandCursor)
            b.setFont(font(12.0, 500))
            b.setStyleSheet(
                f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
                f"border-radius:8px;color:{T.MUTED.name()};padding:0 14px;height:30px;}}"
                f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_select_all.clicked.connect(lambda: self._toggle_visible(True))
        self.btn_clear_all.clicked.connect(lambda: self._toggle_visible(False))
        toolbar.addWidget(self.btn_select_all)
        toolbar.addWidget(self.btn_clear_all)
        self.panel.body.addLayout(toolbar)

        groups_host = QWidget()
        groups_host.setStyleSheet("background:transparent;")
        groups_layout = QVBoxLayout(groups_host)
        groups_layout.setContentsMargins(0, 0, 0, 0)
        groups_layout.setSpacing(10)
        for group_title, ops in ship_actions.button_groups():
            if not ops:
                continue
            box = QWidget()
            box.setStyleSheet("background:transparent;")
            gl = QVBoxLayout(box)
            gl.setContentsMargins(0, 0, 0, 0)
            gl.setSpacing(5)
            hdr = QLabel(group_title)
            hdr.setFont(font(12.5, 600))
            hdr.setStyleSheet(f"color:{T.CYAN_B.name()}; padding-bottom:1px;")
            gl.addWidget(hdr)
            grid = QGridLayout()
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(6)
            group_checks = []
            for i, op in enumerate(ops):
                b = ShipButtonChoice(ship_actions.op_label(op))
                candidates = tuple(dict.fromkeys(
                    action for actions in ship_actions.OPS[op]["actions"].values()
                    for action in actions))
                b.setToolTip(i18n.pick(
                    f"官方动作：{' / '.join(candidates)}。"
                    "勾选后显示在飞船页。",
                    "Official action candidate; tick to show it on the Ship page."))
                b.toggled.connect(self._on_toggled)
                grid.addWidget(b, i // 3, i % 3)
                self.choices[op] = b
                group_checks.append((op, b))
            for c in range(3):
                grid.setColumnStretch(c, 1)
            gl.addLayout(grid)
            groups_layout.addWidget(box)
            self._groups.append((box, group_title, group_checks))
        groups_layout.addStretch(1)
        self.panel.body.addWidget(groups_host)
        root.addWidget(self.panel, 1)
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)

        action_bar = QWidget()
        action_bar.setStyleSheet(
            f"#shipButtonsActionBar{{background:{T.BG0.name()};"
            f"border-top:1px solid {T.LINE.name()};}}")
        action_bar.setObjectName("shipButtonsActionBar")
        actions = QHBoxLayout(action_bar)
        actions.setContentsMargins(16, 8, 16, 10)
        actions.setSpacing(10)
        self.btn_save = QPushButton("保存并应用飞船按钮")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setFont(font(13, 600))
        self.btn_save.setStyleSheet(
            "QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;"
            "padding:0 22px;height:36px;} QPushButton:hover{background:#59DFFF;}")
        self.btn_save.clicked.connect(self._save)
        actions.addWidget(self.btn_save)
        self.btn_defaults = QPushButton("恢复默认")
        self.btn_defaults.setCursor(Qt.PointingHandCursor)
        self.btn_defaults.setFont(font(12.5, 500))
        self.btn_defaults.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
            f"border-radius:8px;color:{T.MUTED.name()};padding:0 16px;height:34px;}}"
            f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_defaults.clicked.connect(self._reset)
        actions.addWidget(self.btn_defaults)
        actions.addStretch(1)
        self.msg = QLabel("")
        self.msg.setFont(font(12.0))
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        actions.addWidget(self.msg)
        outer.addWidget(action_bar)

        self.load({})
        self._loading = False

    def load(self, cfg: dict | None):
        cfg = cfg or {}
        raw = cfg.get("ship_buttons", None) if "ship_buttons" in cfg else None
        selected = set(ship_actions.sanitize_button_list(raw))
        self._loading = True
        for op, b in self.choices.items():
            b.setChecked(op in selected)
        self._loading = False
        self._update_count()
        self.msg.setText("")

    def _collect(self) -> list[str]:
        return [op for op in ship_actions.BUTTON_ORDER
                if op in self.choices and self.choices[op].isChecked()]

    def _update_count(self):
        total = len(self.choices)
        chosen = len(self._collect())
        self.panel.set_right(i18n.pick(f"已选 {chosen} / {total}", f"{chosen} of {total} selected"))

    def _on_toggled(self, _checked=False):
        if self._loading:
            return
        self._update_count()

    def _apply_filter(self, text: str):
        query = (text or "").strip().lower()
        for box, title, items in self._groups:
            any_visible = False
            for op, b in items:
                label = i18n.tr(ship_actions.op_label(op)).lower()
                group = i18n.tr(title).lower()
                hit = (not query) or query in label or query in group or query in op.lower()
                b.setVisible(hit)
                any_visible = any_visible or hit
            box.setVisible(any_visible)

    def _toggle_visible(self, checked: bool):
        for _box, _title, items in self._groups:
            for _op, b in items:
                if not b.isHidden():
                    b.setChecked(bool(checked))
        self._update_count()

    def refresh_language(self):
        self._update_count()

    def _save(self):
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("已保存并应用")
        self.changed.emit({"ship_buttons": self._collect()})

    def _reset(self):
        self.load({})
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("已恢复默认并应用")
        self.changed.emit({"ship_buttons": list(ship_actions.DEFAULT_BUTTONS)})
