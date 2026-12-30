# -*- coding: utf-8 -*-
"""自愿赞助入口与收款码窗口。

赞助完全自愿：本模块只显示用户提供的支付宝 / 微信收款码图片，不参与支付流程、
不联网、不校验、不改变任何功能可用性。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPainter, QPainterPath, QColor, QPixmap, QIcon
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy)

import i18n
import theme as T
from theme import BG0, BG2, BG3, LINE_HI, GOLD, PINK, GREEN, TEXT, MUTED, font

ASSETS = Path(__file__).resolve().parent / "assets" / "sponsor"

# 对话框内的文案（按用户给定内容保留，不添加额外收费/服务承诺）。
_HEADING_ZH = "支持本软件的后续开发"
_BODY_ZH = "本软件是完全免费。自愿赞助，仅用于后续开发,不赞助也能体验全部功能，"
_FOOT_ZH = "本软件完全免费"
_HEADING_EN = "Support the continued development of this software"
_BODY_EN = ("This software is completely free. Sponsorship is voluntary and used only for future "
            "development; all features remain available without sponsoring,")
_FOOT_EN = "This software is completely free"

_QR_ITEMS = (
    ("alipay_qr.png", "支付宝", "Alipay", QColor("#2A8CFF")),
    ("wechat_qr.png", "微信支付", "WeChat Pay", QColor("#1DBF73")),
)


def heart_pixmap(size: int = 20, color: QColor | None = None) -> QPixmap:
    """绘制矢量爱心，避免依赖系统 emoji 字体。"""
    size = max(12, int(size))
    col = QColor(color or PINK)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    s = size / 20.0
    path = QPainterPath()
    path.moveTo(10.0 * s, 17.2 * s)
    path.cubicTo(8.3 * s, 15.8 * s, 1.0 * s, 11.0 * s, 1.0 * s, 6.2 * s)
    path.cubicTo(1.0 * s, 3.3 * s, 3.2 * s, 1.2 * s, 6.0 * s, 1.2 * s)
    path.cubicTo(8.0 * s, 1.2 * s, 9.5 * s, 2.5 * s, 10.0 * s, 4.2 * s)
    path.cubicTo(10.5 * s, 2.5 * s, 12.0 * s, 1.2 * s, 14.0 * s, 1.2 * s)
    path.cubicTo(16.8 * s, 1.2 * s, 19.0 * s, 3.3 * s, 19.0 * s, 6.2 * s)
    path.cubicTo(19.0 * s, 11.0 * s, 11.7 * s, 15.8 * s, 10.0 * s, 17.2 * s)
    path.closeSubpath()
    p.fillPath(path, col)
    p.end()
    return pm


class SponsorButton(QPushButton):
    """人员记录卡底部的「❤ 自愿赞助」入口。"""

    def __init__(self, parent=None):
        super().__init__("自愿赞助", parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setIcon(QIcon(heart_pixmap(18, PINK)))
        self.setIconSize(QSize(17, 17))
        self.setFixedHeight(34)
        self.setMinimumWidth(150)
        self.setMaximumWidth(220)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.setToolTip("完全免费；自愿赞助仅用于支持后续开发。点击查看支付宝 / 微信支付收款码。")
        pc = QColor(PINK)
        hover = f"rgba({pc.red()},{pc.green()},{pc.blue()},0.12)"
        press = f"rgba({pc.red()},{pc.green()},{pc.blue()},0.20)"
        border = f"rgba({pc.red()},{pc.green()},{pc.blue()},0.40)"
        self.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid transparent;border-radius:8px;"
            f"color:{T.PINK.name()};padding:4px 10px 4px 8px;text-align:left;}}"
            f"QPushButton:hover{{background:{hover};border-color:{border};}}"
            f"QPushButton:pressed{{background:{press};border-color:{border};}}")


class SponsorDialog(QDialog):
    """自愿赞助说明 + 支付宝 / 微信收款码。全部内容为本地静态资源。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.pick("自愿赞助 · 星巡者·星枢", "Voluntary Support · StarHelm"))
        self.setModal(True)
        self.setStyleSheet(f"QDialog{{background:{BG0.name()};}}")

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 18)
        root.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addStretch(1)
        heart = QLabel()
        heart.setPixmap(heart_pixmap(30, PINK))
        heart.setFixedSize(32, 32)
        heart.setAlignment(Qt.AlignCenter)
        head.addWidget(heart)
        title = QLabel(i18n.pick("自愿赞助", "Voluntary Support"))
        title.setFont(font(20, 700))
        title.setStyleSheet(f"color:{T.TEXT.name()};")
        head.addWidget(title)
        head.addStretch(1)
        root.addLayout(head)

        heading = QLabel(i18n.pick(_HEADING_ZH, _HEADING_EN))
        heading.setFont(font(15, 600))
        heading.setAlignment(Qt.AlignCenter)
        heading.setStyleSheet(f"color:{GOLD.name()};")
        root.addWidget(heading)

        body = QLabel(i18n.pick(_BODY_ZH, _BODY_EN))
        body.setFont(font(12.5))
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignCenter)
        body.setStyleSheet(f"color:{TEXT.name()};")
        root.addWidget(body)

        cards = QHBoxLayout()
        cards.setSpacing(22)
        cards.setContentsMargins(0, 4, 0, 0)
        for filename, zh, en, color in _QR_ITEMS:
            col = QVBoxLayout()
            col.setSpacing(6)
            cap = QLabel(i18n.pick(zh, en))
            cap.setFont(font(14, 700))
            cap.setAlignment(Qt.AlignCenter)
            cap.setStyleSheet(f"color:{color.name()};")
            col.addWidget(cap)
            img = QLabel()
            img.setAlignment(Qt.AlignCenter)
            img.setAccessibleName(i18n.pick(f"{zh}收款码", f"{en} QR code"))
            pm = QPixmap(str(ASSETS / filename))
            if pm.isNull():
                img.setText(i18n.pick("收款码图片缺失", "QR image missing"))
                img.setFixedSize(300, 300)
                img.setStyleSheet(f"color:{MUTED.name()};border:1px solid {LINE_HI.name()};")
            else:
                pm = pm.scaledToWidth(300, Qt.SmoothTransformation)
                img.setPixmap(pm)
                img.setFixedSize(pm.size())
            col.addWidget(img, 0, Qt.AlignHCenter)
            cards.addLayout(col)
        root.addLayout(cards)

        foot = QLabel(i18n.pick(_FOOT_ZH, _FOOT_EN))
        foot.setFont(font(13.5, 700))
        foot.setAlignment(Qt.AlignCenter)
        foot.setStyleSheet(f"color:{GREEN.name()};")
        root.addWidget(foot)

        close = QPushButton(i18n.pick("关闭", "Close"))
        close.setCursor(Qt.PointingHandCursor)
        close.setFixedHeight(38)
        close.setMinimumWidth(140)
        close.setFont(font(12.5, 600))
        close.setStyleSheet(
            f"QPushButton{{background:{BG2.name()};color:{TEXT.name()};"
            f"border:1px solid {LINE_HI.name()};border-radius:8px;padding:0 26px;}}"
            f"QPushButton:hover{{background:{BG3.name()};}}")
        close.clicked.connect(self.accept)
        root.addWidget(close, 0, Qt.AlignHCenter)

        self.setMinimumWidth(720)
        self.adjustSize()
        # 720p 环境下也不超过可用高度；图像按 300px 宽显示，二维码保持可扫码尺寸。
        self.setFixedSize(720, max(560, self.sizeHint().height()))
