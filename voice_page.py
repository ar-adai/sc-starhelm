# -*- coding: utf-8 -*-
"""语音提示设置页：独立于外观/连接设置；可选系统发音人、语速、音量或自定义本地语音模型。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
                               QLineEdit, QComboBox, QSpinBox, QCheckBox, QScrollArea, QFrame,
                               QPlainTextEdit, QDialog, QDoubleSpinBox, QMessageBox, QApplication)

import theme as T
from theme import font
import voice
import voice_commands
import alert_engine
import custom_alerts
import i18n
from pages import Panel

# 每条告警试听时使用的示例变量（真实播报时由 AlertEngine 填实测值）
_SAMPLE = {
    "face": "前", "face_pct": "70", "shield_pct": "70", "destination": "弧光星",
    "distance": "12.3 公里", "eta": "8.0 秒", "pct": "18", "health": "25",
    "count": "3", "radar_altitude": "46.0 米",
}
_SAMPLE_EN = {
    "face": "front", "face_pct": "70", "shield_pct": "70", "destination": "ArcCorp",
    "distance": "12.3 km", "eta": "8.0 s", "pct": "18", "health": "25",
    "count": "3", "radar_altitude": "46.0 m",
}


class VoicePage(QWidget):
    changed = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._shown_defaults = {}
        self._custom_rules: list[dict] = []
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
        self._edit_css = edit_css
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
        self._btn_css = btn_css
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
        self.cmb_backend.addItem("Windows 系统音色（本机 SAPI）", "sapi")
        self.cmb_backend.addItem("自定义 TTS 命令（本机模型/程序）", "command")
        self.cmb_backend.setStyleSheet(combo_css)
        self.cmb_backend.setMinimumWidth(360)
        self.cmb_backend.currentIndexChanged.connect(self._sync_backend)
        engine_row.addWidget(QLabel("音色来源"))
        engine_row.addWidget(self.cmb_backend)
        engine_row.addStretch(1)
        g.addLayout(engine_row, 0, 0, 1, 4)

        self.lb_voice = QLabel("音色（系统语音）")
        self.lb_voice.setStyleSheet(lab)
        g.addWidget(self.lb_voice, 1, 0, Qt.AlignRight | Qt.AlignVCenter)
        voice_row = QHBoxLayout()
        voice_row.setSpacing(8)
        self.cmb_voice = QComboBox()
        self.cmb_voice.setStyleSheet(combo_css)
        self.cmb_voice.setMinimumWidth(280)
        voice_row.addWidget(self.cmb_voice, 1)
        self.btn_reload_voice = QPushButton("刷新音色")
        self.btn_reload_voice.setCursor(Qt.PointingHandCursor)
        self.btn_reload_voice.setFont(font(12.0, 500))
        self.btn_reload_voice.setStyleSheet(btn_css)
        self.btn_reload_voice.clicked.connect(self._reload_voices)
        voice_row.addWidget(self.btn_reload_voice)
        self.btn_windows_voice = QPushButton("打开系统语音设置")
        self.btn_windows_voice.setCursor(Qt.PointingHandCursor)
        self.btn_windows_voice.setFont(font(12.0, 500))
        self.btn_windows_voice.setStyleSheet(btn_css)
        self.btn_windows_voice.setToolTip("打开 Windows 的语音设置页，安装或管理系统语音包。")
        self.btn_windows_voice.clicked.connect(self._open_windows_voice_settings)
        voice_row.addWidget(self.btn_windows_voice)
        g.addLayout(voice_row, 1, 1, 1, 3)
        self.lb_voice_info = QLabel("")
        self.lb_voice_info.setFont(font(11.0))
        self.lb_voice_info.setWordWrap(True)
        self.lb_voice_info.setStyleSheet(f"color:{T.DIM.name()};")
        g.addWidget(self.lb_voice_info, 2, 1, 1, 3)
        self._fill_voices()

        self.lb_rate = QLabel("语速 / 音调")
        self.lb_rate.setStyleSheet(lab)
        g.addWidget(self.lb_rate, 3, 0, Qt.AlignRight | Qt.AlignVCenter)
        rate_row = QHBoxLayout()
        rate_row.setSpacing(8)
        self.spn_rate = QSpinBox()
        self.spn_rate.setRange(-10, 10)
        self.spn_rate.setValue(1)
        self.spn_rate.setToolTip("Windows SAPI 语速，-10 最慢，10 最快。")
        self.spn_rate.setStyleSheet(spin_css)
        rate_row.addWidget(self.spn_rate)
        self.lb_pitch = QLabel("音调")
        self.lb_pitch.setStyleSheet(lab)
        rate_row.addSpacing(10)
        rate_row.addWidget(self.lb_pitch)
        self.spn_pitch = QSpinBox()
        self.spn_pitch.setRange(-10, 10)
        self.spn_pitch.setValue(0)
        self.spn_pitch.setToolTip("在同一 Windows 音色上调整音调，-10 更低，10 更高；0 为原声。")
        self.spn_pitch.setStyleSheet(spin_css)
        rate_row.addWidget(self.spn_pitch)
        self.lb_volume = QLabel("音量")
        self.lb_volume.setStyleSheet(lab)
        rate_row.addSpacing(10)
        rate_row.addWidget(self.lb_volume)
        self.spn_volume = QSpinBox()
        self.spn_volume.setRange(0, 100)
        self.spn_volume.setValue(100)
        self.spn_volume.setSuffix(" %")
        self.spn_volume.setStyleSheet(spin_css)
        rate_row.addWidget(self.spn_volume)
        rate_row.addStretch(1)
        g.addLayout(rate_row, 3, 1, 1, 3)

        self.lb_cmd = QLabel("自定义 TTS 命令")
        self.lb_cmd.setStyleSheet(lab)
        g.addWidget(self.lb_cmd, 4, 0, Qt.AlignRight | Qt.AlignVCenter)
        cmd_row = QHBoxLayout()
        cmd_row.setSpacing(8)
        self.ed_cmd = QLineEdit()
        self.ed_cmd.setStyleSheet(edit_css)
        self.ed_cmd.setPlaceholderText(
            '例：python D:\\my_tts.py --text "{text}" --out "{out}"（程序会传入文本并播放生成的 wav）')
        cmd_row.addWidget(self.ed_cmd, 1)
        self.btn_probe_cmd = QPushButton("测试命令")
        self.btn_probe_cmd.setCursor(Qt.PointingHandCursor)
        self.btn_probe_cmd.setFont(font(12.0, 500))
        self.btn_probe_cmd.setStyleSheet(btn_css)
        self.btn_probe_cmd.setToolTip("真实执行一次自定义命令并检查返回码或生成的 wav 文件；不会自动播放。")
        self.btn_probe_cmd.clicked.connect(self._probe_custom_command)
        cmd_row.addWidget(self.btn_probe_cmd)
        g.addLayout(cmd_row, 4, 1, 1, 3)
        self.lb_cmd_probe = QLabel("")
        self.lb_cmd_probe.setFont(font(11.0, 500))
        self.lb_cmd_probe.setWordWrap(True)
        self.lb_cmd_probe.setStyleSheet(f"color:{T.DIM.name()};")
        g.addWidget(self.lb_cmd_probe, 5, 1, 1, 3)
        self.lb_cmd_hint = QLabel(
            "仅在「自定义 TTS 命令」模式下执行。{text} = 播报文字（必填）；{out} 可选，程序会给出临时 wav 路径，"
            "命令写出音频后由本程序播放；如果命令自己负责播放，则不要写 {out}。还可使用 "
            "{voice} / {rate} / {pitch} / {volume}。命令完全在本机运行，本程序不会上传播报文字。")
        self.lb_cmd_hint.setFont(font(11.0))
        self.lb_cmd_hint.setWordWrap(True)
        self.lb_cmd_hint.setStyleSheet(f"color:{T.DIM.name()};")
        g.addWidget(self.lb_cmd_hint, 6, 1, 1, 3)
        help_row = QHBoxLayout()
        help_row.setSpacing(8)
        self.btn_tts_example = QPushButton("填入模板")
        self.btn_tts_example.setCursor(Qt.PointingHandCursor)
        self.btn_tts_example.setFont(font(12.0, 500))
        self.btn_tts_example.setStyleSheet(btn_css)
        self.btn_tts_example.clicked.connect(self._fill_tts_example)
        help_row.addWidget(self.btn_tts_example)
        self.btn_voice_help = QPushButton("如何添加/切换音色？")
        self.btn_voice_help.setCursor(Qt.PointingHandCursor)
        self.btn_voice_help.setFont(font(12.0, 500))
        self.btn_voice_help.setStyleSheet(btn_css)
        self.btn_voice_help.clicked.connect(self._show_voice_help)
        help_row.addWidget(self.btn_voice_help)
        help_row.addStretch(1)
        g.addLayout(help_row, 7, 1, 1, 3)
        g.setColumnStretch(3, 1)
        card2.body.addLayout(g)
        root.addWidget(card2)

        # ---- 离线语音指令（Windows 本机识别）----
        card_cmd = Panel("语音指令 · 离线识别", "本机处理 · 不录音 · 不上传")
        cg = QGridLayout()
        cg.setHorizontalSpacing(12)
        cg.setVerticalSpacing(9)
        self.cmb_cmd_mode = QComboBox()
        self.cmb_cmd_mode.addItem("关闭", "off")
        self.cmb_cmd_mode.addItem("语音演练（只回读，不执行）", "drill")
        self.cmb_cmd_mode.addItem("实飞指令（调用官方游戏动作）", "live")
        self.cmb_cmd_mode.setStyleSheet(combo_css)
        self.cmb_cmd_mode.currentIndexChanged.connect(self._sync_command_controls)
        cg.addWidget(QLabel("识别模式"), 0, 0, Qt.AlignRight | Qt.AlignVCenter)
        cg.addWidget(self.cmb_cmd_mode, 0, 1)

        self.cmb_cmd_trigger = QComboBox()
        self.cmb_cmd_trigger.addItem("先说唤醒词再下令", "wake")
        self.cmb_cmd_trigger.addItem("连续识别（无需唤醒词）", "continuous")
        self.cmb_cmd_trigger.setStyleSheet(combo_css)
        cg.addWidget(QLabel("触发方式"), 0, 2, Qt.AlignRight | Qt.AlignVCenter)
        cg.addWidget(self.cmb_cmd_trigger, 0, 3)

        self.ed_cmd_wake = QLineEdit(voice_commands.DEFAULT_WAKE)
        self.ed_cmd_wake.setMaxLength(8)
        self.ed_cmd_wake.setStyleSheet(edit_css)
        self.ed_cmd_wake.setFixedWidth(140)
        cg.addWidget(QLabel("唤醒词"), 1, 0, Qt.AlignRight | Qt.AlignVCenter)
        cg.addWidget(self.ed_cmd_wake, 1, 1)

        self.spn_cmd_conf = QSpinBox()
        self.spn_cmd_conf.setRange(55, 98)
        self.spn_cmd_conf.setValue(voice_commands.DEFAULT_THRESHOLD)
        self.spn_cmd_conf.setSuffix(" %")
        self.spn_cmd_conf.setStyleSheet(spin_css)
        self.spn_cmd_conf.setToolTip("低于该置信度的识别结果不会执行；建议先保持 80% 以上并在演练模式测试。")
        cg.addWidget(QLabel("置信度门槛"), 1, 2, Qt.AlignRight | Qt.AlignVCenter)
        cg.addWidget(self.spn_cmd_conf, 1, 3)

        self.lb_cmd_status = QLabel("语音指令已关闭")
        self.lb_cmd_status.setFont(font(11.5, 500))
        self.lb_cmd_status.setWordWrap(True)
        self.lb_cmd_status.setStyleSheet(f"color:{T.MUTED.name()};")
        cg.addWidget(self.lb_cmd_status, 2, 0, 1, 4)
        cg.setColumnStretch(1, 1)
        cg.setColumnStretch(3, 1)
        card_cmd.body.addLayout(cg)

        self.lb_cmd_help = QLabel(
            "离线语音识别使用 Windows 自带的简体中文 Speech Recognition；若系统缺少中文识别语言包，"
            "状态会提示且不会联网下载。建议先选择「语音演练」测试，确认识别正确后再改用「实飞指令」；"
            "建议佩戴耳机，避免程序播报被麦克风再次拾取。")
        self.lb_cmd_help.setFont(font(11.5))
        self.lb_cmd_help.setWordWrap(True)
        self.lb_cmd_help.setStyleSheet(f"color:{T.DIM.name()};")
        card_cmd.body.addWidget(self.lb_cmd_help)

        cards = {}
        for group, label, sample in voice_commands.command_labels():
            cards.setdefault(group, []).append(f"{label}")
        examples = "　·　".join(
            f"{group}：{'、'.join(labels)}" for group, labels in cards.items())
        self.lb_cmd_examples = QLabel(i18n.pick("语音动作：\n", "Spoken commands:\n") + examples)
        self.lb_cmd_examples.setFont(font(11.0))
        self.lb_cmd_examples.setWordWrap(True)
        self.lb_cmd_examples.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.lb_cmd_examples.setStyleSheet(f"color:{T.MUTED.name()}; line-height:145%;")
        card_cmd.body.addWidget(self.lb_cmd_examples)

        alias_hint = QLabel(
            "自定义说法（每行一条：指令名称 = 说法1，说法2。也可以直接写指令键，"
            "如 report_fuel = 余油量；每组最多 5 个说法。新增说法不会覆盖内置安全校验，"
            "危险动作弹射/自毁/紧急撤离/抛货不开放语音执行。）")
        alias_hint.setFont(font(11.0))
        alias_hint.setWordWrap(True)
        alias_hint.setStyleSheet(f"color:{T.DIM.name()};")
        card_cmd.body.addWidget(alias_hint)
        self.ed_cmd_aliases = QPlainTextEdit()
        self.ed_cmd_aliases.setPlaceholderText("例如：\n汇报燃料 = 还剩多少油，余油量\n打开舱门 = 开门，帮我开门")
        self.ed_cmd_aliases.setFixedHeight(86)
        self.ed_cmd_aliases.setStyleSheet(
            f"QPlainTextEdit{{background:{T.BG0.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:8px;color:{T.TEXT.name()};padding:6px 8px;font-size:12.5px;}}"
            f"QPlainTextEdit:focus{{border-color:{T.CYAN_B.name()};}}")
        card_cmd.body.addWidget(self.ed_cmd_aliases)
        root.addWidget(card_cmd)

        # ---- 自定义告警 + 内置文字自定义 ----
        card3 = Panel("提示文字与自定义告警", "")
        self.card3 = card3
        alert_row = QHBoxLayout()
        alert_row.setSpacing(10)
        self.btn_add_alert = QPushButton("＋ 新增告警 / 播报文字")
        self.btn_add_alert.setCursor(Qt.PointingHandCursor)
        self.btn_add_alert.setFont(font(12.5, 600))
        self.btn_add_alert.setStyleSheet(primary_css)
        self.btn_add_alert.setToolTip(
            "自定义监测项目、触发条件、阈值和播报文字。保存本页后生效。")
        self.btn_add_alert.clicked.connect(self._add_custom_alert)
        alert_row.addWidget(self.btn_add_alert)
        alert_hint = QLabel(
            "自定义告警只根据真实遥测触发：从“不满足”变为“满足”时播报一次，条件恢复后再次满足才会再次播报；"
            "冷却时间内不会重复。播报文字里可使用 {name}、{value}、{unit}。")
        alert_hint.setFont(font(11.0))
        alert_hint.setWordWrap(True)
        alert_hint.setStyleSheet(f"color:{T.DIM.name()};")
        alert_row.addWidget(alert_hint, 1)
        card3.body.addLayout(alert_row)
        self.custom_rules_host = QWidget()
        self.custom_rules_host.setStyleSheet("background:transparent;")
        self.custom_rules_layout = QVBoxLayout(self.custom_rules_host)
        self.custom_rules_layout.setContentsMargins(0, 0, 0, 0)
        self.custom_rules_layout.setSpacing(5)
        card3.body.addWidget(self.custom_rules_host)
        sep = QLabel("内置告警文字")
        sep.setFont(font(12.5, 600))
        sep.setStyleSheet(f"color:{T.CYAN_B.name()}; padding-top:6px;")
        card3.body.addWidget(sep)
        # 表头与内置告警共用同一套列宽：告警事件 | 播报文字 | 试听
        head = QGridLayout()
        head.setHorizontalSpacing(8)
        h1 = QLabel("告警事件")
        h1.setFont(font(11.5, 600))
        h1.setStyleSheet(f"color:{T.MUTED.name()};")
        h2 = QLabel("播报文字（花括号内为实时遥测值，可自行改写；保留占位符才会念出数值）")
        h2.setFont(font(11.5, 600))
        h2.setStyleSheet(f"color:{T.MUTED.name()};")
        head.addWidget(h1, 0, 0)
        head.addWidget(h2, 0, 1)
        head.setColumnStretch(1, 1)
        self._alert_head = head
        card3.body.addLayout(head)
        self.ed_texts = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        self._alert_grid = grid
        self._alert_labels = []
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
            self._alert_labels.append(lb)
        grid.setColumnStretch(1, 1)
        self._builtin_label_w = max((lb.sizeHint().width() for lb in self._alert_labels),
                                    default=0)
        grid.setColumnMinimumWidth(0, self._builtin_label_w)
        head.setColumnMinimumWidth(0, self._builtin_label_w)
        self._custom_rule_widgets: dict[str, dict] = {}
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
        self._rebuild_custom_rules()
        root.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        self._sync_backend()
        self.cmb_cmd_trigger.currentIndexChanged.connect(self._sync_command_controls)
        self._sync_command_controls()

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
        self._update_voice_info()

    def _reload_voices(self):
        voice.installed_voices(force=True)
        self._fill_voices()
        self.msg.setText("已刷新系统音色列表")

    def _update_voice_info(self):
        if not hasattr(self, "lb_voice_info"):
            return
        if self.cmb_backend.currentData() != "sapi":
            self.lb_voice_info.setText(i18n.pick(
                "当前是自定义 TTS 命令模式：由下方命令负责发声；系统音色、语速、音调和音量不会作用于该命令。"
                "如果命令需要这些参数，可在模板里写 {voice}、{rate}、{pitch}、{volume}。",
                "Custom TTS command mode: the command below speaks. System voice, rate, pitch and volume "
                "do not affect it unless the template uses {voice}, {rate}, {pitch} and {volume}."))
            self.lb_voice_info.setStyleSheet(f"color:{T.MUTED.name()};")
            return
        names = [self.cmb_voice.itemText(i) for i in range(1, self.cmb_voice.count())]
        if names:
            shown = "、".join(names[:4]) + ("…" if len(names) > 4 else "")
            txt = i18n.pick(
                f"已检测到 {len(names)} 个 Windows 系统音色：{shown}。音色来自 Windows 或第三方 SAPI5 语音包；"
                "本软件不内置、不下载音色。选中后点「试听当前音色」即可听，保存后生效。",
                f"{len(names)} Windows system voice(s) detected: {shown}. Voices come from Windows or "
                "third-party SAPI5 packs; StarHelm does not bundle/download voices. Select one and use "
                "Preview current voice; press Save to apply.")
            if len(names) <= 1:
                txt += i18n.pick(
                    " 想换音色：点「打开系统语音设置」安装更多语音包，回到这里点「刷新音色」；"
                    "也可以调整音调/语速，或改用自定义 TTS 命令。",
                    " To get more timbres: open Windows speech settings, install voice packs, then Refresh "
                    "voices here; or adjust pitch/rate, or use a custom TTS command.")
            self.lb_voice_info.setText(txt)
            self.lb_voice_info.setStyleSheet(
                f"color:{T.GOLD.name() if len(names) <= 1 else T.DIM.name()};")
        else:
            self.lb_voice_info.setText(i18n.pick(
                "未检测到 Windows SAPI 音色。请点「打开系统语音设置」安装语音包后点「刷新音色」，"
                "或改用自定义 TTS 命令。",
                "No Windows SAPI voices found. Open Windows speech settings, install a voice pack, then "
                "Refresh voices here, or use a custom TTS command."))
            self.lb_voice_info.setStyleSheet(f"color:{T.ORANGE.name()};")

    def _sync_backend(self, *_):
        sapi = self.cmb_backend.currentData() == "sapi"
        for w in (self.lb_voice, self.cmb_voice, self.btn_reload_voice,
                  self.btn_windows_voice, self.lb_rate, self.spn_rate, self.lb_pitch,
                  self.spn_pitch, self.lb_volume, self.spn_volume):
            w.setEnabled(sapi)
        for w in (self.lb_cmd, self.ed_cmd, self.lb_cmd_hint,
                  self.btn_probe_cmd, self.btn_tts_example):
            w.setEnabled(not sapi)
        if not sapi:
            self.lb_cmd_probe.setText(i18n.pick(
                "先填写命令并点「测试命令」；示例只是格式模板，需要替换成你本机实际安装的 TTS 程序/脚本。",
                "Fill in a command and press Test command. The template is only an example; replace it "
                "with a TTS program/script actually installed on this PC."))
            self.lb_cmd_probe.setStyleSheet(f"color:{T.DIM.name()};")
        self._update_voice_info()

    def _fill_tts_example(self):
        self.ed_cmd.setText('python D:\\my_tts.py --text "{text}" --out "{out}"')
        self.ed_cmd.setFocus()
        self.lb_cmd_probe.setText(i18n.pick(
            "已填入格式模板。请把 D:\\my_tts.py 换成你本机实际存在的 TTS 程序或脚本路径，再点「测试命令」。",
            "Template inserted. Replace D:\\my_tts.py with a TTS program/script that exists on this PC, "
            "then press Test command."))
        self.lb_cmd_probe.setStyleSheet(f"color:{T.GOLD.name()};")

    def _probe_custom_command(self):
        cfg = self._collect()
        voice.configure({
            "backend": "command", "voice": cfg["voice_name"], "rate": cfg["voice_rate"],
            "pitch": cfg["voice_pitch"], "volume": cfg["voice_volume"],
            "command": cfg["voice_command"],
        })
        self.btn_probe_cmd.setEnabled(False)
        self.btn_probe_cmd.setText("正在测试…")
        self.lb_cmd_probe.setText(i18n.tr("正在真实执行一次 TTS 命令，请稍候…"))
        self.lb_cmd_probe.setStyleSheet(f"color:{T.MUTED.name()};")
        QApplication.processEvents()
        try:
            ok, detail = voice.probe_command(cfg["voice_command"])
        finally:
            self.btn_probe_cmd.setText("测试命令")
            self.btn_probe_cmd.setEnabled(self.cmb_backend.currentData() != "sapi")
        self.lb_cmd_probe.setText(detail)
        self.lb_cmd_probe.setStyleSheet(
            f"color:{T.GREEN.name() if ok else T.ORANGE.name()};")

    def _open_windows_voice_settings(self):
        try:
            opened = QDesktopServices.openUrl(QUrl("ms-settings:speech"))
        except Exception:
            opened = False
        if not opened:
            QMessageBox.information(
                self, i18n.tr("打开系统语音设置"),
                i18n.pick(
                    "请按 Win+I 打开 Windows 设置 → 时间和语言 → 语音 → 添加语音，安装需要的语音包，"
                    "然后回到这里点「刷新音色」。",
                    "Press Win+I → Time & language → Speech → Add voices, install a voice pack, "
                    "then return here and press Refresh voices."))

    def _show_voice_help(self):
        QMessageBox.information(
            self, i18n.tr("如何添加/切换音色？"),
            i18n.pick(
                "1. 音色从哪里来\n"
                "   StarHelm 不内置、不下载音色。下拉框只列出 Windows 已安装的 SAPI5 系统音色；"
                "没有安装新的语音包时，只有系统自带的几个。\n\n"
                "2. 安装更多系统音色\n"
                "   点「打开系统语音设置」（Win+I → 时间和语言 → 语音 → 添加语音），安装需要的语言/语音包，"
                "完成后回到本页点「刷新音色」。部分语音包需要重启或重新登录后才会出现。\n\n"
                "3. 切换与试听\n"
                "   在「音色（系统语音）」下拉框选一个非“自动”的条目；点「试听当前音色」立即听。"
                "保存并应用后，新的告警与自定义告警都用它播报。\n\n"
                "4. 只有一个系统音色时\n"
                "   可以调整「音调」「语速」得到不同听感；或者把「音色来源」改成「自定义 TTS 命令」，"
                "填入本机已安装的 TTS 程序/模型命令（支持 {text}、{out}、{voice}、{rate}、{pitch}、{volume}）。"
                "示例模板需要把 D:\\my_tts.py 换成你自己的程序。\n\n"
                "5. 自定义 TTS 命令是什么\n"
                "   程序执行你填写的命令，把你的播报文字作为参数；如果模板包含 {out}，命令生成 wav 后由 StarHelm 播放；"
                "如果命令自己播放，就不要写 {out}。命令与模型在本机运行，程序不会上传播报文字。",
                "1. Where voices come from\n"
                "   StarHelm bundles and downloads no voices. The list only shows Windows SAPI5 voices "
                "installed on this PC.\n\n"
                "2. Install more system voices\n"
                "   Open Windows speech settings (Win+I → Time & language → Speech → Add voices), install "
                "language/voice packs, then return and press Refresh voices. Some packs need a restart or sign-in.\n\n"
                "3. Switch and preview\n"
                "   Pick a non-Auto entry under System voice, then use Preview current voice. Press Save to "
                "apply to alerts and custom alerts.\n\n"
                "4. Only one system voice?\n"
                "   Use Pitch/Rate for variation, or choose Custom TTS command and enter a command for a TTS "
                "program/model already installed locally ({text}, {out}, {voice}, {rate}, {pitch}, {volume}). "
                "Replace D:\\my_tts.py in the template with your own program.\n\n"
                "5. What is a custom TTS command?\n"
                "   StarHelm runs your command with the spoken text. With {out}, the command writes a wav file "
                "that StarHelm plays; without {out}, the command must play audio itself. Both run locally."))

    def _sync_command_controls(self, *_):
        on = self.cmb_cmd_mode.currentData() != "off"
        for w in (self.cmb_cmd_trigger, self.spn_cmd_conf, self.ed_cmd_aliases,
                  self.lb_cmd_help, self.lb_cmd_examples):
            w.setEnabled(on)
        wake_on = on and self.cmb_cmd_trigger.currentData() == "wake"
        self.ed_cmd_wake.setEnabled(wake_on)

    def _collect(self) -> dict:
        return {
            "voice": self.chk_on.isChecked(),
            "voice_backend": self.cmb_backend.currentData() or "sapi",
            "voice_name": self.cmb_voice.currentData() or "",
            "voice_rate": int(self.spn_rate.value()),
            "voice_pitch": int(self.spn_pitch.value()),
            "voice_volume": int(self.spn_volume.value()),
            "voice_command": self.ed_cmd.text().strip(),
            "cmd_mode": self.cmb_cmd_mode.currentData() or "off",
            "cmd_trigger": self.cmb_cmd_trigger.currentData() or "wake",
            "cmd_wake": self.ed_cmd_wake.text().strip() or voice_commands.DEFAULT_WAKE,
            "cmd_threshold": int(self.spn_cmd_conf.value()),
            "cmd_aliases": self.ed_cmd_aliases.toPlainText(),
            # 只保存用户真正改过的文字；默认文案按当前界面语言动态生成，
            # 这样切换语言后默认播报文字也会跟着切换。
            "voice_texts": {k: self._custom_text(k, ed) for k, ed in self.ed_texts.items()},
            "custom_alerts": [dict(r) for r in self._custom_rules],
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
            self.spn_pitch.setValue(int(cfg.get("voice_pitch", 0)))
            self.spn_volume.setValue(int(cfg.get("voice_volume", 100)))
        except (TypeError, ValueError):
            pass
        self.ed_cmd.setText(cfg.get("voice_command") or "")
        i = self.cmb_cmd_mode.findData(cfg.get("cmd_mode") or voice_commands.DEFAULT_MODE)
        self.cmb_cmd_mode.setCurrentIndex(i if i >= 0 else 0)
        i = self.cmb_cmd_trigger.findData(cfg.get("cmd_trigger") or voice_commands.DEFAULT_TRIGGER)
        self.cmb_cmd_trigger.setCurrentIndex(i if i >= 0 else 0)
        self.ed_cmd_wake.setText(str(cfg.get("cmd_wake") or voice_commands.DEFAULT_WAKE))
        try:
            self.spn_cmd_conf.setValue(int(cfg.get("cmd_threshold", voice_commands.DEFAULT_THRESHOLD)))
        except (TypeError, ValueError):
            self.spn_cmd_conf.setValue(voice_commands.DEFAULT_THRESHOLD)
        self.ed_cmd_aliases.setPlainText(str(cfg.get("cmd_aliases") or ""))
        self._sync_command_controls()
        self._custom_rules = custom_alerts.sanitize_rules(cfg.get("custom_alerts") or [])
        self._rebuild_custom_rules()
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

    # -- 自定义告警规则 -----------------------------------------------------
    @staticmethod
    def _link_btn(text: str) -> QPushButton:
        b = QPushButton(text)
        b.setCursor(Qt.PointingHandCursor)
        b.setFont(font(9.8, 500))
        b.setFixedHeight(16)
        b.setFixedWidth(max(24, min(28, b.fontMetrics().horizontalAdvance(text) + 8)))
        b.setStyleSheet(
            f"QPushButton{{background:transparent;border:none;color:{T.MUTED.name()};padding:0;}}"
            f"QPushButton:hover{{color:{T.CYAN_B.name()};}}")
        return b

    def _rule_by_id(self, rid: str):
        for rule in self._custom_rules:
            if rule.get("id") == rid:
                return rule
        return None

    def _rebuild_custom_rules(self):
        layout = getattr(self, "custom_rules_layout", None)
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._custom_rule_widgets = {}

        label_w = max(60, int(getattr(self, "_builtin_label_w", 0)))
        probe = QCheckBox()
        probe.setFont(font(12.5, 500))
        fm = probe.fontMetrics()
        full_labels = {}
        for rule in self._custom_rules:
            rid = rule["id"]
            name = rule.get("name") or i18n.tr("自定义告警")
            desc = custom_alerts.describe_rule(rule)
            fd = custom_alerts.FIELD_BY_KEY.get(rule.get("field") or "")
            if fd is not None and fd.label and fd.label in name:
                # 名称里已包含监测项时（如“跃迁准备告警”），条件不再重复写监测项。
                tv, unit = custom_alerts.field_display(
                    rule["field"], custom_alerts.threshold_value(rule))
                desc = f"{custom_alerts.op_label(rule.get('op'))} {tv}{unit}"
            full = f"{name}：{desc}"
            full_labels[rid] = full
            label_w = max(label_w, min(248, 24 + fm.horizontalAdvance(full)))
        label_w = int(label_w)
        # 自定义告警与下方内置告警共用第 0 列宽度，输入框和试听按钮上下对齐。
        for grid in (getattr(self, "_alert_head", None), getattr(self, "_alert_grid", None)):
            if grid is not None:
                grid.setColumnMinimumWidth(0, label_w)

        if not self._custom_rules:
            empty = QLabel("还没有自定义告警。点上方「＋ 新增告警 / 播报文字」可以添加自己的监测项目、阈值和播报内容。")
            empty.setFont(font(11.5))
            empty.setWordWrap(True)
            empty.setStyleSheet(f"color:{T.DIM.name()}; padding:2px 0 4px 0;")
            layout.addWidget(empty)
        else:
            for rule in self._custom_rules:
                rid = rule["id"]
                row_w = QWidget()
                row_w.setStyleSheet("background:transparent;")
                row = QGridLayout(row_w)
                row.setContentsMargins(0, 0, 0, 0)
                row.setHorizontalSpacing(8)
                row.setVerticalSpacing(0)
                row.setColumnMinimumWidth(0, label_w)
                row.setColumnStretch(1, 1)

                enabled = bool(rule.get("enabled", True))
                chk = QCheckBox()
                chk.setFont(font(12.5, 500))
                chk.setText(fm.elidedText(full_labels[rid], Qt.ElideRight, max(40, label_w - 26)))
                chk.setChecked(enabled)
                chk.setStyleSheet(
                    f"QCheckBox{{color:{T.TEXT.name() if enabled else T.DIM.name()};}}")
                chk.setToolTip(
                    i18n.pick("勾选启用这条自定义告警（保存后生效）；点右侧「编辑」修改条件/阈值/名称。",
                              "Tick to enable this custom alert (applies after saving); use Edit on the right to change condition/threshold/name.")
                    + "\n" + full_labels[rid] + " → " + custom_alerts.format_text(rule))
                chk.toggled.connect(lambda on, k=rid: self._set_rule_enabled(k, bool(on)))
                row.addWidget(chk, 0, 0)

                ed = QLineEdit(str(rule.get("text") or ""))
                ed.setFont(font(12.5))
                ed.setStyleSheet(self._edit_css)
                ed.setToolTip(i18n.pick(
                    "播报文字（可用 {name}、{value}、{unit}），可像下方内置告警一样直接在这里修改。",
                    "Spoken text (may use {name}, {value}, {unit}); edit it here just like the built-in rows below."))
                ed.textEdited.connect(lambda txt, k=rid: self._set_rule_text(k, txt))
                row.addWidget(ed, 0, 1)

                action_host = QWidget()
                action_host.setStyleSheet("background:transparent;")
                action_host.setFixedWidth(56)
                action_box = QVBoxLayout(action_host)
                action_box.setContentsMargins(0, 0, 0, 0)
                action_box.setSpacing(1)
                b_test = QPushButton(i18n.tr("试听"))
                b_test.setCursor(Qt.PointingHandCursor)
                b_test.setFont(font(11.5, 500))
                b_test.setStyleSheet(self._btn_css)
                b_test.setFixedWidth(56)
                b_test.clicked.connect(lambda _=False, k=rid: self._preview_custom_rule(k))
                action_box.addWidget(b_test)
                links = QHBoxLayout()
                links.setContentsMargins(0, 0, 0, 0)
                links.setSpacing(2)
                b_edit = self._link_btn(i18n.pick("编辑", "Edit"))
                b_edit.setToolTip(i18n.pick("修改告警名称、监测项目、条件、阈值与冷却时间。",
                                            "Edit the alert name, monitored field, condition, threshold and cooldown."))
                b_edit.clicked.connect(lambda _=False, k=rid: self._edit_custom_alert(k))
                b_del = self._link_btn(i18n.pick("删除", "Del"))
                b_del.setToolTip(i18n.pick("删除这条自定义告警。", "Delete this custom alert."))
                b_del.clicked.connect(lambda _=False, k=rid: self._delete_custom_alert(k))
                links.addWidget(b_edit)
                links.addWidget(b_del)
                action_box.addLayout(links)
                row.addWidget(action_host, 0, 2)
                layout.addWidget(row_w)
                self._custom_rule_widgets[rid] = {
                    "row": row_w, "checkbox": chk, "edit": ed,
                    "test": b_test, "edit_btn": b_edit, "delete_btn": b_del,
                    "grid": row,
                }
        self.card3.set_right(i18n.pick(
            f"内置 {len(alert_engine.EVENTS)} 项 · 自定义 {len(self._custom_rules)} 项",
            f"{len(alert_engine.EVENTS)} built-in · {len(self._custom_rules)} custom"))

    def _upsert_custom_rule(self, rule: dict):
        clean = custom_alerts.sanitize_rules([rule])
        if not clean:
            self.msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.msg.setText("自定义告警内容无效，未添加。")
            return False
        clean = clean[0]
        for i, old in enumerate(self._custom_rules):
            if old.get("id") == clean.get("id"):
                self._custom_rules[i] = clean
                break
        else:
            self._custom_rules.append(clean)
        self._rebuild_custom_rules()
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("自定义告警已更新，点击「保存并应用语音设置」生效。")
        return True

    def _add_custom_alert(self):
        dlg = CustomAlertDialog(self, preview_callback=self._preview_text)
        if dlg.exec() == QDialog.Accepted and dlg.result_rule:
            self._upsert_custom_rule(dlg.result_rule)

    def _edit_custom_alert(self, rid: str):
        rule = self._rule_by_id(rid)
        if rule is None:
            return
        dlg = CustomAlertDialog(self, rule=rule, preview_callback=self._preview_text)
        if dlg.exec() == QDialog.Accepted and dlg.result_rule:
            self._upsert_custom_rule(dlg.result_rule)

    def _delete_custom_alert(self, rid: str):
        rule = self._rule_by_id(rid)
        if rule is None:
            return
        ans = QMessageBox.question(
            self, i18n.tr("删除自定义告警"),
            i18n.pick(f"确定删除自定义告警“{rule.get('name')}”吗？保存本页后生效。",
                      f"Delete the custom alert '{rule.get('name')}'? Press Save to apply."),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        self._custom_rules = [r for r in self._custom_rules if r.get("id") != rid]
        self._rebuild_custom_rules()
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("自定义告警已删除，点击「保存并应用语音设置」生效。")

    def _set_rule_enabled(self, rid: str, on: bool):
        rule = self._rule_by_id(rid)
        if rule is not None:
            rule["enabled"] = bool(on)
            self._rebuild_custom_rules()
            self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
            self.msg.setText("自定义告警开关已更改，点击「保存并应用语音设置」生效。")

    def _set_rule_text(self, rid: str, text: str):
        """Inline edit of a custom rule's spoken text (saved with the page)."""
        rule = self._rule_by_id(rid)
        if rule is not None:
            rule["text"] = str(text)

    def _preview_custom_rule(self, rid: str):
        rule = self._rule_by_id(rid)
        if rule is not None:
            self._preview_text(custom_alerts.format_text(rule))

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
        if cfg["voice_backend"] == "command" and not cfg["voice_command"]:
            self.msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.msg.setText("已选自定义 TTS 命令，但命令模板还是空的；请填写命令，或点「填入模板」按提示替换程序路径。")
            self.ed_cmd.setFocus()
            return
        checked, errors = voice_commands.check_config(cfg)
        if errors:
            self.msg.setStyleSheet(f"color:{T.PINK.name()};")
            self.msg.setText(errors[0])
            return
        cfg.update({k: checked[k] for k in ("cmd_mode", "cmd_trigger", "cmd_wake",
                                            "cmd_threshold")})
        self.msg.setStyleSheet(f"color:{T.GREEN.name()};")
        self.msg.setText("已保存并应用")
        self.changed.emit(cfg)

    def set_command_status(self, text: str, ok: bool = True):
        self.lb_cmd_status.setText(str(text or ""))
        col = T.GREEN if ok else T.ORANGE
        self.lb_cmd_status.setStyleSheet(f"color:{col.name()};")

    def test_text(self, key: str | None):
        cfg = self._collect()
        voice.configure({"backend": cfg["voice_backend"], "voice": cfg["voice_name"],
                         "rate": cfg["voice_rate"], "pitch": cfg["voice_pitch"],
                         "volume": cfg["voice_volume"],
                         "command": cfg["voice_command"]})
        if key is None:
            voice.test(i18n.tr("语音提示测试。星巡者·星枢，实时遥测驾驶舱。"))
        else:
            tpl = self.ed_texts[key].text().strip() or i18n.tr(alert_engine.DEFAULT_TEXTS[key])
            try:
                sample = _SAMPLE_EN if i18n.get_language() == "en" else _SAMPLE
                msg = tpl.format(**sample)
            except Exception:
                msg = tpl
            voice.test(msg)

    def _preview_text(self, text: str):
        cfg = self._collect()
        voice.configure({"backend": cfg["voice_backend"], "voice": cfg["voice_name"],
                         "rate": cfg["voice_rate"], "pitch": cfg["voice_pitch"],
                         "volume": cfg["voice_volume"], "command": cfg["voice_command"]})
        voice.test(str(text or ""))


class CustomAlertDialog(QDialog):
    """Editor for one user-defined telemetry alert rule."""

    def __init__(self, parent=None, rule: dict | None = None, preview_callback=None):
        super().__init__(parent)
        self._rule = dict(rule) if isinstance(rule, dict) else None
        self._preview_callback = preview_callback
        self._loading = True
        self._name_auto = self._rule is None
        self.result_rule = None
        self.setWindowTitle(i18n.tr("编辑自定义告警" if rule else "新增自定义告警"))
        self.setModal(True)
        self.resize(680, 390)
        self.setStyleSheet(f"QDialog{{background:{T.BG0.name()};}}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 14)
        outer.setSpacing(10)

        title = QLabel("新增告警 / 播报文字" if self._rule is None else "编辑告警 / 播报文字")
        title.setFont(font(16.0, 700))
        title.setStyleSheet(f"color:{T.TEXT.name()};")
        outer.addWidget(title)
        tip = QLabel(
            "选择要监测的遥测值和条件；条件从“不满足”变为“满足”时播报一次。"
            "缺失的遥测不会触发告警。")
        tip.setFont(font(11.5))
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{T.DIM.name()};")
        outer.addWidget(tip)

        edit_css = (
            f"QLineEdit{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:7px;color:{T.TEXT.name()};padding:6px 9px;font-size:13px;}}"
            f"QLineEdit:focus{{border-color:{T.CYAN_B.name()};}}")
        combo_css = (
            f"QComboBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:7px;color:{T.TEXT.name()};padding:5px 9px;font-size:13px;}}"
            f"QComboBox:focus{{border-color:{T.CYAN_B.name()};}}"
            f"QComboBox QAbstractItemView{{background:{T.BG1.name()};color:{T.TEXT.name()};"
            f"border:1px solid {T.LINE.name()};selection-background-color:{T.CYAN.name()};"
            f"selection-color:{T.BLACK.name()};outline:none;}}")
        spin_css = (
            f"QDoubleSpinBox,QSpinBox{{background:{T.BG1.name()};border:1px solid {T.LINE.name()};"
            f"border-radius:7px;color:{T.TEXT.name()};padding:5px 8px;font-size:13px;min-width:140px;}}"
            f"QDoubleSpinBox:focus,QSpinBox:focus{{border-color:{T.CYAN_B.name()};}}")
        lab_css = f"color:{T.MUTED.name()}; font-size:12.5px;"

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(9)

        def row_label(r: int, text: str):
            lab = QLabel(text)
            lab.setStyleSheet(lab_css)
            form.addWidget(lab, r, 0, Qt.AlignRight | Qt.AlignVCenter)

        row_label(0, "告警名称")
        self.ed_name = QLineEdit()
        self.ed_name.setStyleSheet(edit_css)
        self.ed_name.setPlaceholderText("例如：护盾过低 / 起落架没放")
        self.ed_name.textEdited.connect(self._name_edited)
        form.addWidget(self.ed_name, 0, 1, 1, 3)

        row_label(1, "监测项目")
        self.cmb_field = QComboBox()
        self.cmb_field.setStyleSheet(combo_css)
        for f in custom_alerts.FIELDS:
            self.cmb_field.addItem(f.label, f.key)
        self.cmb_field.currentIndexChanged.connect(self._on_field_changed)
        form.addWidget(self.cmb_field, 1, 1)
        row_label(1, "触发条件")
        self.cmb_op = QComboBox()
        self.cmb_op.setStyleSheet(combo_css)
        form.addWidget(self.cmb_op, 1, 2, 1, 2)

        row_label(2, "阈值")
        self.spn_value = QDoubleSpinBox()
        self.spn_value.setStyleSheet(spin_css)
        self.spn_value.setRange(-1_000_000_000.0, 1_000_000_000.0)
        self.spn_value.setDecimals(2)
        self.spn_value.setValue(40.0)
        form.addWidget(self.spn_value, 2, 1)
        self.cmb_state = QComboBox()
        self.cmb_state.setStyleSheet(combo_css)
        form.addWidget(self.cmb_state, 2, 1)
        row_label(2, "冷却")
        self.spn_cooldown = QSpinBox()
        self.spn_cooldown.setStyleSheet(spin_css)
        self.spn_cooldown.setRange(1, 600)
        self.spn_cooldown.setValue(15)
        self.spn_cooldown.setSuffix(i18n.pick(" 秒", " s"))
        form.addWidget(self.spn_cooldown, 2, 2, 1, 2)

        row_label(3, "播报文字")
        self.ed_text = QLineEdit()
        self.ed_text.setStyleSheet(edit_css)
        self.ed_text.setMaxLength(300)
        self.ed_text.setPlaceholderText("例如：{name}，当前 {value}{unit}，注意检查")
        form.addWidget(self.ed_text, 3, 1, 1, 3)

        row_label(4, "占位符")
        ph = QLabel("{name} 告警名称　{value} 当前/阈值　{unit} 单位　（其余文字原样播报）")
        ph.setFont(font(11.5))
        ph.setWordWrap(True)
        ph.setStyleSheet(f"color:{T.DIM.name()};")
        form.addWidget(ph, 4, 1, 1, 3)
        self.chk_enabled = QCheckBox("启用这条告警")
        self.chk_enabled.setChecked(True)
        self.chk_enabled.setStyleSheet(f"color:{T.TEXT.name()};")
        form.addWidget(self.chk_enabled, 5, 1, 1, 3)
        form.setColumnStretch(1, 1)
        outer.addLayout(form)

        self.lb_status = QLabel("")
        self.lb_status.setFont(font(11.5, 500))
        self.lb_status.setWordWrap(True)
        self.lb_status.setStyleSheet(f"color:{T.DIM.name()};")
        outer.addWidget(self.lb_status)
        outer.addStretch(1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_test = QPushButton("试听播报文字")
        self.btn_test.setCursor(Qt.PointingHandCursor)
        self.btn_test.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {T.LINE_HI.name()};"
            f"border-radius:8px;color:{T.MUTED.name()};padding:0 14px;height:34px;}}"
            f"QPushButton:hover{{color:{T.TEXT.name()};border-color:{T.CYAN_B.name()};}}")
        self.btn_test.clicked.connect(self._preview)
        buttons.addWidget(self.btn_test)
        buttons.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setStyleSheet(self.btn_test.styleSheet())
        self.btn_cancel.clicked.connect(self.reject)
        buttons.addWidget(self.btn_cancel)
        self.btn_ok = QPushButton("保存告警")
        self.btn_ok.setCursor(Qt.PointingHandCursor)
        self.btn_ok.setFont(font(12.5, 600))
        self.btn_ok.setStyleSheet(
            "QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;"
            "padding:0 20px;height:34px;} QPushButton:hover{background:#59DFFF;}")
        self.btn_ok.clicked.connect(self._accept)
        buttons.addWidget(self.btn_ok)
        outer.addLayout(buttons)

        self._fill_from_rule()
        i18n.apply_tree(self)
        self._loading = False

    def _name_edited(self, _text: str):
        self._name_auto = False

    def _fill_from_rule(self):
        rule = self._rule or {}
        if rule:
            self.cmb_field.setCurrentIndex(max(0, self.cmb_field.findData(rule.get("field"))))
            self._on_field_changed(initial=True)
            self.cmb_op.setCurrentIndex(max(0, self.cmb_op.findData(rule.get("op"))))
            f = custom_alerts.FIELD_BY_KEY.get(rule.get("field"))
            if f and f.kind == "state":
                idx = self.cmb_state.findText(str(rule.get("value") or ""))
                self.cmb_state.setCurrentIndex(max(0, idx))
            else:
                try:
                    self.spn_value.setValue(float(rule.get("value")))
                except (TypeError, ValueError):
                    pass
            self.ed_name.setText(str(rule.get("name") or ""))
            self.ed_text.setText(str(rule.get("text") or ""))
            self.spn_cooldown.setValue(int(rule.get("cooldown") or 15))
            self.chk_enabled.setChecked(bool(rule.get("enabled", True)))
            self._name_auto = False
        else:
            self._on_field_changed(initial=True)
            self._name_auto = True

    def _on_field_changed(self, *_args, initial: bool = False):
        key = self.cmb_field.currentData() or "shield_pct"
        f = custom_alerts.FIELD_BY_KEY.get(key)
        if f is None:
            return
        self.cmb_op.blockSignals(True)
        self.cmb_op.clear()
        for op, label in custom_alerts.ops_for(key):
            self.cmb_op.addItem(label, op)
        self.cmb_op.blockSignals(False)
        is_state = f.kind == "state"
        self.spn_value.setVisible(not is_state)
        self.cmb_state.setVisible(is_state)
        if is_state:
            self.cmb_state.blockSignals(True)
            self.cmb_state.clear()
            for opt in f.options:
                self.cmb_state.addItem(opt)
            self.cmb_state.blockSignals(False)
        else:
            self.spn_value.setDecimals(f.digits)
            self.spn_value.setSuffix(i18n.tr(f.unit))
            self.spn_value.setSingleStep(1.0 if f.digits == 0 else 0.1)
            if not self._rule and not initial:
                self.spn_value.setValue(50.0 if f.unit == "%" else 0.0)
        if self._name_auto and hasattr(self, "ed_name"):
            self.ed_name.setText(i18n.pick(f"{f.label}告警", f"{i18n.tr(f.label)} alert"))
        if hasattr(self, "ed_text") and self._rule is None and not self.ed_text.text().strip():
            self.ed_text.setPlaceholderText(i18n.pick(
                f"例如：{{name}}，当前 {{value}}{{unit}}，注意检查",
                "e.g. {name}, currently {value}{unit}, check now"))

    def _build_rule(self) -> dict | None:
        key = self.cmb_field.currentData() or ""
        f = custom_alerts.FIELD_BY_KEY.get(key)
        if f is None:
            return None
        name = self.ed_name.text().strip() or i18n.pick(f"{f.label}告警", f"{i18n.tr(f.label)} alert")
        op = self.cmb_op.currentData() or ("lt" if f.kind == "num" else "eq")
        value = self.cmb_state.currentText() if f.kind == "state" else float(self.spn_value.value())
        text = self.ed_text.text().strip()
        rule = {
            "id": (self._rule or {}).get("id") or "",
            "name": name, "field": key, "op": op, "value": value, "text": text,
            "cooldown": int(self.spn_cooldown.value()),
            "enabled": self.chk_enabled.isChecked(),
        }
        return rule

    def _preview(self):
        rule = self._build_rule()
        if rule is None:
            return
        if not rule["text"]:
            rule["text"] = i18n.pick("{name}，当前 {value}{unit}", "{name}, currently {value}{unit}")
        self.lb_status.setText(i18n.pick("正在试听（使用当前阈值作为示例值）…",
                                         "Previewing with the current threshold as the sample value…"))
        self.lb_status.setStyleSheet(f"color:{T.MUTED.name()};")
        try:
            if self._preview_callback is not None:
                self._preview_callback(custom_alerts.format_text(rule))
            self.lb_status.setText(i18n.pick("已发送试听；若没有声音，请检查上方音色来源和设置。",
                                             "Preview sent; if you hear nothing, check the voice source/settings above."))
            self.lb_status.setStyleSheet(f"color:{T.GREEN.name()};")
        except Exception as ex:  # noqa: BLE001
            self.lb_status.setText(i18n.pick(f"试听失败：{ex}", f"Preview failed: {ex}"))
            self.lb_status.setStyleSheet(f"color:{T.ORANGE.name()};")

    def _accept(self):
        rule = self._build_rule()
        if rule is None:
            return
        if not rule["text"]:
            self.lb_status.setText(i18n.pick("请填写播报文字，例如“{name}，当前 {value}{unit}”。",
                                             "Enter spoken text, for example '{name}, currently {value}{unit}'."))
            self.lb_status.setStyleSheet(f"color:{T.ORANGE.name()};")
            self.ed_text.setFocus()
            return
        clean = custom_alerts.sanitize_rules([rule])
        if not clean:
            self.lb_status.setText(i18n.pick("规则内容无效，请检查监测项目、条件和阈值。",
                                             "Invalid rule; check the field, condition and threshold."))
            self.lb_status.setStyleSheet(f"color:{T.ORANGE.name()};")
            return
        self.result_rule = clean[0]
        self.accept()
