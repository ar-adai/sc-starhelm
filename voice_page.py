# -*- coding: utf-8 -*-
"""语音提示设置页：独立于外观/连接设置；可选系统发音人、语速、音量或自定义本地语音模型。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
                               QLineEdit, QComboBox, QSpinBox, QCheckBox, QScrollArea, QFrame)

import theme as T
from theme import font
import voice
import alert_engine
import i18n
from pages import Panel

# 每条告警试听时使用的示例变量（真实播报时由 AlertEngine 填实测值）
_SAMPLE = {
    "face": "前", "face_pct": "70", "shield_pct": "70", "destination": "弧光星",
    "distance": "12.3 公里", "eta": "8.0 秒", "pct": "18", "health": "25",
}
_SAMPLE_EN = {
    "face": "front", "face_pct": "70", "shield_pct": "70", "destination": "ArcCorp",
    "distance": "12.3 km", "eta": "8.0 s", "pct": "18", "health": "25",
}


class VoicePage(QWidget):
    changed = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._shown_defaults = {}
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

        lab = "color:#9FBBC9; font-size:13px;"
        edit_css = ("QLineEdit{background:#0B1E2B;border:1px solid #1C3A4A;border-radius:8px;color:#DCEBF2;"
                    "padding:6px 10px;font-size:13px;} QLineEdit:focus{border-color:#59DFFF;}")
        combo_css = (
            f"QComboBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};border-radius:8px;"
            f"color:{T.TEXT.name()};padding:5px 10px;font-size:13px;}}"
            f"QComboBox:focus{{border-color:{T.CYAN_B.name()};}}"
            f"QComboBox QAbstractItemView{{background:{T.BG1.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE.name()};selection-background-color:{T.CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        spin_css = ("QSpinBox{background:#0B1E2B;border:1px solid #1C3A4A;border-radius:8px;color:#DCEBF2;"
                    "padding:5px 8px;font-size:13px;min-width:80px;}")
        btn_css = (
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
            f"border-radius:8px;color:{T.MUTED.name()};padding:0 14px;height:30px;}}"
            f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        primary_css = (
            "QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;padding:0 22px;height:36px;}"
            "QPushButton:hover{background:#59DFFF;}")

        # ---- 总开关 / 试听 ----
        card = Panel("语音提示", "")
        row = QHBoxLayout()
        row.setSpacing(12)
        self.chk_on = QCheckBox("启用语音提示（按下方告警规则实时播报）")
        self.chk_on.setFont(font(13.5, 500))
        self.chk_on.setStyleSheet(f"color:{T.TEXT.name()};")
        row.addWidget(self.chk_on)
        row.addStretch(1)
        self.btn_test = QPushButton("试听当前音色")
        self.btn_test.setCursor(Qt.PointingHandCursor)
        self.btn_test.setFont(font(12.5, 500))
        self.btn_test.setStyleSheet(btn_css)
        self.btn_test.clicked.connect(lambda: self.test_text(None))
        row.addWidget(self.btn_test)
        card.body.addLayout(row)
        tip = QLabel("只在真实遥测事件发生时播报：护盾必须受击掉盾才提示，玩家自己关盾或进入量子导致护盾关闭不会误报。")
        tip.setFont(font(11.5))
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{T.DIM.name()};")
        card.body.addWidget(tip)
        root.addWidget(card)

        # ---- 发声引擎 ----
        card2 = Panel("发声引擎", "")
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(10)

        def add_row(r, label, widget, col=1, span=1):
            lb = QLabel(label)
            lb.setStyleSheet(lab)
            g.addWidget(lb, r, col - 1, Qt.AlignRight | Qt.AlignVCenter) if col == 1 else None
            g.addWidget(widget, r, col, 1, span)

        engine_row = QHBoxLayout()
        engine_row.setSpacing(10)
        self.cmb_backend = QComboBox()
        self.cmb_backend.addItem("Windows 系统语音（SAPI）", "sapi")
        self.cmb_backend.addItem("自定义本地语音模型 / TTS 命令", "command")
        self.cmb_backend.setStyleSheet(combo_css)
        self.cmb_backend.setMinimumWidth(300)
        self.cmb_backend.currentIndexChanged.connect(self._sync_backend)
        engine_row.addWidget(QLabel("语音后端"))
        engine_row.addWidget(self.cmb_backend)
        engine_row.addStretch(1)
        g.addLayout(engine_row, 0, 0, 1, 4)

        self.lb_voice = QLabel("系统发音人")
        self.lb_voice.setStyleSheet(lab)
        g.addWidget(self.lb_voice, 1, 0, Qt.AlignRight | Qt.AlignVCenter)
        self.cmb_voice = QComboBox()
        self.cmb_voice.setStyleSheet(combo_css)
        self.cmb_voice.setMinimumWidth(300)
        g.addWidget(self.cmb_voice, 1, 1)
        self.btn_reload_voice = QPushButton("刷新发音人")
        self.btn_reload_voice.setCursor(Qt.PointingHandCursor)
        self.btn_reload_voice.setFont(font(12.5, 500))
        self.btn_reload_voice.setStyleSheet(btn_css)
        self.btn_reload_voice.clicked.connect(self._reload_voices)
        g.addWidget(self.btn_reload_voice, 1, 2)
        g.setColumnStretch(3, 1)
        self._fill_voices()

        self.lb_rate = QLabel("语速")
        self.lb_rate.setStyleSheet(lab)
        g.addWidget(self.lb_rate, 2, 0, Qt.AlignRight | Qt.AlignVCenter)
        rate_row = QHBoxLayout()
        rate_row.setSpacing(8)
        self.spn_rate = QSpinBox()
        self.spn_rate.setRange(-10, 10)
        self.spn_rate.setValue(1)
        self.spn_rate.setStyleSheet(spin_css)
        rate_row.addWidget(self.spn_rate)
        self.lb_volume = QLabel("音量")
        self.lb_volume.setStyleSheet(lab)
        rate_row.addSpacing(12)
        rate_row.addWidget(self.lb_volume)
        self.spn_volume = QSpinBox()
        self.spn_volume.setRange(0, 100)
        self.spn_volume.setValue(100)
        self.spn_volume.setSuffix(" %")
        self.spn_volume.setStyleSheet(spin_css)
        rate_row.addWidget(self.spn_volume)
        rate_row.addStretch(1)
        g.addLayout(rate_row, 2, 1, 1, 3)

        self.lb_cmd = QLabel("自定义命令模板")
        self.lb_cmd.setStyleSheet(lab)
        g.addWidget(self.lb_cmd, 3, 0, Qt.AlignRight | Qt.AlignVCenter)
        self.ed_cmd = QLineEdit()
        self.ed_cmd.setStyleSheet(edit_css)
        self.ed_cmd.setPlaceholderText(
            '例：python D:\\my_tts.py --text "{text}" --out "{out}"（不含 {out} 则命令需自行发声）')
        g.addWidget(self.ed_cmd, 3, 1, 1, 3)
        self.lb_cmd_hint = QLabel(
            "占位符：{text} 必填（播报文字）；{out} 可选（程序给出临时 wav 路径，命令写出后由程序播放）；"
            "还可用 {voice} / {rate}。模型与命令都在本机运行，程序不会上传文本。")
        self.lb_cmd_hint.setFont(font(11.0))
        self.lb_cmd_hint.setWordWrap(True)
        self.lb_cmd_hint.setStyleSheet(f"color:{T.DIM.name()};")
        g.addWidget(self.lb_cmd_hint, 4, 1, 1, 3)
        card2.body.addLayout(g)
        root.addWidget(card2)

        # ---- 文字自定义 ----
        card3 = Panel("提示文字自定义", "选中后可逐条试听")
        head = QHBoxLayout()
        h1 = QLabel("告警事件")
        h1.setFont(font(11.5, 600))
        h1.setStyleSheet(f"color:{T.MUTED.name()};")
        h2 = QLabel("播报文字（花括号内为实时遥测值，可自行改写；保留占位符才会念出数值）")
        h2.setFont(font(11.5, 600))
        h2.setStyleSheet(f"color:{T.MUTED.name()};")
        head.addWidget(h1)
        head.addSpacing(140)
        head.addWidget(h2, 1)
        card3.body.addLayout(head)
        self.ed_texts = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        for i, (key, label, hint) in enumerate(alert_engine.EVENTS):
            lb = QLabel(label)
            lb.setFont(font(12.5, 500))
            lb.setStyleSheet(f"color:{T.TEXT.name()};")
            lb.setToolTip(hint)
            default_text = i18n.tr(alert_engine.DEFAULT_TEXTS[key])
            ed = QLineEdit(default_text)
            ed.setFont(font(12.5))
            ed.setStyleSheet(edit_css)
            ed.setToolTip(hint)
            btn = QPushButton("试听")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFont(font(11.5, 500))
            btn.setStyleSheet(btn_css)
            btn.setFixedWidth(56)
            btn.clicked.connect(lambda _=False, k=key: self.test_text(k))
            grid.addWidget(lb, i, 0)
            grid.addWidget(ed, i, 1)
            grid.addWidget(btn, i, 2)
            self.ed_texts[key] = ed
            self._shown_defaults[key] = default_text
        grid.setColumnStretch(1, 1)
        card3.body.addLayout(grid)
        brow = QHBoxLayout()
        self.btn_save = QPushButton("保存并应用语音设置")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setFont(font(13, 600))
        self.btn_save.setStyleSheet(primary_css)
        self.btn_save.clicked.connect(self._save)
        brow.addWidget(self.btn_save)
        self.btn_defaults = QPushButton("恢复默认文字")
        self.btn_defaults.setCursor(Qt.PointingHandCursor)
        self.btn_defaults.setFont(font(12.5, 500))
        self.btn_defaults.setStyleSheet(btn_css)
        self.btn_defaults.clicked.connect(self._reset_texts)
        brow.addWidget(self.btn_defaults)
        brow.addStretch(1)
        self.msg = QLabel("")
        self.msg.setFont(font(12.0))
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        brow.addWidget(self.msg)
        card3.body.addLayout(brow)
        root.addWidget(card3)
        root.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        self._sync_backend()

    # ------------------------------------------------------------------
    def _fill_voices(self):
        cur = self.cmb_voice.currentData() if self.cmb_voice.count() else ""
        self.cmb_voice.blockSignals(True)
        self.cmb_voice.clear()
        self.cmb_voice.addItem("自动（优先当前界面语言的发音人）", "")
        for n in voice.installed_voices():
            self.cmb_voice.addItem(n, n)
        idx = self.cmb_voice.findData(cur or "")
        self.cmb_voice.setCurrentIndex(max(0, idx))
        self.cmb_voice.blockSignals(False)

    def _reload_voices(self):
        voice.installed_voices(force=True)
        self._fill_voices()
        self.msg.setText("已刷新系统发音人列表")

    def _sync_backend(self, *_):
        sapi = self.cmb_backend.currentData() == "sapi"
        for w in (self.lb_voice, self.cmb_voice, self.btn_reload_voice, self.lb_rate,
                  self.spn_rate, self.lb_volume, self.spn_volume):
            w.setEnabled(sapi)
        for w in (self.lb_cmd, self.ed_cmd, self.lb_cmd_hint):
            w.setEnabled(not sapi)

    def _collect(self) -> dict:
        return {
            "voice": self.chk_on.isChecked(),
            "voice_backend": self.cmb_backend.currentData() or "sapi",
            "voice_name": self.cmb_voice.currentData() or "",
            "voice_rate": int(self.spn_rate.value()),
            "voice_volume": int(self.spn_volume.value()),
            "voice_command": self.ed_cmd.text().strip(),
            # 只保存用户真正改过的文字；默认文案按当前界面语言动态生成，
            # 这样切换语言后默认播报文字也会跟着切换。
            "voice_texts": {k: self._custom_text(k, ed) for k, ed in self.ed_texts.items()},
        }

    @staticmethod
    def _custom_text(key: str, ed) -> str:
        s = ed.text().strip()
        default_zh = alert_engine.DEFAULT_TEXTS[key]
        if not s or s == default_zh or s == i18n.tr(default_zh):
            return ""
        return s

    def load(self, cfg: dict):
        cfg = cfg or {}
        self.chk_on.setChecked(bool(cfg.get("voice", True)))
        i = self.cmb_backend.findData(cfg.get("voice_backend") or "sapi")
        self.cmb_backend.setCurrentIndex(i if i >= 0 else 0)
        self._fill_voices()
        i = self.cmb_voice.findData(cfg.get("voice_name") or "")
        self.cmb_voice.setCurrentIndex(max(0, i))
        try:
            self.spn_rate.setValue(int(cfg.get("voice_rate", 1)))
            self.spn_volume.setValue(int(cfg.get("voice_volume", 100)))
        except (TypeError, ValueError):
            pass
        self.ed_cmd.setText(cfg.get("voice_command") or "")
        texts = cfg.get("voice_texts") or {}
        for k, ed in self.ed_texts.items():
            val = str(texts.get(k) or "").strip()
            if val and val != alert_engine.DEFAULT_TEXTS[k] \
                    and val != i18n.tr(alert_engine.DEFAULT_TEXTS[k]):
                ed.setText(val)
                self._shown_defaults.pop(k, None)
            else:
                txt = i18n.tr(alert_engine.DEFAULT_TEXTS[k])
                ed.setText(txt)
                self._shown_defaults[k] = txt
        self._sync_backend()

    def set_voice_enabled(self, on: bool):
        """同步顶栏快捷开关，不触碰本页尚未保存的其他编辑。"""
        self.chk_on.setChecked(bool(on))

    def _reset_texts(self):
        for k, ed in self.ed_texts.items():
            txt = i18n.tr(alert_engine.DEFAULT_TEXTS[k])
            ed.setText(txt)
            self._shown_defaults[k] = txt
        self.msg.setText("已恢复默认文字（点击保存生效）")

    def retranslate_defaults(self):
        """切换语言后刷新仍为默认值的播报文字；用户自定义文字不动。"""
        for k, ed in self.ed_texts.items():
            shown = self._shown_defaults.get(k)
            if shown is not None and ed.text().strip() == shown:
                txt = i18n.tr(alert_engine.DEFAULT_TEXTS[k])
                ed.setText(txt)
                self._shown_defaults[k] = txt

    def _save(self):
        cfg = self._collect()
        self.msg.setText("已保存并应用")
        self.changed.emit(cfg)

    def test_text(self, key: str | None):
        cfg = self._collect()
        voice.configure({"backend": cfg["voice_backend"], "voice": cfg["voice_name"],
                         "rate": cfg["voice_rate"], "volume": cfg["voice_volume"],
                         "command": cfg["voice_command"]})
        if key is None:
            voice.test(i18n.tr("语音提示测试。星寻者·星枢，实时遥测驾驶舱。"))
        else:
            tpl = self.ed_texts[key].text().strip() or i18n.tr(alert_engine.DEFAULT_TEXTS[key])
            try:
                sample = _SAMPLE_EN if i18n.get_language() == "en" else _SAMPLE
                msg = tpl.format(**sample)
            except Exception:
                msg = tpl
            voice.test(msg)
