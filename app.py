#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""星枢 · 星际公民实时遥测驾驶舱（纯 Qt 自绘桌面端）。

数据源：星际公民客户端本机遥测服务 gRPC 127.0.0.1:2942（SDK 5.0，sc.game.telemetry.v1）。
设计原则：未检测到真实遥测数据前保持待机窗口，不臆造任何数值；一旦收到含载具/角色数据的
真实帧，立即切换到对应页面。
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

_BASE = Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    # 打包后 gen/ 位于 _internal/gen
    pass

from PySide6.QtCore import Qt, QObject, Signal, QTimer, QSize, QRectF, QPointF, QUrl
from PySide6.QtGui import (QIcon, QPixmap, QPainter, QColor, QPen, QBrush, QFont, QLinearGradient,
                           QFontMetricsF, QDesktopServices)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QStackedWidget, QPushButton, QLabel, QSystemTrayIcon, QMenu,
                               QMessageBox, QProgressDialog)

sys.path.insert(0, str(_BASE))
import core  # noqa: E402
import theme as T  # noqa: E402
import i18n  # noqa: E402
import localization  # noqa: E402
from theme import (BG0, BG0_D, BG1, BG2, BG3, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED,
                   TEXT, MUTED, DIM, alpha, font)  # noqa: E402
import log  # noqa: E402
import voice  # noqa: E402
import voice_commands  # noqa: E402
import ship_actions  # noqa: E402
import updater  # noqa: E402
import alert_engine  # noqa: E402
import custom_alerts  # noqa: E402
from pages import ShipPage  # noqa: E402
from quantum_page import QuantumPage  # noqa: E402
from fire_page import FireControlPage  # noqa: E402
from second_screen import SecondScreenServer  # noqa: E402
from pages2 import (CharacterPage, SystemsPage, StarmapPage, EmotesPage, SettingsPage,
                    StandbyContent, ScanPage)  # noqa: E402
from voice_page import VoicePage  # noqa: E402
from overlay import OverlayWindow, OverlayPage  # noqa: E402
from ship_buttons_page import ShipButtonsPage  # noqa: E402
from sponsor import SponsorButton  # noqa: E402

CONFIG_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StarHelm" / "config.json"
NO_DATA_TIMEOUT = 4.0        # 超过该秒数没有新帧 → 回到待机窗口
MAX_CONN_LOST_ALERTS = 2     # 每次启动程序最多播报两次「遥测连接断开」（避免游戏启动期间反复刷语音）


def load_config() -> dict:
    try:
        if CONFIG_PATH.is_file():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return {}


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 舰影加载
# ---------------------------------------------------------------------------
class HoloLoader:
    def __init__(self, base: Path):
        self.base = base
        self._cache = {}

    def get(self, class_name: str):
        if not class_name:
            return None
        # 延迟导入 core.ship_holo_image（依赖 ROOT/assets）
        rel = core.ship_holo_image(class_name)
        if not rel:
            return None
        if rel in self._cache:
            return self._cache[rel]
        path = self.base / "assets" / rel
        pm = QPixmap(str(path)) if path.is_file() else None
        if pm is not None and pm.isNull():
            pm = None
        self._cache[rel] = pm
        return pm


# ---------------------------------------------------------------------------
# 左侧导航按钮
# ---------------------------------------------------------------------------
NAV_ITEMS = [
    ("systems", "系统"),
    ("ship", "飞船"),
    ("character", "人物"),
    ("starmap", "星图"),
    ("scan", "扫描"),
    ("emotes", "表情"),
    ("voice", "语音"),
    ("overlay", "悬浮窗"),
    ("ship_buttons", "飞船按钮"),
    ("settings", "设置"),
]


class NavButton(QPushButton):
    def __init__(self, label: str, parent=None):
        super().__init__(label, parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(46)
        self.setFont(font(15.0, 500))
        self.setStyleSheet(
            "QPushButton{border:none;border-left:3px solid transparent;background:transparent;color:#7C99A8;text-align:left;padding-left:22px;}"
            "QPushButton:hover{color:#DCEBF2;background:rgba(27,155,181,22);}"
            "QPushButton:checked{color:#59DFFF;border-left:3px solid #59DFFF;background:rgba(27,155,181,40);}")


class Sidebar(QWidget):
    sponsor_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(176)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 12)
        lay.setSpacing(2)
        head = QWidget()
        head.setFixedHeight(86)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 16, 10, 8)
        hl.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(40, 40)
        logo.setAlignment(Qt.AlignCenter)
        icon_path = _BASE / "assets" / "app_icon.png"
        if icon_path.is_file():
            pm = QPixmap(str(icon_path)).scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo.setPixmap(pm)
        else:
            logo.setText("枢")
            logo.setStyleSheet("background:rgba(240,194,75,40);border:1.5px solid #F0C24B;border-radius:20px;"
                               "color:#F0C24B;font-size:19px;font-weight:700;")
        tl = QVBoxLayout()
        tl.setSpacing(0)
        nm = QLabel(T.APP_NAME)
        nm.setStyleSheet("color:#DCEBF2;font-size:17px;font-weight:700;letter-spacing:1px;")
        sb = QLabel("实时遥测驾驶舱")
        sb.setWordWrap(True)
        sb.setToolTip(T.APP_SUB)
        sb.setStyleSheet("color:#7C99A8;font-size:11px;")
        tl.addWidget(nm)
        tl.addWidget(sb)
        hl.addWidget(logo)
        hl.addLayout(tl)
        hl.addStretch(1)
        lay.addWidget(head)
        self.buttons = {}
        for key, label in NAV_ITEMS:
            b = NavButton(label)
            self.buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        self.link = QLabel("")
        self.link.setStyleSheet("color:#4D6B7A;font-size:11px;padding:0 16px;")
        self.link.setWordWrap(True)
        lay.addWidget(self.link)
        # 常驻的自愿赞助入口（所有页面可见；用户在图二左下蓝框处要求）。
        self.btn_sponsor = SponsorButton()
        self.btn_sponsor.setFixedWidth(150)
        self.btn_sponsor.clicked.connect(self.sponsor_clicked.emit)
        sponsor_row = QHBoxLayout()
        sponsor_row.setContentsMargins(12, 2, 12, 4)
        sponsor_row.addWidget(self.btn_sponsor)
        lay.addLayout(sponsor_row)
        ver = QLabel(f"v{T.VERSION} · 非官方社区工具")
        ver.setWordWrap(True)
        ver.setStyleSheet("color:#3D5A69;font-size:10.5px;padding:0 16px;")
        lay.addWidget(ver)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), T.BG0_D)
        p.setPen(QPen(LINE, 1))
        p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
        p.end()


class TopBar(QWidget):
    """顶栏：页面标题 + 连接状态 + 帧率 + 玩家/载具。"""

    voice_toggled = Signal(bool)
    back_to_wait = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(58)
        self._title = "飞行仪表盘"
        self._conn = False
        self._err = ""
        self._fps = 0.0
        self._frame = None
        self._voice_on = bool(voice.is_enabled())
        self._offline = False
        self.btn_voice = QPushButton(self)
        self.btn_voice.setCheckable(True)
        self.btn_voice.setCursor(Qt.PointingHandCursor)
        self.btn_voice.setFocusPolicy(Qt.TabFocus)
        self.btn_voice.setFixedHeight(28)
        self.btn_voice.clicked.connect(self._on_voice_clicked)
        self.set_voice_enabled(self._voice_on)
        # 仅在“无遥测离线页面”模式出现，用来回到等待遥测窗口。
        self.btn_wait = QPushButton("等待窗口", self)
        self.btn_wait.setCursor(Qt.PointingHandCursor)
        self.btn_wait.setFocusPolicy(Qt.TabFocus)
        self.btn_wait.setFixedSize(112, 28)
        self.btn_wait.setFont(font(11.5, 600))
        self.btn_wait.setToolTip("返回等待遥测窗口，不需要关闭游戏")
        self.btn_wait.setStyleSheet(
            f"QPushButton{{background:transparent;border:1px solid {LINE_HI.name()};"
            f"border-radius:14px;color:{MUTED.name()};padding:0 8px;}}"
            f"QPushButton:hover{{border-color:{CYAN_B.name()};color:{TEXT.name()};}}")
        self.btn_wait.clicked.connect(self.back_to_wait.emit)
        self.btn_wait.setVisible(False)

    def set_offline(self, on: bool):
        """显示/隐藏“等待窗口”按钮；只有离线页面模式为 True。"""
        on = bool(on)
        if on != self._offline:
            self._offline = on
            self.btn_wait.setVisible(on)
            self.update()

    def _on_voice_clicked(self, checked: bool):
        self.set_voice_enabled(checked)
        self.voice_toggled.emit(bool(checked))

    def set_voice_enabled(self, on: bool):
        """同步快捷开关的外观与状态（配置保存由主窗口负责）。"""
        self._voice_on = bool(on)
        self.btn_voice.blockSignals(True)
        self.btn_voice.setChecked(self._voice_on)
        self.btn_voice.blockSignals(False)
        text = i18n.tr("语音 开" if self._voice_on else "语音 关")
        tip = i18n.tr("语音提示已开启，点击关闭" if self._voice_on
                      else "语音提示已关闭，点击开启")
        self.btn_voice.setText(text)
        self.btn_voice.setToolTip(tip)
        self.btn_voice.setAccessibleName(i18n.tr("语音提示"))
        f = font(12.0, 600)
        self.btn_voice.setFont(f)
        # 按钮宽度随中英文实际字宽变化，顶栏在 paintEvent 中为它留出位置。
        self.btn_voice.setFixedWidth(
            max(76, int(QFontMetricsF(f).horizontalAdvance(text) + 26.0)))
        if self._voice_on:
            bg = f"rgba({CYAN_B.red()},{CYAN_B.green()},{CYAN_B.blue()},46)"
            border, fg = CYAN_B.name(), TEXT.name()
        else:
            bg, border, fg = "transparent", LINE_HI.name(), MUTED.name()
        self.btn_voice.setStyleSheet(
            f"QPushButton{{background:{bg};border:1px solid {border};border-radius:14px;"
            f"color:{fg};padding:0 8px;}}"
            f"QPushButton:hover{{border-color:{CYAN_B.name()};color:{TEXT.name()};}}"
            f"QPushButton:focus{{border-color:{CYAN_B.name()};}}")
        self.update()

    def set_page(self, title: str):
        self._title = title
        self.update()

    def set_status(self, connected: bool, err: str):
        self._conn, self._err = connected, err
        self.update()

    def set_frame(self, d, fps: float):
        self._frame, self._fps = d, fps
        # 名称栏空间不足时会被省略；完整玩家名始终可在悬停提示里看到。
        try:
            self.setToolTip((((d or {}).get("actor") or {}).get("state") or {}).get("player_name") or "")
        except Exception:
            pass
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w = self.width()
        p.fillRect(self.rect(), T.BG0_D)
        p.setPen(QPen(LINE, 1))
        p.drawLine(0, self.height() - 1, w, self.height() - 1)
        # 标题
        draw_title = T.draw_text
        draw_title(p, QRectF(24, 0, 300, self.height()), self._title, font(18.5, 700), TEXT)
        left_limit = 24.0 + T.text_w(font(18.5, 700), self._title) + 24.0

        # ---- 右侧信息：从右向左按实测宽度排版 ----
        a = (self._frame or {}).get("actor") or {}
        ast = a.get("state") or {}
        pname = ast.get("player_name") or ""
        uec = ast.get("uec")
        f_status = font(12.5, 500)
        money = f"{T.fmt_int(uec)} aUEC" if uec is not None else ""
        # 明确标注这是遥测帧率，避免被误认为游戏渲染/服务器 FPS。
        fps_text = (f"{i18n.tr('遥测')} {self._fps:.0f} {i18n.tr('帧/秒')}"
                    if self._fps > 0 else "")
        conn_text = "遥测已连接" if self._conn else ("等待遥测服务" if not self._err else "未连接")
        conn_col = T.GREEN if self._conn else (T.ORANGE if self._err else T.CYAN_B)
        conn_w = 18.0 + T.text_w(f_status, conn_text)
        fps_w = T.text_w(f_status, fps_text) if fps_text else 0.0
        voice_w = float(self.btn_voice.width())
        voice_gap = 16.0
        wait_w = float(self.btn_wait.width()) if self._offline else 0.0
        wait_gap = 10.0 if self._offline else 0.0
        status_w = conn_w + voice_w + voice_gap + wait_w + wait_gap + (24.0 + fps_w if fps_text else 0.0)

        # 玩家名与 aUEC 是两个独立右对齐栏：中间固定留 16px + 竖线 + 16px。
        # 金额栏预留在最右侧（按 999,999,999,999 aUEC 约 130px 固定槽位右对齐），
        # 因此等待遥测服务/帧率/玩家名整体左移让出余量；超过槽位仍按实测字宽向左扩展，
        # 永不截断或省略金额。空间不足时先收起帧率，再省略超长玩家名，最后才缩字号。
        f_n, f_m = font(13.5, 600), font(13.5, 700, digit=True)
        mw = T.text_w(f_m, money) if money else 0.0
        reserve_text = "999,999,999,999 aUEC"
        reserve_w = T.text_w(f_m, reserve_text)
        slot_w = max(mw, reserve_w) if money else 0.0
        nw = T.text_w(f_n, pname) if pname else 0.0
        div_w = 32.0 if (pname and money) else 0.0

        def _name_room(s_width):
            room = w - 20.0 - s_width - div_w - left_limit - status_w
            if fps_text:
                room -= 28.0
            return room

        show_fps = bool(fps_text)
        if pname and _name_room(slot_w) < min(nw, 72.0) and show_fps:
            show_fps = False
            status_w = conn_w + voice_w + voice_gap + wait_w + wait_gap
        # 极端情况下（超长金额 + 最小窗口）缩小金额字号，始终保证完整显示和玩家名空间。
        if money:
            sz = 13.5
            while pname and _name_room(slot_w) < 60.0 and sz > 10.5:
                sz -= 0.5
                f_m = font(sz, 700, digit=True)
                mw = T.text_w(f_m, money)
                slot_w = max(mw, T.text_w(f_m, reserve_text))
            mw = max(mw, 0.0)

        cur = w - 20.0
        if money:
            # 金额在预留槽内右对齐；槽位多出的宽度就是给未来大额 aUEC 的余量。
            draw_title(p, QRectF(cur - mw, 0, mw + 2, self.height()), money, f_m, GOLD,
                       elide=False)
            cur -= slot_w
        if pname and money:
            cur -= 16.0
            p.setPen(QPen(T.alpha(LINE_HI, 210), 1.0))
            p.drawLine(QPointF(cur, self.height() / 2 - 10), QPointF(cur, self.height() / 2 + 10))
            cur -= 16.0
        if pname:
            room = cur - left_limit - status_w - (28.0 if show_fps else 0.0)
            text = pname
            tw = nw
            if tw > max(24.0, room):
                text = QFontMetricsF(f_n).elidedText(pname, Qt.ElideRight, int(max(24.0, room)))
                tw = T.text_w(f_n, text)
            draw_title(p, QRectF(cur - tw, 0, tw + 2, self.height()), text, f_n, TEXT, elide=False)
            cur -= tw
        if show_fps:
            cur -= 28.0
            draw_title(p, QRectF(cur - fps_w, 0, fps_w, self.height()), fps_text, f_status, MUTED,
                       elide=False)
            cur -= fps_w
        cur -= 24.0
        conn_left = cur - conn_w
        p.setPen(Qt.NoPen)
        p.setBrush(conn_col)
        p.drawEllipse(QRectF(conn_left, self.height() / 2 - 4.5, 9, 9))
        draw_title(p, QRectF(conn_left + 18.0, 0, conn_w - 18.0 + 2, self.height()), conn_text,
                   f_status, conn_col, elide=False)
        # 语音快捷开关紧贴连接状态左侧；宽度已计入 status_w，不覆盖连接文字或玩家名。
        vx = int(round(conn_left - voice_gap - voice_w))
        vy = int(round((self.height() - self.btn_voice.height()) / 2.0))
        if self.btn_voice.x() != vx or self.btn_voice.y() != vy:
            self.btn_voice.move(vx, vy)
        wx = int(round(vx - wait_gap - wait_w))
        wy = int(round((self.height() - self.btn_wait.height()) / 2.0))
        if self.btn_wait.x() != wx or self.btn_wait.y() != wy:
            self.btn_wait.move(wx, wy)
        p.end()


# ---------------------------------------------------------------------------
# 主事件中继
# ---------------------------------------------------------------------------
class FrameRelay(QObject):
    frame = Signal(object)
    status = Signal(object)
    actions = Signal(object)
    action_result = Signal(object)


class UpdateBridge(QObject):
    checked = Signal(object, str, bool)
    progress = Signal(int)
    download_done = Signal(object)


class Cockpit(QWidget):
    """驾驶舱主界面（左侧导航 + 顶栏 + 页面栈）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.topbar = TopBar()
        right.addWidget(self.topbar)
        self.stack = QStackedWidget()
        self.stack.setObjectName("starhelmStack")
        self.stack.setStyleSheet("#starhelmStack{background:#07131D;}")
        right.addWidget(self.stack, 1)
        root.addLayout(right, 1)

        self.holo = HoloLoader(_BASE)
        self.pages = {}
        self.pages["ship"] = ShipPage()
        self.pages["quantum"] = QuantumPage()
        self.pages["fire"] = FireControlPage()
        self.pages["systems"] = SystemsPage()
        self.pages["character"] = CharacterPage()
        self.pages["starmap"] = StarmapPage()
        self.pages["scan"] = ScanPage()
        self.pages["emotes"] = EmotesPage(core.EMOTE_ACTIONS, core.EMOTE_ZH)
        self.pages["voice"] = VoicePage()
        self.pages["overlay"] = OverlayPage()
        self.pages["ship_buttons"] = ShipButtonsPage()
        self.pages["settings"] = SettingsPage(T.VERSION)
        for k, w in self.pages.items():
            self.stack.addWidget(w)
        for k, b in self.sidebar.buttons.items():
            b.clicked.connect(lambda _=False, kk=k: self.show_page(kk))
        self._current = None
        self.show_page("systems")   # 连上遥测后的第一页＝系统
        self._last_frame = None
        self._last_fps = 0.0
        self._last_status = {}
        self._last_seq = None

    def show_page(self, key: str):
        if key not in self.pages:
            return
        for k, b in self.sidebar.buttons.items():
            b.setChecked(k == key)
        self.stack.setCurrentWidget(self.pages[key])
        label = dict(NAV_ITEMS).get(key) or {"quantum": "量子跃迁", "fire": "火控"}.get(key, "")
        self.topbar.set_page(label)
        self._current = key

    def apply_frame(self, d: dict, fps: float, last_age: float = 0.0):
        self._last_frame = d
        self._last_fps = fps
        self._last_seq = (d.get("header") or {}).get("seq")
        self._last_age = last_age
        v = d.get("vehicle") or {}
        a = d.get("actor") or {}
        holo = self.holo.get(v.get("class_name") or "") if v else None
        self.pages["ship"].arcs.set_ship(holo)
        self.pages["quantum"].set_holo(holo)
        self.pages["ship"].update_frame(d)
        self.pages["quantum"].update_frame(d)
        self.pages["fire"].update_frame(d)
        self.pages["character"].update_frame(d)
        self.pages["starmap"].update_frame(d)
        self.pages["scan"].update_frame(d)
        self.pages["systems"].update_frame(d, self._last_status, fps, self._last_seq, last_age)
        self.topbar.set_frame(d, fps)

    def apply_status(self, st: dict, fps: float):
        self._last_status = st
        try:
            self.ss_server.update_frame(self._last_frame, st, fps)
        except Exception:
            pass
        self.topbar.set_status(bool(st.get("connected")), st.get("error") or "")
        d = self._last_frame or {}
        self.pages["systems"].update_frame(d, st, fps, self._last_seq,
                                           getattr(self, "_last_age", None))


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------
def _release_notes_brief(notes: str, max_items: int = 4, max_len: int = 460,
                         item_chars: int = 96) -> str:
    """把 GitHub Release 的 Markdown 正文压成几行纯文本摘要，用于更新提示弹窗。

    只保留要点条目，去掉标题符号、代码块、表格、链接语法与多余空行；
    完整说明仍通过「打开发布页」查看，避免弹窗显示整页原始 Markdown。
    """
    import re

    text = str(notes or "")
    if not text.strip():
        return ""
    text = re.sub(r"```.*?```", "", text, flags=re.S)

    def _clean(raw: str) -> str:
        s = raw.strip()
        s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
        s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
        s = s.replace("**", "").replace("__", "").replace("`", "")
        s = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "• ", s)
        return re.sub(r"\s+", " ", s).strip()

    # 优先只取「本版改动 / 修复内容」章节里的要点，避免抓到下载表格和 SHA-256 清单。
    blocks = re.split(r"(?m)^##\s+", text)
    chosen = []
    for blk in blocks[1:]:
        title = blk.splitlines()[0].strip() if blk.splitlines() else ""
        if re.search(r"(改动|更新|修复|Changed|Fixed|What.?s new|Highlights)", title) and \
                not re.search(r"(下载|验证|限制|已知|Download|Verif|Limit|Known)", title):
            chosen = [ln for ln in blk.splitlines()[1:] if ln.strip().startswith(("-", "*"))]
            if chosen:
                break
    if not chosen:
        chosen = [ln for ln in text.splitlines() if ln.strip().startswith(("-", "*"))]
    picked = []
    for raw in chosen:
        s = _clean(raw)
        if not s.startswith("• ") or len(s) < 4:
            continue
        if re.search(r"[0-9a-fA-F]{32,}", s) or "SHA-256" in s or "payload.zip" in s:
            continue
        if len(s) > item_chars:
            s = s[:item_chars].rstrip("，。；;,. ") + "…"
        picked.append(s)
        if len(picked) >= max_items:
            break
    out = "\n".join(picked)
    if len(chosen) > len(picked) and picked:
        out += "\n…"
    if len(out) > max_len:
        out = out[:max_len].rstrip() + "…"
    return out


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        _lang = self.cfg.get("language") or i18n.system_default_language()
        i18n.set_language(_lang if _lang in i18n.LANGUAGES else "zh")
        # 提前读入官方汉化与舰载武器目录，实时帧到达时只做查表，不扫描 11 MB 文本。
        localization.preload()
        self.setWindowTitle(f"{T.APP_NAME} · {T.APP_SUB}")
        self.setWindowIcon(QIcon(str(_BASE / "assets" / "app_icon.png")))
        self.resize(600, 410)   # 启动先显示待机小窗（含右侧副屏二维码）；连上遥测进入驾驶舱时再切 1440×900
        self.setStyleSheet("QMainWindow{background:#07131D;}")

        self._alerts = alert_engine.AlertEngine(self.cfg.get("voice_texts") or {})
        self._custom_alerts = custom_alerts.CustomAlertEngine(self.cfg.get("custom_alerts") or [])
        self._voice_cmd_sig = None
        self._voice_lookup = {}
        self._voice_cmd_cfg = voice_commands.check_config(self.cfg)[0]
        self.voice_recognizer = voice_commands.VoiceRecognizer(self)
        self.voice_recognizer.phrase.connect(self._on_voice_phrase)
        self.voice_recognizer.status.connect(self._on_voice_status)
        self._apply_prefs()
        self._prev_conn = False
        self._conn_lost_alerts = 0
        self.telemetry = core.TelemetryCore(host="127.0.0.1", port=2942)
        self._frame_times = []
        self._last_frame = None
        self._last_frame_ts = 0.0
        self._last_status = {"connected": False, "error": "", "passphrase_source": ""}
        self._has_data = False
        self._data_live = False
        self._offline_pages = False
        self._scene_vehicle = None
        self._qt_active = False
        self._qt_return_page = None
        self._qt_prev_code = 0
        self._qt_interrupting = False

        # 页面栈：0 = 待机窗口（原有窗口），1 = 驾驶舱
        self.root = QWidget()
        self.root.setObjectName("starhelmRoot")
        self.root.setStyleSheet("#starhelmRoot{background:#07131D;}")
        rl = QVBoxLayout(self.root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)
        self.stack = QStackedWidget()
        self.standby = StandbyContent()
        self.standby.reconnect.connect(self.force_reconnect)
        self.standby.open_page.connect(self._show_offline_pages)
        self.cockpit = Cockpit()
        self.cockpit.pages["quantum"].finished.connect(self._qt_scene_done)
        self._station_active = False
        self._station_return = None
        # 副屏连接：本机 HTTP 只读服务 + 二维码（等待遥测窗口展示）
        self.ss_server = SecondScreenServer()
        self.standby.set_second_screen(self.ss_server.url() if self.ss_server.running else "")
        self.stack.addWidget(self.standby)
        self.stack.addWidget(self.cockpit)
        rl.addWidget(self.stack)
        self.setCentralWidget(self.root)
        self.stack.setCurrentIndex(0)
        self.setMinimumSize(600, 410)
        # 不在待机态锁定最大尺寸：窗口首次显示时若最大尺寸=最小尺寸，Windows 会去掉
        # WS_MAXIMIZEBOX，之后恢复遥测进入驾驶舱也再也无法点最大化（实测按钮变灰）。
        self.setWindowTitle(f"{T.APP_NAME} · 等待遥测数据")

        # 独立的置顶、鼠标穿透遥测悬浮窗；显示内容完全由「悬浮窗」页控制。
        self.overlay = OverlayWindow()
        self.overlay.apply_config(self.cfg)
        self.cockpit.pages["overlay"].load(self.cfg)
        self.cockpit.pages["overlay"].changed.connect(self._on_overlay_changed)
        self.cockpit.pages["overlay"].drag_requested.connect(self._on_overlay_drag_requested)
        self.overlay.position_changed.connect(self._on_overlay_position_changed)
        self.overlay.drag_mode_changed.connect(self._on_overlay_drag_mode_changed)
        self.cockpit.pages["ship_buttons"].load(self.cfg)
        self.cockpit.pages["ship_buttons"].changed.connect(self._on_ship_buttons_changed)
        self.cockpit.pages["ship"].set_visible_buttons(
            self.cfg["ship_buttons"] if "ship_buttons" in self.cfg else None)
        self.cockpit.pages["settings"].load(self.cfg)
        self.cockpit.pages["settings"].reconnect.connect(self._on_reconnect)
        self.cockpit.pages["settings"].appearance.connect(self._on_appearance_changed)
        self.cockpit.pages["settings"].language.connect(self._on_language_changed)
        self._update_bridge = UpdateBridge(self)
        self._update_info = None
        self._update_check_thread = None
        self._update_download_thread = None
        self._update_cancel = None
        self._update_progress_dialog = None
        self._update_bridge.checked.connect(self._on_update_checked)
        self._update_bridge.progress.connect(self._on_update_progress)
        self._update_bridge.download_done.connect(self._on_update_download_done)
        self.cockpit.pages["settings"].check_update.connect(
            lambda: self._check_updates(manual=True))
        self.cockpit.pages["settings"].open_release.connect(self._open_update_release)
        self.cockpit.pages["voice"].load(self.cfg)
        self.cockpit.pages["voice"].changed.connect(self._on_voice_changed)
        self._apply_voice_command_prefs(force=True)
        self.cockpit.topbar.voice_toggled.connect(self._on_topbar_voice_toggled)
        self.cockpit.topbar.back_to_wait.connect(self._show_standby)
        self.cockpit.sidebar.sponsor_clicked.connect(self._open_sponsor)
        self.cockpit.pages["emotes"].emote.connect(self._on_emote)
        self.cockpit.pages["scan"].action.connect(self._on_scan_action)
        self.cockpit.pages["ship"].action.connect(self._on_ship_action)
        self._apply_prefs()
        # 构造时直接传入文字的 QLabel/QPushButton/QCheckBox 不走 setText 钩子，这里补一次源文案登记与翻译。
        i18n.apply_tree(self)

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(250)
        self._tick_timer.timeout.connect(self._on_tick)
        self._tick_timer.start()

        self._start_telemetry()

        # 托盘
        self._tray = QSystemTrayIcon(QIcon(str(_BASE / "assets" / "app_icon.png")), self)
        self._tray.setToolTip(T.APP_NAME)
        menu = QMenu()
        self._tray_open_action = menu.addAction(i18n.tr("打开主窗口"), self._bring_front)
        self._tray_quit_action = menu.addAction(i18n.tr("退出"), self.close)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(lambda r: self._bring_front() if r == QSystemTrayIcon.Trigger else None)
        self._tray.show()

        QTimer.singleShot(3500, self._auto_check_updates)

    # -- 遥测线程 -----------------------------------------------------------
    def _start_telemetry(self):
        cfg = self.cfg or {}
        self.telemetry.reconfigure(host=cfg.get("host") or "127.0.0.1",
                                   port=int(cfg.get("port") or 2942),
                                   passphrase=cfg.get("passphrase") or "",
                                   attributes_path=cfg.get("attributes_path") or "")
        self.relay = FrameRelay()
        self.telemetry.on_frame = lambda d: self.relay.frame.emit(d)
        self.telemetry.on_status = lambda s: self.relay.status.emit(s)
        self.relay.frame.connect(self._on_frame)
        self.relay.status.connect(self._on_status)
        self.relay.actions.connect(self._on_actions)
        self.relay.action_result.connect(self._on_emote_result)
        self.telemetry.on_actions = lambda acts: self.relay.actions.emit(list(acts))
        self.telemetry.start()

    def force_reconnect(self):
        self._has_data = False
        self._data_live = False
        self._last_frame = None
        self._frame_times = []
        self.cockpit.pages["ship"].update_frame(None)
        self.cockpit.pages["character"].update_frame(None)
        self.cockpit.pages["starmap"].update_frame(None)
        self.cockpit.pages["scan"].update_frame(None)
        self.cockpit.pages["ship"].set_actions(None)
        self._show_standby()
        if not self.telemetry.is_alive():
            self.telemetry.start()

    def _apply_prefs(self):
        """按配置应用主题/强调色/语音，并刷新硬编码 QSS 的外壳与导航。"""
        T.apply_theme(self.cfg.get("theme") or "深青", self.cfg.get("accent") or None)
        self._apply_voice_prefs()
        bg = T.BG0.name()
        self.setStyleSheet(f"QMainWindow{{background:{bg};}}")
        if hasattr(self, "root"):
            self.root.setStyleSheet(f"#starhelmRoot{{background:{bg};}}")
        if hasattr(self, "cockpit"):
            self.cockpit.stack.setStyleSheet(f"#starhelmStack{{background:{bg};}}")
            for b in self.cockpit.sidebar.buttons.values():
                b.setStyleSheet(
                    f"QPushButton{{border:none;border-left:3px solid transparent;"
                    f"background:transparent;color:{T.DIM.name()};text-align:left;padding-left:22px;}}"
                    f"QPushButton:hover{{color:{T.TEXT.name()};"
                    f"background:rgba({T.CYAN.red()},{T.CYAN.green()},{T.CYAN.blue()},22);}}"
                    f"QPushButton:checked{{color:{T.CYAN_B.name()};"
                    f"border-left:3px solid {T.CYAN_B.name()};"
                    f"background:rgba({T.CYAN.red()},{T.CYAN.green()},{T.CYAN.blue()},40);}}")
        if hasattr(self, "overlay"):
            try:
                self.overlay.update()
            except Exception:
                pass
            self._sync_overlay_status()

    def _apply_voice_prefs(self):
        self.cfg.setdefault("voice", True)
        on = bool(self.cfg.get("voice", True))
        voice.set_enabled(on)
        voice.configure({
            "backend": self.cfg.get("voice_backend") or "sapi",
            "voice": self.cfg.get("voice_name") or "",
            "rate": self.cfg.get("voice_rate", 1),
            "pitch": self.cfg.get("voice_pitch", 0),
            "volume": self.cfg.get("voice_volume", 100),
            "command": self.cfg.get("voice_command") or "",
        })
        self._alerts.set_texts(self.cfg.get("voice_texts") or {})
        self._custom_alerts.set_rules(self.cfg.get("custom_alerts") or [])
        if hasattr(self, "cockpit"):
            try:
                self.cockpit.topbar.set_voice_enabled(on)
            except Exception:
                pass
            try:
                self.cockpit.pages["voice"].set_voice_enabled(on)
            except Exception:
                pass

    # -- 离线语音指令 -------------------------------------------------------
    def _voice_command_status(self, text: str, ok: bool = True):
        try:
            page = self.cockpit.pages.get("voice")
            if page is not None:
                page.set_command_status(text, ok)
        except Exception:
            pass

    def _apply_voice_command_prefs(self, force: bool = False):
        """Apply recognition mode/wake/aliases; restart only when they changed."""
        cfg, errors = voice_commands.check_config(self.cfg)
        self._voice_cmd_cfg = cfg
        self._voice_lookup = voice_commands.lookup_for_aliases(cfg["aliases"])
        if errors:
            self._voice_cmd_sig = None
            self.voice_recognizer.stop()
            self._voice_command_status(errors[0], False)
            return
        aliases_sig = tuple(sorted((k, tuple(v)) for k, v in cfg["aliases"].items()))
        sig = (cfg["cmd_mode"], cfg["cmd_trigger"], cfg["cmd_wake"],
               cfg["cmd_threshold"], aliases_sig, i18n.get_language())
        if not force and sig == self._voice_cmd_sig:
            return
        self._voice_cmd_sig = sig
        if cfg["cmd_mode"] == "off":
            self.voice_recognizer.stop()
            self._voice_command_status(i18n.tr("语音指令已关闭"), True)
            return
        words = voice_commands.grammar_phrases(self._voice_lookup, cfg["cmd_trigger"], cfg["cmd_wake"])
        if not words:
            self.voice_recognizer.stop()
            self._voice_command_status(i18n.tr("没有可用的语音指令"), False)
            return
        self._voice_command_status(i18n.tr("正在启动离线语音识别…"), True)
        self.voice_recognizer.start(words)

    def _on_voice_status(self, text: str, ok: bool):
        self._voice_command_status(text, ok)

    def _on_voice_phrase(self, heard: str, score: float):
        cfg = self._voice_cmd_cfg or {}
        if cfg.get("cmd_mode") == "off":
            return
        try:
            conf = float(score) * 100.0
        except (TypeError, ValueError):
            conf = 0.0
        threshold = int(cfg.get("cmd_threshold") or voice_commands.DEFAULT_THRESHOLD)
        if conf < threshold:
            self._voice_command_status(i18n.pick(
                f"听到“{heard}”，置信度 {conf:.0f}% 低于门槛 {threshold}%，未执行",
                f"Heard '{heard}' at {conf:.0f}%, below the {threshold}% threshold; not executed"), False)
            return
        key = voice_commands.match_heard(
            heard, self._voice_lookup, cfg.get("cmd_trigger") or "wake",
            cfg.get("cmd_wake") or voice_commands.DEFAULT_WAKE)
        if not key:
            self._voice_command_status(i18n.pick(
                f"听到“{heard}”，未匹配到完整口令（未执行）",
                f"Heard '{heard}', no complete command matched (not executed)"), False)
            return
        cmd = voice_commands.COMMAND_BY_KEY.get(key)
        if cmd is None:
            return
        label = i18n.tr(cmd.label)
        if cmd.kind == "report":
            if not self._data_live or self._last_frame is None:
                line = i18n.pick("尚未收到实时遥测，无法汇报", "No live telemetry yet; cannot report")
                self._voice_command_status(f"{label}：{line}", False)
            else:
                answer = voice_commands.report(key, self._last_frame)
                self._voice_command_status(f"{label}：{answer}", True)
                voice.speak(answer, "cmd_" + key, cooldown=0.8, force=True)
            return
        if cfg.get("cmd_mode") == "drill":
            line = i18n.pick(f"演练：{label}（未发送到游戏）", f"Drill: {label} (not sent)")
            self._voice_command_status(line, True)
            voice.speak(line, "drill_" + key, cooldown=0.3, force=True)
            return
        if not self._data_live or self._last_frame is None:
            self._voice_command_status(i18n.pick("尚未收到实时遥测，未执行", "No live telemetry; not executed"), False)
            return
        ship_page = self.cockpit.pages["ship"]
        res = ship_actions.resolve(cmd.op, self._last_frame,
                                   getattr(ship_page, "_available_actions", None), cmd.target)
        if not res.get("ok"):
            line = f"{label}：{res.get('reason') or i18n.tr('不可用')}"
            self._voice_command_status(line, False)
            voice.speak(line, "cmd_fail_" + key, cooldown=1.0, force=True)
            return
        if res.get("noop"):
            line = f"{label}：{res.get('reason')}"
            self._voice_command_status(line, True)
            voice.speak(line, "cmd_noop_" + key, cooldown=1.0, force=True)
            return
        action_name = str(res.get("action") or "")
        line = i18n.pick(f"语音指令：{label} → {action_name}", f"Voice command: {label} → {action_name}")
        self._voice_command_status(line, True)
        voice.speak(i18n.pick(f"正在执行{res.get('label') or label}",
                              f"Executing {res.get('label') or label}"), "cmd_" + key,
                    cooldown=0.5, force=True)
        self._on_ship_action(action_name, 0)

    def _on_voice_changed(self, cfg: dict):
        self.cfg.update(cfg or {})
        save_config(self.cfg)
        voice.reset_debounce()
        self._apply_voice_prefs()
        self._apply_voice_command_prefs(force=True)

    def _on_topbar_voice_toggled(self, on: bool):
        """顶栏快捷开关：立即保存并生效，同时勾选语音页的总开关。"""
        on = bool(on)
        self.cfg["voice"] = on
        save_config(self.cfg)
        voice.reset_debounce()
        self._apply_voice_prefs()
        log.get_logger().info("语音提示：%s", "开启" if on else "关闭")

    def _on_overlay_changed(self, cfg: dict):
        """悬浮窗页保存/恢复默认：立即写入配置；有实时帧时马上更新并显示。"""
        self.cfg.update(cfg or {})
        save_config(self.cfg)
        self.overlay.apply_config(self.cfg)
        if self._data_live and self._last_frame is not None:
            self.overlay.update_frame(self._last_frame)
        else:
            self.overlay.clear()
        self._sync_overlay_status()

    def _on_ship_buttons_changed(self, cfg: dict):
        """Ship Buttons page: persist the chosen controls and rebuild the Ship card."""
        chosen = list(ship_actions.sanitize_button_list((cfg or {}).get("ship_buttons")))
        self.cfg["ship_buttons"] = chosen
        save_config(self.cfg)
        self.cockpit.pages["ship"].set_visible_buttons(chosen)

    def _sync_overlay_status(self):
        """同步悬浮窗页顶部状态，解释未显示的原因。"""
        try:
            page = self.cockpit.pages.get("overlay")
            if page is not None:
                page.set_overlay_status(bool(self.cfg.get("overlay_enabled")),
                                        bool(self.overlay.isVisible()),
                                        self.overlay.shown_count(),
                                        bool(self._data_live),
                                        self.overlay.is_draggable())
        except Exception:
            pass

    def _on_overlay_drag_requested(self, on: bool):
        """悬浮窗页拖动开关：只对当前可见的悬浮窗生效。"""
        if on and not self.overlay.isVisible():
            self._sync_overlay_status()
            return
        self.overlay.set_draggable(bool(on))
        self._sync_overlay_status()

    def _on_overlay_drag_mode_changed(self, on: bool):
        self._sync_overlay_status()

    def _on_overlay_position_changed(self, pos: dict):
        """拖动结束后持久化新位置；同时回填角落/边距输入框。"""
        pos = pos or {}
        for key in ("overlay_corner", "overlay_margin_x", "overlay_margin_y"):
            if key in pos:
                self.cfg[key] = pos[key]
        save_config(self.cfg)
        try:
            self.cockpit.pages["overlay"].set_position_values(
                self.cfg.get("overlay_corner") or "top_right",
                self.cfg.get("overlay_margin_x", 28),
                self.cfg.get("overlay_margin_y", 110))
        except Exception:
            pass
        self._sync_overlay_status()

    def _on_appearance_changed(self, theme_name: str, accent: str):
        self.cfg["theme"] = theme_name or "深青"
        self.cfg["accent"] = accent or ""
        save_config(self.cfg)
        self._apply_prefs()

    def _on_language_changed(self, lang: str):
        self._apply_language(lang)

    def _apply_language(self, lang: str, save: bool = True):
        """切换界面语言（离线），立即重译已存在的窗口并保存配置。"""
        if lang not in i18n.LANGUAGES:
            lang = "zh"
        if save:
            self.cfg["language"] = lang
            save_config(self.cfg)
        if lang == i18n.get_language():
            return
        i18n.set_language(lang)
        i18n.retranslate_all()
        try:
            # SAPI 常驻进程按启动时的语言选择了自动发音人；切语言后让下一句重新选择。
            voice.reset_voice_choice()
        except Exception:
            pass
        try:
            self.cockpit.pages["voice"].retranslate_defaults()
        except Exception:
            pass
        try:
            self.cockpit.pages["ship_buttons"].refresh_language()
        except Exception:
            pass
        try:
            self._apply_voice_command_prefs(force=True)
        except Exception:
            pass
        if hasattr(self, "cockpit"):
            self.cockpit.topbar.set_voice_enabled(bool(self.cfg.get("voice", True)))
            if getattr(self, "_offline_pages", False):
                self.setWindowTitle(i18n.pick(
                    f"{T.APP_NAME} · {T.APP_SUB} · 离线页面（等待遥测）",
                    "StarHelm · Star Citizen · Offline Pages (waiting for telemetry)"))
        try:
            self._tray_open_action.setText(i18n.tr("打开主窗口"))
            self._tray_quit_action.setText(i18n.tr("退出"))
            self._tray.setToolTip(i18n.tr(T.APP_NAME))
        except Exception:
            pass
        self._refresh_window_title()
        if getattr(self, "_last_frame", None) is not None:
            try:
                # 动态数据里的船名/武器名按当前语言重新取一次，不必等下一帧或重启。
                self.cockpit.apply_frame(self._last_frame, self._fps(), 0.0)
            except Exception:
                pass
        if hasattr(self, "overlay"):
            if self._data_live and self._last_frame is not None:
                try:
                    self.overlay.update_frame(self._last_frame)
                except Exception:
                    pass
            else:
                self.overlay.clear()
            self._sync_overlay_status()
        self.update()

    def _refresh_window_title(self):
        if self.stack.currentIndex() == 0:
            self.setWindowTitle(f"{T.APP_NAME} · 等待遥测数据")
        else:
            self.setWindowTitle(f"{T.APP_NAME} · {T.APP_SUB}")

    def _on_reconnect(self, cfg: dict):
        self.cfg.update(cfg or {})
        save_config(self.cfg)
        new_lang = (cfg or {}).get("language")
        if new_lang and new_lang != i18n.get_language():
            self._apply_language(new_lang, save=False)
        self._apply_prefs()
        self._data_live = False
        self._has_data = False
        self._last_frame = None
        self._frame_times = []
        self._scene_vehicle = None
        self._qt_active = False
        self._qt_return_page = None
        self._qt_prev_code = 0
        self._qt_interrupting = False
        self._station_active = False
        self._station_return = None
        for key in ("ship", "character", "starmap", "scan"):
            self.cockpit.pages[key].update_frame(None)
        # 旧连接的动作列表不能沿用：重新连接后由 ListTriggerableActions 重新上报。
        self.cockpit.pages["scan"].set_actions(None)
        self.cockpit.pages["emotes"].set_actions([])
        self.cockpit.pages["ship"].set_actions(None)
        self._show_standby()
        self.telemetry.reconfigure(host=self.cfg.get("host") or "127.0.0.1",
                                   port=int(self.cfg.get("port") or 2942),
                                   passphrase=self.cfg.get("passphrase") or "",
                                   attributes_path=self.cfg.get("attributes_path") or "")
        self.telemetry.restart()

    def _on_actions(self, acts: list):
        self.cockpit.pages["emotes"].set_actions(acts)
        self.cockpit.pages["scan"].set_actions(acts)
        self.cockpit.pages["ship"].set_actions(acts)

    # -- 遥测回调（主线程）--------------------------------------------------
    def _on_frame(self, d: dict):
        now = time.time()
        self._frame_times.append(now)
        self._frame_times = [t for t in self._frame_times if now - t <= 1.0]
        fps = float(len(self._frame_times))
        prev = self._last_frame
        self._last_frame, self._last_frame_ts = d, now
        self._voice_alerts(prev, d)
        has_data = bool(d.get("vehicle") or d.get("actor"))
        has_vehicle = bool(d.get("vehicle"))
        game_state = (d.get("game") or {}).get("state") or ""
        if has_data:
            self._has_data = True
            if not self._data_live:
                self._data_live = True
                self._scene_vehicle = has_vehicle
                self._show_cockpit(d)
            else:
                # 只有在「进入/离开载具」的边沿自动切页；其余时间尊重用户手动选择。
                if self._scene_vehicle is not None and has_vehicle != self._scene_vehicle:
                    # 上/下船始终自动切飞行/人物；若此时量子状态机仍在工作，
                    # 随后的 _sync_quantum_page 会依据最新帧把状态收尾。
                    self.cockpit.show_page("ship" if has_vehicle else "character")
                self._scene_vehicle = has_vehicle
            self._sync_quantum_page(d)
            self._sync_station_page(d)
            self.ss_server.update_frame(d, self._last_status, self._fps())
        elif self._data_live:
            # 角色死亡/舰船损毁/重生加载时，遥测可能短暂没有任何 actor/vehicle 子帧，
            # 但游戏仍处于「游戏中/加载中」——此时必须留在驾驶舱（页面数值按缺失清空），
            # 只有游戏明确回到主菜单（GAME_STATE_FRONT_END）才允许回到等待遥测窗口。
            if game_state == "主菜单":
                self._data_live = False
                self._show_standby()
        self.cockpit.apply_frame(d, fps, 0.0)
        if self._data_live:
            self.overlay.update_frame(d)
        else:
            self.overlay.clear()
        self._sync_overlay_status()

    def _voice_alerts(self, prev: dict | None, d: dict):
        """真实遥测告警状态机：误报过滤 + 可自定义文案。关闭语音也更新状态，避免开启时突发播报。"""
        try:
            for key, text, cooldown in self._alerts.update(d):
                voice.speak(text, key, cooldown=cooldown)
            for key, text, cooldown in self._custom_alerts.update(d):
                voice.speak(text, key, cooldown=cooldown)
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("语音告警处理失败: %s", ex)

    def _sync_quantum_page(self, d: dict):
        """量子跃迁状态机（三段式）：

        - 校准/充能：留在飞船页，由飞船页「量子跃迁」卡显示充能动画，不自动切页；
        - 进入「跃迁中」边沿：自动切到全屏量子跃迁页（之后玩家可自由切页，不拉回）；
        - 跃迁结束：正常完成（→冷却中）直接送回原页面；中断（跃迁中 → 直接待机/关闭）
          先播放「量子中断」过场，动画结束由 _qt_scene_done 送回原页面。
        """
        v = d.get("vehicle") or {}
        qt = v.get("quantum_travel") or {}
        code = qt.get("state_code")
        if code is None:
            code = {"关闭": 1, "待机": 2, "校准中": 3, "跃迁中": 4, "冷却中": 5}.get(qt.get("state"), 0)
        try:
            code = int(code or 0)
        except (TypeError, ValueError):
            code = 0
        prev = self._qt_prev_code
        self._qt_prev_code = code
        active = bool(v) and code == 4
        qp = self.cockpit.pages.get("quantum")
        if active:
            if not self._qt_active:
                cur = self.cockpit._current
                if cur not in self.cockpit.pages or cur == "quantum":
                    cur = "ship" if v else "character"
                self._qt_return_page = cur
                self._qt_active = True
                if self.cockpit._current != "quantum":
                    self.cockpit.show_page("quantum")
        elif self._qt_active:
            self._qt_active = False
            interrupted = prev == 4 and code in (1, 2)
            if interrupted and qp is not None:
                # 中断：捕获断点信息，进入「量子中断」常驻界面（恢复时自动切回跃迁场景）
                self._qt_interrupting = True
                qp.start_interrupt(qp.snapshot())
                if self.cockpit._current != "quantum":
                    self.cockpit.show_page("quantum")
                return
            self._return_from_quantum(v)
        elif not self._qt_active and self.cockpit._current == "quantum" and qp is not None:
            # 兜底：量子页停留在「关闭/待机未充能/冷却」且不在中断界面时（已到达目的
            # 地、遥测重连错过边沿等），立即送回飞船页；跃迁/充能/中断场景不受影响。
            charging = code == 2 and ((qt.get("calibration") or 0) > 0.5 or (qt.get("spool") or 0) > 0.5)
            if v and not charging and code in (1, 2, 5) and qp._mode == "travel":
                self.cockpit.show_page("ship")

    def _sync_station_page(self, d: dict):
        """岗位换岗状态机（对齐 MERIDIAN：坐进炮塔仪表跟着换岗）。

        坐进炮塔（operator_mode=4 / 岗位=炮手）时自动切到「火控」页；
        回到驾驶员（operator_mode=飞行）时送回进入前的页面。跃迁自动跳页
        优先：量子状态机已切走时本状态机不争抢。
        """
        a = (d.get("actor") or {}).get("state") or {}
        has_v = bool(d.get("vehicle"))
        in_turret = has_v and (a.get("operator_mode_code") == 4 or a.get("crew_role") == "炮手")
        if in_turret:
            if not self._station_active and self.cockpit._current != "quantum":
                cur = self.cockpit._current
                self._station_return = cur if (cur in self.cockpit.pages and cur != "fire") else "ship"
                self._station_active = True
                if cur != "fire":
                    self.cockpit.show_page("fire")
        elif self._station_active:
            self._station_active = False
            if self.cockpit._current == "fire":
                ret = self._station_return or ("ship" if has_v else "character")
                if ret not in self.cockpit.pages:
                    ret = "ship" if has_v else "character"
                self.cockpit.show_page(ret)
            self._station_return = None

    def _return_from_quantum(self, v):
        if self.cockpit._current == "quantum":
            ret = self._qt_return_page
            if not v:
                ret = "character"
            if ret not in self.cockpit.pages:
                ret = "ship" if v else "character"
            self.cockpit.show_page(ret)
        self._qt_return_page = None
        self._qt_interrupting = False

    def _qt_scene_done(self):
        """量子中断界面结束（量子航行恢复）→ 只清标志，留在量子页看实时跃迁场景。"""
        self._qt_interrupting = False
        self._qt_return_page = None

    def _on_status(self, st: dict):
        self._last_status = dict(st)
        conn = bool(st.get("connected"))
        if self._prev_conn and not conn and self._conn_lost_alerts < MAX_CONN_LOST_ALERTS:
            # 玩家通常先开遥测再启动游戏，启动期间会反复连接/断开；每次启动最多提示两次。
            if voice.is_enabled():
                self._conn_lost_alerts += 1
                voice.speak(self._alerts.text("connection_lost"), "conn_lost", cooldown=3.0)
        self._prev_conn = conn
        self.cockpit.apply_status(self._last_status, self._fps())
        if self.stack.currentIndex() == 0:
            self.standby.set_status(self._last_status, "starting")

    def _fps(self) -> float:
        now = time.time()
        return float(sum(1 for t in self._frame_times if now - t <= 1.0))

    # -- 切换 ---------------------------------------------------------------
    def _show_standby(self):
        self._scene_vehicle = None
        self._qt_active = False
        self._qt_return_page = None
        self._offline_pages = False
        try:
            self._custom_alerts.reset()
        except Exception:
            pass
        if hasattr(self, "cockpit"):
            self.cockpit.topbar.set_offline(False)
        if hasattr(self, "overlay"):
            self.overlay.clear()
            self._sync_overlay_status()
        self.stack.setCurrentIndex(0)
        self.setWindowTitle(f"{T.APP_NAME} · 等待遥测数据")
        self.setMinimumSize(600, 410)
        self.setMaximumSize(16777215, 16777215)
        self.resize(600, 410)
        st = dict(self._last_status)
        if st.get("connected"):
            st["error"] = ""
        self.standby.set_status(st, "starting")

    def _show_cockpit(self, d: dict):
        self._offline_pages = False
        self.cockpit.topbar.set_offline(False)
        self.cockpit.apply_frame(d, self._fps(), 0.0)
        # 用户要求：连接到遥测后第一页固定显示「系统」。
        self.cockpit.show_page("systems")
        self.stack.setCurrentIndex(1)
        self.setMinimumSize(1180, 720)
        self.setMaximumSize(16777215, 16777215)
        self.resize(1440, 900)
        self.setWindowTitle(f"{T.APP_NAME} · {T.APP_SUB}")
        self.raise_()
        self.activateWindow()

    def _show_offline_pages(self, key: str = ""):
        """不依赖遥测直接打开页面（settings / character / 全部页面）。"""
        self._data_live = False
        self._offline_pages = True
        self._scene_vehicle = None
        self._qt_active = False
        self._qt_return_page = None
        self._last_frame = None
        self._frame_times = []
        if hasattr(self, "overlay"):
            self.overlay.clear()
        self.cockpit.apply_frame({}, 0.0, 0.0)
        self.cockpit.apply_status(self._last_status, 0.0)
        self.cockpit.show_page(key if key in self.cockpit.pages else "systems")
        self.cockpit.topbar.set_offline(True)
        self.stack.setCurrentIndex(1)
        self.setMinimumSize(1180, 720)
        self.setMaximumSize(16777215, 16777215)
        self.resize(1440, 900)
        self.setWindowTitle(i18n.pick(
            f"{T.APP_NAME} · {T.APP_SUB} · 离线页面（等待遥测）",
            "StarHelm · Star Citizen · Offline Pages (waiting for telemetry)"))
        self.raise_()
        self.activateWindow()

    def _open_sponsor(self):
        """左侧栏底部的常驻自愿赞助入口：任意页面（含离线）均可打开。"""
        try:
            from sponsor import SponsorDialog
            SponsorDialog(self).exec()
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("打开自愿赞助窗口失败: %s", ex)

    def _on_tick(self):
        # 数据流中断超时：不再回到等待遥测小窗（只有启动等待连接 / 游戏回主菜单才显示它）。
        # 留在驾驶舱并清空过期数值，避免把旧数据当实时数据展示。
        if self._data_live and (time.time() - self._last_frame_ts) > NO_DATA_TIMEOUT:
            self._data_live = False
            self._last_frame = None
            self._frame_times = []
            if self.stack.currentIndex() == 1:
                for key in ("ship", "character", "starmap", "scan"):
                    self.cockpit.pages[key].update_frame(None)
                self.cockpit.apply_frame({}, 0.0, 0.0)
            if hasattr(self, "overlay"):
                self.overlay.clear()
        fps = self._fps()
        if self._last_frame is not None and self._data_live:
            age = time.time() - self._last_frame_ts
            self.cockpit.apply_frame(self._last_frame, fps, age)
        elif self.stack.currentIndex() == 0:
            self.standby.set_status(self._last_status, "starting")
        self._sync_overlay_status()

    # -- 表情 ---------------------------------------------------------------
    def _on_emote(self, name: str):
        self._trigger_game_action(name, 0, "emote")

    def _on_scan_action(self, name: str, hold_ms: int = 0):
        self._trigger_game_action(name, int(hold_ms or 0), "scan")

    def _on_ship_action(self, name: str, hold_ms: int = 0):
        self._trigger_game_action(name, int(hold_ms or 0), "ship")

    def _trigger_game_action(self, name: str, hold_ms: int, source: str):
        import threading

        def work():
            try:
                r = self.telemetry.trigger(name, hold_ms)
            except Exception as ex:  # noqa: BLE001
                r = {"ok": False, "status": "ERROR", "message": str(ex)}
            rec = core.action_receipt(name, r.get("ok"), r.get("status", ""), r.get("message", ""))
            self.relay.action_result.emit({"source": source, "name": name,
                                           "text": rec["text"], "ok": rec["ok"]})

        threading.Thread(target=work, daemon=True).start()

    def _on_emote_result(self, res: dict):
        if res.get("source") == "scan":
            self.cockpit.pages["scan"].show_action_result(
                res.get("name", ""), res.get("text", ""), bool(res.get("ok")))
        elif res.get("source") == "ship":
            self.cockpit.pages["ship"].show_action_result(
                res.get("name", ""), res.get("text", ""), bool(res.get("ok")))
        else:
            self.cockpit.pages["emotes"].show_result(res.get("name", ""), res.get("text", ""),
                                                     bool(res.get("ok")))

    # -- 客户端更新 ---------------------------------------------------------
    def _auto_check_updates(self):
        if os.environ.get("STARHELM_DISABLE_UPDATE_CHECK"):
            return
        if not self.cfg.get("update_check_on_start", True):
            return
        # Hidden/automated windows (tests, screenshot rigs) must not pop dialogs.
        if self.testAttribute(Qt.WA_DontShowOnScreen) or not self.isVisible():
            return
        if self._update_check_thread is not None and self._update_check_thread.is_alive():
            return
        self._check_updates(manual=False)

    def _check_updates(self, manual: bool = False):
        page = self.cockpit.pages.get("settings")
        if page is None:
            return
        if self._update_check_thread is not None and self._update_check_thread.is_alive():
            if manual:
                page.set_update_status(i18n.tr("正在检查更新，请稍候…"), T.GOLD)
            return
        page.btn_check_update.setEnabled(False)
        page.set_update_status(i18n.tr("正在检查更新…"), T.CYAN_B)
        cfg = dict(self.cfg)

        def work():
            try:
                info, err = updater.check_for_update(cfg)
            except Exception as ex:  # noqa: BLE001
                info, err = None, str(ex)
            self._update_bridge.checked.emit(info, err or "", manual)

        t = threading.Thread(target=work, daemon=True, name="starhelm-update-check")
        self._update_check_thread = t
        t.start()

    def _on_update_checked(self, info, error: str, manual: bool = False):
        page = self.cockpit.pages.get("settings")
        self._update_check_thread = None
        if page is None:
            return
        page.btn_check_update.setEnabled(True)
        if error or not isinstance(info, updater.UpdateInfo) or not info.version:
            page.set_update_status(i18n.pick(
                f"检查失败：{error or '无法连接更新服务器'}", f"Update check failed: {error}"), T.ORANGE)
            if manual:
                QMessageBox.warning(
                    self, i18n.tr("检查更新"),
                    i18n.pick(
                        "无法检查更新。\n\n请检查网络，或尝试稍后重试。\n"
                        "如果 GitHub 无法访问，发布页仍可手动下载并核对 SHA-256：\n"
                        f"{updater.GITHUB_RELEASES}\n\n详情：{error}",
                        "Could not check for updates.\n\n"
                        f"{error}\n{updater.GITHUB_RELEASES}"))
            return
        self._update_info = info
        page.set_update_info(info)
        if updater.is_newer(info.version, T.VERSION):
            page.set_update_status(i18n.pick(
                f"发现新版本 v{info.version}（来源：{info.source}）",
                f"New version v{info.version} available (source: {info.source})"), T.GOLD)
            if manual or (self.isVisible() and not self.testAttribute(Qt.WA_DontShowOnScreen)
                          and self.cfg.get("update_skipped_version") != info.version):
                self._prompt_update(info)
        else:
            page.set_update_status(i18n.pick(
                f"已是最新版本 v{T.VERSION}（来源：{info.source}）",
                f"Up to date: v{T.VERSION} (source: {info.source})"), T.GREEN)
            if manual:
                QMessageBox.information(
                    self, i18n.tr("检查更新"),
                    i18n.pick(f"当前已是最新版本 v{T.VERSION}。\n检查来源：{info.source}",
                              f"You are running the latest version, v{T.VERSION}.\nSource: {info.source}"))

    def _prompt_update(self, info):
        links = updater.manual_download_urls(info, self.cfg)
        brief = _release_notes_brief(info.notes)
        if brief:
            body = i18n.pick(
                f"来源：{info.source}\n\n更新要点：\n{brief}\n\n"
                "点「下载并安装」会下载安装包、校验 SHA-256 后启动安装向导（安装前本程序退出）。\n"
                "GitHub 无法访问时可点「复制镜像链接」；完整说明点「打开发布页」。",
                f"Source: {info.source}\n\nHighlights:\n{brief}\n\n"
                "Download & install fetches the installer, verifies SHA-256, then opens the installer "
                "(this app exits first). Use Copy mirror link if GitHub is unreachable, "
                "or Open release page for the full notes.")
        else:
            body = i18n.pick(
                f"来源：{info.source}\n\n下载并安装会通过 GitHub 或镜像下载安装包，"
                "校验 SHA-256 后打开安装向导；安装前本程序会退出。\n"
                "完整说明请点「打开发布页」。",
                f"Source: {info.source}\n\nDownload & install fetches the installer from GitHub or "
                "a configured mirror, verifies SHA-256, then opens the installer. "
                "This app exits before installation. See the release page for full notes.")
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle(i18n.tr("发现新版本"))
        box.setText(i18n.pick(
            f"发现新版本 v{info.version}（当前 v{T.VERSION}）。",
            f"StarHelm v{info.version} is available (current v{T.VERSION})."))
        box.setInformativeText(body)
        btn_install = box.addButton(i18n.tr("下载并安装"), QMessageBox.AcceptRole)
        btn_mirror = box.addButton(i18n.tr("复制镜像链接"), QMessageBox.ActionRole)
        btn_mirror.setEnabled(bool(links))
        btn_page = box.addButton(i18n.tr("打开发布页"), QMessageBox.ActionRole)
        btn_later = box.addButton(i18n.tr("稍后提醒"), QMessageBox.RejectRole)
        btn_skip = box.addButton(i18n.tr("跳过此版本"), QMessageBox.DestructiveRole)
        box.setDefaultButton(btn_install)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_install:
            self._start_update_download(info)
        elif clicked is btn_mirror:
            mirrors = links[1:] if len(links) > 1 else links
            if mirrors:
                QApplication.clipboard().setText(mirrors[0])
                self.cockpit.pages["settings"].set_update_status(i18n.pick(
                    "镜像链接已复制到剪贴板；可在浏览器中打开并手动核对 SHA-256。",
                    "Mirror link copied. Open it in a browser and verify SHA-256 manually."), T.GREEN)
        elif clicked is btn_page:
            QDesktopServices.openUrl(QUrl(updater.release_page(info)))
        elif clicked is btn_skip:
            self.cfg["update_skipped_version"] = info.version
            save_config(self.cfg)
            self.cockpit.pages["settings"].set_update_status(i18n.pick(
                f"已跳过 v{info.version}，可在设置页随时手动检查更新。",
                f"Version v{info.version} skipped; check again from Settings anytime."), T.MUTED)
        elif clicked is btn_later:
            pass

    def _start_update_download(self, info):
        if self._update_download_thread is not None and self._update_download_thread.is_alive():
            return
        asset = updater.installer_asset(info)
        if not asset:
            QMessageBox.warning(self, i18n.tr("下载更新"),
                                i18n.tr("该发布没有可用的安装包，请打开发布页手动下载。"))
            return
        cancel = threading.Event()
        self._update_cancel = cancel
        dlg = QProgressDialog(i18n.pick(
            f"正在下载 v{info.version} 安装包…", f"Downloading v{info.version} installer…"),
            i18n.tr("取消"), 0, 100, self)
        dlg.setWindowTitle(i18n.tr("下载更新"))
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)
        dlg.canceled.connect(cancel.set)
        dlg.show()
        self._update_progress_dialog = dlg
        self.cockpit.pages["settings"].set_update_status(i18n.pick(
            f"正在下载 v{info.version}…", f"Downloading v{info.version}…"), T.CYAN_B)
        cfg = dict(self.cfg)
        target_dir = Path(tempfile.gettempdir()) / "StarHelmUpdates"

        def work():
            try:
                res = updater.download_update(
                    info, cfg, target_dir,
                    lambda value: self._update_bridge.progress.emit(int(value)), cancel)
            except Exception as ex:  # noqa: BLE001
                res = {"ok": False, "error": f"{type(ex).__name__}: {ex}"}
            self._update_bridge.download_done.emit(res)

        t = threading.Thread(target=work, daemon=True, name="starhelm-update-download")
        self._update_download_thread = t
        t.start()

    def _on_update_progress(self, value: int):
        dlg = self._update_progress_dialog
        if dlg is not None:
            try:
                dlg.setValue(int(value))
            except Exception:
                pass

    def _on_update_download_done(self, result: dict):
        dlg = self._update_progress_dialog
        self._update_progress_dialog = None
        if dlg is not None:
            dlg.close()
            dlg.deleteLater()
        self._update_cancel = None
        self._update_download_thread = None
        page = self.cockpit.pages["settings"]
        if not isinstance(result, dict) or not result.get("ok"):
            error = (result or {}).get("error") or i18n.tr("下载失败")
            page.set_update_status(i18n.pick(f"下载失败：{error}", f"Download failed: {error}"), T.ORANGE)
            QMessageBox.warning(
                self, i18n.tr("下载更新"),
                i18n.pick(
                    f"更新包下载失败：\n{error}\n\n"
                    "可以重试，或在更新弹窗使用「复制镜像链接」手动下载并核对 SHA-256。",
                    f"Update download failed:\n{error}\n\nRetry, or use 'Copy mirror link' to download manually."))
            return
        page.set_update_status(i18n.pick(
            f"v{self._update_info.version if self._update_info else ''} 安装包已下载并通过 SHA-256 校验。",
            "Installer downloaded and SHA-256 verified."), T.GREEN)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(i18n.tr("准备安装更新"))
        box.setText(i18n.tr("安装包已下载并通过 SHA-256 校验，是否现在启动安装向导？"))
        box.setInformativeText(i18n.tr(
            "本程序将退出以便安装向导替换程序文件。用户配置不会被自动重置；"
            "安装向导会打开，你可以在其中确认安装位置并完成安装。"))
        btn = box.addButton(i18n.tr("退出并启动安装向导"), QMessageBox.AcceptRole)
        box.addButton(i18n.tr("取消"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is btn:
            self._launch_update_installer(str(result.get("path") or ""))

    def _launch_update_installer(self, zip_path: str):
        try:
            workdir = tempfile.mkdtemp(prefix="starhelm-update-")
            exe = updater.extract_installer(zip_path, workdir)
            updater.launch_installer(exe)
        except Exception as ex:  # noqa: BLE001
            self.cockpit.pages["settings"].set_update_status(
                i18n.pick(f"启动安装向导失败：{ex}", f"Could not start installer: {ex}"), T.ORANGE)
            QMessageBox.critical(self, i18n.tr("安装更新"),
                                 i18n.pick(f"无法启动安装向导：{ex}", f"Could not start the installer: {ex}"))
            return
        self.cockpit.pages["settings"].set_update_status(
            i18n.tr("已启动安装向导，本程序即将退出。"), T.GREEN)
        QTimer.singleShot(700, self.close)
        QTimer.singleShot(1800, QApplication.instance().quit)

    def _open_update_release(self):
        QDesktopServices.openUrl(QUrl(updater.release_page(self._update_info)))

    def _bring_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        try:
            if self._update_cancel is not None:
                self._update_cancel.set()
        except Exception:
            pass
        try:
            self.ss_server.stop()
        except Exception:
            pass
        try:
            self.telemetry.stop()
            self._tray.hide()
        except Exception:
            pass
        try:
            self.overlay.clear()
            self.overlay.close()
        except Exception:
            pass
        try:
            voice.shutdown()
        except Exception:
            pass
        try:
            self.voice_recognizer.stop()
        except Exception:
            pass
        super().closeEvent(e)


def _ocr_selftest(argv):
    """隐藏自检：app.exe --ocr-test 图片 --ocr-out 结果.json [--ocr-roi x0,y0,x1,y1]。"""
    def _arg(name):
        if name in argv:
            i = argv.index(name)
            if i + 1 < len(argv):
                return argv[i + 1]
        return None
    image = _arg("--ocr-test")
    out = _arg("--ocr-out")
    roi = None
    roi_s = _arg("--ocr-roi")
    if roi_s:
        try:
            parts = [int(float(x)) for x in roi_s.split(",")]
            if len(parts) == 4:
                roi = tuple(parts)
        except Exception:
            roi = None
    import scan_reader
    try:
        res = scan_reader.run_ocr(image, roi_px=roi, variants=True) if image else {
            "ok": False, "error": "缺少 --ocr-test 图片路径"}
    except Exception as ex:  # noqa: BLE001
        res = {"ok": False, "error": f"selftest 异常：{type(ex).__name__}: {ex}"}
    parsed = res.get("parsed") or {}
    summary = {
        "ok": bool(res.get("ok")), "engine": res.get("engine"), "error": res.get("error"),
        "mass": parsed.get("mass"), "resistance_pct": parsed.get("resistance_pct"),
        "instability": parsed.get("instability"), "composition_scu": parsed.get("composition_scu"),
        "composition": parsed.get("composition"), "uncertain": parsed.get("uncertain"),
        "raw_text": res.get("raw_text"), "elapsed_ms": res.get("elapsed_ms"),
        "worker": str(scan_reader.find_worker() or ""),
    }
    if out:
        try:
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(summary, fh, ensure_ascii=False, indent=1)
        except Exception:
            pass
    return 0 if summary["ok"] else 1


def _launch_uninstaller(quiet: bool = False) -> int:
    """由主程序作为卸载入口（注册表 UninstallString / 开始菜单卸载快捷方式）。

    直接调用安装目录里的 PowerShell 卸载脚本；进程当前目录放在临时目录，
    避免卸载脚本因工作目录占用安装目录而删不掉自身。
    """
    import subprocess

    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent / "installer"
    ps1 = base / "uninstall.ps1"
    if not ps1.is_file():
        ps1 = base / "卸载星巡者·星枢.ps1"
    if not ps1.is_file():
        msg = f"找不到卸载脚本：\n{base / 'uninstall.ps1'}"
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "卸载 星巡者·星枢", 0x10)
        except Exception:  # noqa: BLE001
            print(msg)
        return 1
    args = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-File", str(ps1)]
    if quiet:
        args.append("-Quiet")
    # 不把当前目录设为安装目录：Windows 下进程工作目录会占用该目录，导致卸载时无法删除自身。
    cwd = os.environ.get("TEMP") or tempfile.gettempdir()
    try:
        subprocess.Popen(args, cwd=cwd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as ex:  # noqa: BLE001
        msg = f"启动卸载程序失败：\n{type(ex).__name__}: {ex}"
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "卸载 星巡者·星枢", 0x10)
        except Exception:  # noqa: BLE001
            print(msg)
        return 1
    return 0


def main():
    if "--uninstall" in sys.argv:
        raise SystemExit(_launch_uninstaller(quiet="--quiet" in sys.argv))
    if "--ocr-test" in sys.argv:
        raise SystemExit(_ocr_selftest(sys.argv))
    log.init(T.VERSION)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(T.APP_NAME)
    app.setStyle("Fusion")
    w = MainWindow()
    if "--minimized" not in sys.argv:
        w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
