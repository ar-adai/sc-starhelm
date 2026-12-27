# -*- coding: utf-8 -*-
"""扫描面板读取：截屏/游戏截图 → 本机 OCR → 可人工校正的字段。

官方 SDK 5.0 遥测没有扫描结果字段，本功能是屏幕 OCR（不读内存、不改游戏、不上传）。
识别结果可能出错：所有字段都在对话框里可编辑，确认后才用于扫描页与矿头建议。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF, Signal, QObject, QTimer
from PySide6.QtGui import QPixmap, QPainter, QPainterPath, QColor, QPen, QBrush, QCursor, QGuiApplication
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton,
                               QLineEdit, QPlainTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                               QFileDialog, QApplication, QWidget, QAbstractItemView, QCheckBox)

import log
import ocr_parser
import theme as T
import i18n
from theme import font

APP_DIR = Path(__file__).resolve().parent
SETTINGS_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StarHelm" / "ocr_settings.json"
CACHE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StarHelm" / "ocr_cache"
# 用户截图里扫描面板大致位于画面右侧偏下：第一次使用若未选区域，先以此默认 ROI 尝试；
# 分辨率/HUD 不同时可点「选择扫描区域…」自己框选。
DEFAULT_ROI_NORM = (0.62, 0.37, 0.80, 0.63)
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _load_settings() -> dict:
    try:
        d = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_settings(d: dict):
    try:
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def default_roi_norm():
    st = _load_settings()
    if "roi_norm" in st:
        s = st.get("roi_norm")
        if not s:
            return None                      # 用户明确选择「全屏（不裁剪）」
    else:
        s = None
    if isinstance(s, list) and len(s) == 4:
        try:
            v = [max(0.0, min(1.0, float(x))) for x in s]
            if v[2] - v[0] > 0.02 and v[3] - v[1] > 0.02:
                return tuple(v)
        except (TypeError, ValueError):
            pass
    return DEFAULT_ROI_NORM


def set_roi_norm(roi):
    d = _load_settings()
    d["roi_norm"] = list(roi) if roi else []
    _save_settings(d)


def _image_size(path) -> tuple[int, int]:
    pm = QPixmap(str(path))
    return (pm.width(), pm.height()) if not pm.isNull() else (0, 0)


def norm_roi_to_px(norm, size) -> tuple[int, int, int, int] | None:
    if not norm:
        return None
    w, h = size
    if w <= 0 or h <= 0:
        return None
    x0, y0, x1, y1 = [float(v) for v in norm]
    return (int(round(max(0.0, min(1.0, x0)) * w)), int(round(max(0.0, min(1.0, y0)) * h)),
            int(round(max(0.0, min(1.0, x1)) * w)), int(round(max(0.0, min(1.0, y1)) * h)))


def find_worker() -> Path | None:
    candidates = []
    if getattr(sys, "frozen", False):
        mei = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        exe_dir = Path(sys.executable).resolve().parent
        candidates += [mei / "ocr" / "ocr_worker" / "ocr_worker.exe",
                       mei / "ocr" / "ocr_worker.exe",
                       exe_dir / "_internal" / "ocr" / "ocr_worker" / "ocr_worker.exe",
                       exe_dir / "_internal" / "ocr" / "ocr_worker.exe",
                       exe_dir / "ocr" / "ocr_worker.exe", exe_dir / "ocr" / "ocr_worker" / "ocr_worker.exe",
                       exe_dir / "ocr_worker" / "ocr_worker.exe"]
    else:
        candidates += [APP_DIR / "build" / "ocr_worker" / "dist" / "ocr_worker.exe",
                       APP_DIR / "build" / "ocr_worker" / "dist" / "ocr_worker" / "ocr_worker.exe",
                       APP_DIR / "ocr" / "ocr_worker.exe"]
    return next((p for p in candidates if p.is_file()), None)


def find_screenshot_dir() -> Path | None:
    """从游戏 attributes.xml 所在 LIVE 目录推 screenshots；也尝试常见路径。"""
    try:
        import core
        _pw, src = core.find_passphrase()
        if src:
            p = Path(src)
            for parent in [p.parent, *p.parents]:
                cand = parent / "screenshots"
                if cand.is_dir():
                    return cand
    except Exception:
        pass
    root = Path("F:/Program Files (x86)/Roberts Space Industries/StarCitizen")
    for base in (root / "LIVE" / "screenshots", root / "HOTFIX" / "screenshots"):
        if base.is_dir():
            return base
    return None


def _ensure_cache_dir() -> Path | None:
    """OCR 临时文件目录：优先 %LOCALAPPDATA%\\StarHelm\\ocr_cache，失败则用系统临时目录。"""
    for p in (CACHE_DIR, Path(tempfile.gettempdir()) / "StarHelm_ocr"):
        try:
            p.mkdir(parents=True, exist_ok=True)
            probe = p / f".probe_{os.getpid()}_{int(time.time() * 1000)}"
            probe.write_bytes(b"ok")
            probe.unlink()
            return p
        except Exception:
            continue
    return None


def latest_game_screenshot() -> Path | None:
    d = find_screenshot_dir()
    if not d:
        return None
    files = []
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp"):
        files += list(d.glob(ext))
    files = [f for f in files if f.is_file()]
    return max(files, key=lambda f: f.stat().st_mtime) if files else None


def _parse_worker_result(data: dict):
    """把 ocr_worker 的结果转成 ocr_parser 的输入并解析。"""
    obs = []
    for v in data.get("variants") or []:
        vname = str(v.get("name") or v.get("variant") or "worker")
        for ln in v.get("lines") or []:
            if isinstance(ln, dict) and ln.get("text") and ln.get("box") is not None:
                obs.append({"text": ln.get("text"), "score": ln.get("score", 0.5),
                            "box": ln.get("box"), "variant": vname})
    if obs:
        # 同时喂入 worker 的合并视觉行与各变体原始框：合并行提供稳定上下文
        # （例如把 140281 还原为 140.28），原始框提供跨变体投票证据。
        merged = [l for l in (data.get("lines") or []) if isinstance(l, dict) and l.get("text")]
        parsed = ocr_parser.parse_scan({"lines": merged + obs, "raw_text": data.get("raw_text") or ""})
    else:
        parsed = ocr_parser.parse_scan({"lines": data.get("lines") or [],
                                        "raw_text": data.get("raw_text") or ""})
    return parsed


def _run_source(image_path, roi_px, variants) -> dict:
    res = ocr_parser.recognize_image(image_path, roi=roi_px, variants=variants)
    if res.get("error"):
        return {"ok": False, "error": str(res.get("error")), "engine": "RapidOCR（源码模式）"}
    parsed = ocr_parser.parse_scan(res)
    return {"ok": True, "engine": "RapidOCR（源码模式）", "ocr": res, "parsed": parsed,
            "raw_text": res.get("raw_text") or "", "elapsed_ms": res.get("elapsed_ms")}


def run_ocr(image_path, roi_px=None, variants=True, timeout=60.0) -> dict:
    """在后台线程里调用：优先 OCR 助手 exe（打包后）/ 源码 RapidOCR（开发时）。"""
    mode = (os.environ.get("SC_OCR_ENGINE") or "auto").strip().lower()
    worker = find_worker()
    source_ok = False
    try:
        source_ok = bool(ocr_parser.is_available()[0])
    except Exception:
        source_ok = False

    def try_worker():
        if not worker:
            return {"ok": False, "error": "未找到 OCR 助手"}
        try:
            cache = _ensure_cache_dir()
            if cache is None:
                return {"ok": False, "error": "无法创建 OCR 缓存目录（本地应用数据与系统临时目录均不可写）",
                        "engine": "RapidOCR 助手"}
            out = cache / f"ocr_{int(time.time() * 1000)}_{os.getpid()}.json"
            args = [str(worker), "--image", str(image_path), "--out", str(out),
                    "--variants", "1" if variants else "0"]
            if roi_px:
                args += ["--roi", ",".join(str(int(v)) for v in roi_px)]
            t0 = time.time()
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "error": f"准备 OCR 助手运行环境失败：{type(ex).__name__}: {ex}",
                    "engine": "RapidOCR 助手"}
        try:
            subprocess.run(args, timeout=timeout, creationflags=CREATE_NO_WINDOW,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"OCR 助手超时（>{timeout:.0f} 秒）", "engine": "RapidOCR 助手"}
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "error": f"OCR 助手启动失败：{type(ex).__name__}: {ex}", "engine": "RapidOCR 助手"}
        if not out.is_file():
            return {"ok": False, "error": "OCR 助手没有生成结果文件", "engine": "RapidOCR 助手"}
        try:
            data = json.loads(out.read_text(encoding="utf-8"))
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "error": f"OCR 助手结果不是有效 JSON：{ex}", "engine": "RapidOCR 助手"}
        finally:
            try:
                out.unlink()
            except Exception:
                pass
        if not data.get("ok"):
            return {"ok": False, "error": str(data.get("error") or "OCR 助手返回失败"),
                    "engine": "RapidOCR 助手"}
        try:
            parsed = _parse_worker_result(data)
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "error": f"解析 OCR 结果失败：{ex}", "engine": "RapidOCR 助手"}
        return {"ok": True, "engine": "RapidOCR（本机助手）", "ocr": data, "parsed": parsed,
                "raw_text": data.get("raw_text") or "", "elapsed_ms": round((time.time() - t0) * 1000)}

    def try_source():
        if not source_ok:
            return {"ok": False, "error": "源码 RapidOCR/图像依赖不可用（未安装 build/_pydeps_ocr）",
                    "engine": "RapidOCR（源码模式）"}
        try:
            t0 = time.time()
            r = _run_source(image_path, roi_px, variants)
            r["elapsed_ms"] = round((time.time() - t0) * 1000)
            return r
        except Exception as ex:  # noqa: BLE001
            return {"ok": False, "error": f"源码 OCR 失败：{type(ex).__name__}: {ex}",
                    "engine": "RapidOCR（源码模式）"}

    if mode == "source":
        return try_source()
    if mode == "worker":
        return try_worker()
    if getattr(sys, "frozen", False):
        r = try_worker()
        if r.get("ok"):
            return r
        r2 = try_source()
        if r2.get("ok"):
            return r2
        return {"ok": False, "error": (r.get("error") or "") + "；" + (r2.get("error") or ""),
                "engine": "RapidOCR"}
    r = try_source()
    if r.get("ok"):
        return r
    r2 = try_worker()
    return r2 if r2.get("ok") else {"ok": False, "error": (r.get("error") or "") + "；" + (r2.get("error") or ""),
                                    "engine": "RapidOCR"}


class _OcrBridge(QObject):
    done = Signal(object)


def _fmt_num(v, dec=0):
    if v is None:
        return ""
    try:
        return f"{float(v):.{dec}f}"
    except (TypeError, ValueError):
        return ""


class ScanOcrDialog(QDialog):
    """扫描面板 OCR 读取 + 人工校正对话框。"""

    def __init__(self, parent=None, initial: dict | None = None, ship_class: str = ""):
        super().__init__(parent)
        self.setWindowTitle("读取扫描面板（本机 OCR · 可人工校正）")
        self.resize(820, 760)
        self.setStyleSheet(f"QDialog{{background:{T.BG0.name()};}}")
        self._busy = False
        self._last_image = None
        self._roi_norm = default_roi_norm()
        self._last_payload = None
        self.result_data = None
        self.open_assist = False
        self._bridge = _OcrBridge(self)
        self._bridge.done.connect(self._on_ocr_done)
        self._build_ui()
        if initial:
            self._fill_result(initial, "上次读取")
        i18n.apply_tree(self)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QVBoxLayout(self)
        tip = QLabel(
            "官方遥测没有扫描结果字段，本窗口用本机 OCR 读取游戏画面（不读内存、不改游戏、不上传截图）。\n"
            "在游戏中让扫描面板可见（质量 / 抗性 / 不稳定性 / 组成）后回到本窗口点「4 秒后截屏并识别」；"
            "也可以先在游戏内截图，再点「识别最新游戏截图」。结果必须有你人工确认才会用于矿头建议。")
        tip.setWordWrap(True)
        tip.setFont(font(11.8))
        tip.setStyleSheet("color:#F0C24B;")
        root.addWidget(tip)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_capture = QPushButton("4 秒后截屏并识别")
        self.btn_latest = QPushButton("识别最新游戏截图")
        self.btn_file = QPushButton("选择截图文件…")
        self.btn_region = QPushButton("选择扫描区域…")
        for b in (self.btn_capture, self.btn_latest, self.btn_file, self.btn_region):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(32)
            b.setFont(font(12.0, 600))
            b.setStyleSheet(
                f"QPushButton{{background:{T.BG2.name()};border:1px solid {T.LINE_HI.name()};"
                f"border-radius:8px;color:{T.TEXT.name()};padding:0 12px;}}"
                f"QPushButton:hover{{border-color:{T.CYAN_B.name()};color:{T.CYAN_B.name()};}}")
            row.addWidget(b)
        row.addStretch(1)
        root.addLayout(row)
        self.btn_capture.clicked.connect(self._capture_flow)
        self.btn_latest.clicked.connect(self._use_latest_screenshot)
        self.btn_file.clicked.connect(self._pick_file)
        self.btn_region.clicked.connect(self._select_region)

        self.lb_status = QLabel("尚未读取。默认先使用右侧扫描面板区域；如识别不对，请点「选择扫描区域…」框选。")
        self.lb_status.setWordWrap(True)
        self.lb_status.setFont(font(11.5))
        self.lb_status.setStyleSheet("color:#9FBBC9;")
        root.addWidget(self.lb_status)

        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(8)
        lab = "color:#9FBBC9;font-size:13px;"
        css = ("QLineEdit{background:#0B1E2B;color:#DCEBF2;border:1px solid #1C3A4A;"
               "border-radius:6px;padding:5px 9px;} QLineEdit:focus{border-color:#59DFFF;}")
        self.ed_mass = QLineEdit()
        self.ed_res = QLineEdit()
        self.ed_inst = QLineEdit()
        self.ed_scu = QLineEdit()
        for w in (self.ed_mass, self.ed_res, self.ed_inst, self.ed_scu):
            w.setStyleSheet(css)
            w.setFont(font(12.5))
        self.ed_mass.setPlaceholderText("未识别（可手输）")
        self.ed_res.setPlaceholderText("未识别（可手输）")
        self.ed_inst.setPlaceholderText("未识别（可手输）")
        self.ed_scu.setPlaceholderText("未识别（可手输）")
        g.addWidget(QLabel("质量（Mass）", styleSheet=lab), 0, 0)
        g.addWidget(self.ed_mass, 0, 1)
        g.addWidget(QLabel("抗性（Resistance）%", styleSheet=lab), 0, 2)
        g.addWidget(self.ed_res, 0, 3)
        g.addWidget(QLabel("不稳定性（Instability）", styleSheet=lab), 1, 0)
        g.addWidget(self.ed_inst, 1, 1)
        g.addWidget(QLabel("组成总量（SCU）", styleSheet=lab), 1, 2)
        g.addWidget(self.ed_scu, 1, 3)
        root.addLayout(g)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["百分比 %", "矿物（OCR 原文，可校正）", "品质"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.horizontalHeader().setFixedHeight(30)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setMinimumHeight(120)
        self.table.setMaximumHeight(185)
        self.table.setStyleSheet(
            f"QTableWidget{{background:#0B1C29;color:#DCEBF2;border:1px solid #1C3A4A;border-radius:6px;}}"
            f"QHeaderView::section{{background:#12303F;color:#9FBBC9;border:none;padding:6px 8px;}}"
            f"QTableWidget::item{{padding:3px 6px;}}")
        root.addWidget(self.table)
        self.lb_note = QLabel("组成仅显示 OCR 读到的百分比/名称/品质；名称识别率低，可自行改成游戏里显示的名字。")
        self.lb_note.setWordWrap(True)
        self.lb_note.setFont(font(10.8))
        self.lb_note.setStyleSheet("color:#4D6B7A;")
        root.addWidget(self.lb_note)

        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setPlaceholderText("OCR 原始文本会显示在这里…")
        self.raw.setFont(font(11.0, mono=True))
        self.raw.setStyleSheet(
            "QPlainTextEdit{background:#081722;color:#8FAEBE;border:1px solid #1C3A4A;border-radius:6px;padding:6px;}")
        self.raw.setMaximumHeight(110)
        root.addWidget(self.raw, 1)

        foot = QHBoxLayout()
        self.chk_assist = QCheckBox("应用到扫描页并打开矿头与碎裂建议")
        self.chk_assist.setChecked(True)
        self.chk_assist.setFont(font(12.0))
        self.chk_assist.setStyleSheet("color:#DCEBF2;")
        foot.addWidget(self.chk_assist)
        foot.addStretch(1)
        self.btn_apply = QPushButton("应用")
        self.btn_close = QPushButton("关闭")
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.setFixedHeight(34)
        self.btn_apply.setFont(font(12.5, 600))
        self.btn_apply.setStyleSheet("QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;padding:0 22px;}")
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setFixedHeight(34)
        self.btn_close.setFont(font(12.5, 500))
        self.btn_close.setStyleSheet("QPushButton{background:transparent;border:1px solid #2A576C;border-radius:8px;color:#9FBBC9;padding:0 18px;}")
        self.btn_apply.clicked.connect(self._apply)
        self.btn_close.clicked.connect(self.reject)
        foot.addWidget(self.btn_apply)
        foot.addWidget(self.btn_close)
        root.addLayout(foot)

    # -------------------------------------------------------------- 填字段
    def _fill_result(self, data: dict, source: str = ""):
        self._last_payload = data
        self.ed_mass.setText(_fmt_num(data.get("mass"), 0) or _fmt_num(data.get("mass")))
        self.ed_res.setText(_fmt_num(data.get("resistance_pct"), 1))
        self.ed_inst.setText(_fmt_num(data.get("instability"), 2))
        self.ed_scu.setText(_fmt_num(data.get("composition_scu"), 2))
        comp = data.get("composition") or []
        self.table.setRowCount(max(0, len(comp)))
        for i, c in enumerate(comp):
            vals = [_fmt_num(c.get("pct"), 2), str(c.get("name") or ""),
                    _fmt_num(c.get("quality"), 0)]
            for col, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                it.setFont(font(12.0))
                self.table.setItem(i, col, it)
        self.raw.setPlainText(str(data.get("raw_text") or ""))
        if source:
            self.lb_status.setText(f"{source} · 已填入识别结果，请核对并修正后再点「应用」。")
            self.lb_status.setStyleSheet("color:#9FBBC9;")

    def _on_ocr_done(self, payload):
        self._busy = False
        data = payload.get("data") or {}
        src = payload.get("source") or ""
        if not data.get("ok"):
            self.lb_status.setText("识别失败：" + str(data.get("error") or "未知错误")[:240])
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        parsed = data.get("parsed") or {}
        parsed["raw_text"] = data.get("raw_text") or parsed.get("raw_text") or ""
        parsed["_source"] = src
        parsed["_engine"] = data.get("engine") or ""
        parsed["_ts"] = time.time()
        parsed["_elapsed_ms"] = data.get("elapsed_ms")
        self._fill_result(parsed, src)
        notes = "；".join([str(x) for x in (parsed.get("uncertain") or [])][:2])
        self.lb_status.setText(
            f"{src} · {data.get('engine') or 'OCR'} · 用时 {int((data.get('elapsed_ms') or 0) / 1000)} 秒"
            + (f" · 需注意：{notes}" if notes else " · 已填入，请核对"))
        self.lb_status.setStyleSheet("color:#9FBBC9;")

    def _start_ocr(self, image_path, source_label=""):
        if self._busy:
            self.lb_status.setText("还在识别上一张图片，请稍候…")
            return
        path = Path(image_path)
        if not path.is_file():
            self.lb_status.setText("图片不存在：" + str(path))
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        self._last_image = path
        self._busy = True
        self.lb_status.setText(f"正在本机 OCR 识别（{source_label or path.name}）…首次加载模型可能需要几秒。")
        self.lb_status.setStyleSheet("color:#9FBBC9;")
        roi_px = norm_roi_to_px(self._roi_norm, _image_size(path))
        b = self._bridge

        def work():
            try:
                data = run_ocr(path, roi_px=roi_px, variants=True)
            except Exception as ex:  # noqa: BLE001
                data = {"ok": False, "error": f"{type(ex).__name__}: {ex}"}
            try:
                b.done.emit({"data": data, "source": source_label or path.name})
            except RuntimeError:
                pass

        threading.Thread(target=work, name="scan-ocr", daemon=True).start()

    # ------------------------------------------------------------ 截图/文件
    def _capture_flow(self):
        if self._busy:
            return
        win = self.parentWidget().window() if self.parentWidget() is not None else None
        self._restore_win = win
        self._was_max = bool(win and win.isMaximized())
        self.hide()
        if win is not None:
            win.showMinimized()
        self.lb_status.setText("将在 4 秒后截屏；请现在切回游戏并让扫描面板保持可见…")
        QTimer.singleShot(4000, self._do_capture)

    def _do_capture(self):
        pm = None
        try:
            screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
            if screen is not None:
                pm = screen.grabWindow(0)
        except Exception as ex:  # noqa: BLE001
            log.get_logger().error("截屏失败: %s", ex)
        win = getattr(self, "_restore_win", None)
        if win is not None:
            try:
                if getattr(self, "_was_max", False):
                    win.showMaximized()
                else:
                    win.showNormal()
                win.raise_()
                win.activateWindow()
            except Exception:
                pass
        self.show()
        self.raise_()
        self.activateWindow()
        if pm is None or pm.isNull() or pm.width() < 100 or pm.height() < 100:
            self.lb_status.setText("截屏失败（游戏可能处于独占全屏或受保护画面）。请改用「识别最新游戏截图」或「选择截图文件…」。")
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        p = CACHE_DIR / time.strftime("screen_%Y%m%d_%H%M%S.png")
        if not pm.save(str(p), "PNG"):
            self.lb_status.setText("截屏保存失败。")
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        self._start_ocr(p, "屏幕截屏")

    def _pick_file(self):
        start = find_screenshot_dir()
        path, _ = QFileDialog.getOpenFileName(
            self, "选择包含扫描面板的截图", str(start) if start else str(Path.home()),
            "图片 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*.*)")
        if path:
            self._start_ocr(path, f"截图文件 {Path(path).name}")

    def _use_latest_screenshot(self):
        p = latest_game_screenshot()
        if p is None:
            self.lb_status.setText("未找到游戏截图文件夹中的图片。请先在游戏内按截图键（通常 F12），或点「选择截图文件…」。")
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        self._start_ocr(p, f"最新游戏截图 {p.name}")

    def _select_region(self):
        if self._last_image is None:
            # 没有图片时先找最新游戏截图
            p = latest_game_screenshot()
            if p is not None:
                self._last_image = p
            else:
                self.lb_status.setText("请先截屏、识别最新游戏截图或选择截图文件，再框选区域。")
                self.lb_status.setStyleSheet("color:#F39800;")
                return
        dlg = RegionSelectDialog(self._last_image, self._roi_norm, self)
        if dlg.exec() == QDialog.Accepted:
            if dlg.roi_norm:
                self._roi_norm = tuple(dlg.roi_norm)
                set_roi_norm(self._roi_norm)
                self.lb_status.setText(f"已保存扫描区域（画面 {self._roi_norm[0]:.2f}, {self._roi_norm[1]:.2f} – "
                                       f"{self._roi_norm[2]:.2f}, {self._roi_norm[3]:.2f}）。可重新点截屏/截图识别。")
            else:
                self._roi_norm = None
                set_roi_norm(None)
                self.lb_status.setText("已保存设置：全屏识别（不裁剪）。全屏会慢一些，小字准确率也较低。")
            self.lb_status.setStyleSheet("color:#9FBBC9;")

    # ---------------------------------------------------------------- 应用
    @staticmethod
    def _to_float(text: str):
        s = (text or "").strip().replace("，", ".").replace(",", ".")
        if not s or s in ("—", "-", "–"):
            return None
        try:
            return float(s)
        except ValueError:
            return None

    def _apply(self):
        if self._busy:
            self.lb_status.setText("OCR 还在运行，请稍候再应用。")
            return
        mass = self._to_float(self.ed_mass.text())
        res = self._to_float(self.ed_res.text())
        inst = self._to_float(self.ed_inst.text())
        scu = self._to_float(self.ed_scu.text())
        for txt, name, val in ((self.ed_mass.text(), "质量", mass), (self.ed_res.text(), "抗性", res),
                               (self.ed_inst.text(), "不稳定性", inst), (self.ed_scu.text(), "组成 SCU", scu)):
            if txt.strip() and val is None:
                self.lb_status.setText(f"{name} 不是有效数字：{txt!r}")
                self.lb_status.setStyleSheet("color:#F39800;")
                return
        if mass is None and res is None:
            self.lb_status.setText("质量与抗性至少填一个，否则矿头建议没有意义。")
            self.lb_status.setStyleSheet("color:#F39800;")
            return
        comp = []
        for i in range(self.table.rowCount()):
            def cell(c):
                it = self.table.item(i, c)
                return (it.text().strip() if it else "")
            pct = self._to_float(cell(0))
            name = cell(1)
            q = self._to_float(cell(2))
            if pct is None and not name and q is None:
                continue
            comp.append({"pct": pct, "name": name or "—", "quality": q})
        d = dict(self._last_payload or {})
        d.update({
            "mass": mass, "resistance_pct": res, "instability": inst, "composition_scu": scu,
            "composition": comp, "ts": time.time(),
            "source": "屏幕 OCR（本机，已人工确认）",
            "engine": d.get("_engine") or "",
            "raw_text": self.raw.toPlainText(),
            "manual": True,
        })
        self.result_data = d
        self.open_assist = self.chk_assist.isChecked()
        self.accept()


class _RegionView(QWidget):
    def __init__(self, pixmap: QPixmap, initial=None, parent=None):
        super().__init__(parent)
        self._pix = pixmap
        self._norm = None
        if initial:
            try:
                x0, y0, x1, y1 = [float(v) for v in initial]
                self._norm = (max(0.0, min(1.0, x0)), max(0.0, min(1.0, y0)),
                              max(0.0, min(1.0, x1)), max(0.0, min(1.0, y1)))
            except Exception:
                self._norm = None
        self._img = QRectF()
        self._drag = None
        self.setMinimumSize(660, 420)
        self.setCursor(Qt.CrossCursor)
        self._layout_image()

    def _layout_image(self):
        w, h = max(1, self.width() - 16), max(1, self.height() - 16)
        iw, ih = max(1, self._pix.width()), max(1, self._pix.height())
        s = min(w / iw, h / ih)
        dw, dh = iw * s, ih * s
        self._img = QRectF((self.width() - dw) / 2.0, (self.height() - dh) / 2.0, dw, dh)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._layout_image()

    def _norm_from_pos(self, p: QPointF):
        if self._img.width() <= 0 or self._img.height() <= 0:
            return (0.0, 0.0)
        x = (p.x() - self._img.x()) / self._img.width()
        y = (p.y() - self._img.y()) / self._img.height()
        return (max(0.0, min(1.0, x)), max(0.0, min(1.0, y)))

    def _rect(self):
        if not self._norm:
            return QRectF()
        x0, y0, x1, y1 = self._norm
        return QRectF(self._img.x() + x0 * self._img.width(), self._img.y() + y0 * self._img.height(),
                      (x1 - x0) * self._img.width(), (y1 - y0) * self._img.height())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self._img.contains(e.position()):
            self._drag = self._norm_from_pos(e.position())

    def mouseMoveEvent(self, e):
        if self._drag is None:
            return
        p = self._norm_from_pos(e.position())
        self._norm = (min(self._drag[0], p[0]), min(self._drag[1], p[1]),
                      max(self._drag[0], p[0]), max(self._drag[1], p[1]))
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._drag is not None:
            self._drag = None
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#07131D"))
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if not self._pix.isNull():
            p.drawPixmap(self._img.toRect(), self._pix)
        r = self._rect()
        if not r.isEmpty():
            overlay = QPainterPath()
            overlay.addRect(QRectF(0, 0, self.width(), self.height()))
            hole = QPainterPath()
            hole.addRect(r)
            p.setBrush(QColor(0, 0, 0, 140))
            p.setPen(Qt.NoPen)
            p.drawPath(overlay.subtracted(hole))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#F0C24B"), 1.6))
            p.drawRect(r)
        p.setPen(QPen(QColor("#9FBBC9"), 1.0))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


class RegionSelectDialog(QDialog):
    def __init__(self, image_path, initial=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选择扫描面板区域")
        self.resize(980, 640)
        self.setStyleSheet(f"QDialog{{background:{T.BG0.name()};}}")
        self.roi_norm = None
        root = QVBoxLayout(self)
        lab = QLabel("按住鼠标左键拖出一个矩形，框住右侧扫描面板（质量/抗性/不稳定性/组成 与矿物列表）。\n"
                     "框选区域会保存为画面比例，下次自动使用；也可以直接点「全屏（不裁剪）」让 OCR 自己找。")
        lab.setWordWrap(True)
        lab.setFont(font(12.0))
        lab.setStyleSheet("color:#F0C24B;")
        root.addWidget(lab)
        pm = QPixmap(str(image_path))
        self.view = _RegionView(pm, initial, self)
        root.addWidget(self.view, 1)
        row = QHBoxLayout()
        btn_all = QPushButton("全屏（不裁剪）")
        btn_ok = QPushButton("使用此区域")
        btn_cancel = QPushButton("取消")
        for b in (btn_all, btn_ok, btn_cancel):
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(32)
            b.setFont(font(12.0, 600))
            b.setStyleSheet(
                f"QPushButton{{background:{T.BG2.name()};border:1px solid {T.LINE_HI.name()};"
                f"border-radius:8px;color:{T.TEXT.name()};padding:0 16px;}}"
                f"QPushButton:hover{{border-color:{T.CYAN_B.name()};color:{T.CYAN_B.name()};}}")
        row.addStretch(1)
        row.addWidget(btn_all)
        row.addWidget(btn_ok)
        row.addWidget(btn_cancel)
        root.addLayout(row)

        def all_screen():
            self.roi_norm = None
            self.accept()

        def accept_region():
            self.roi_norm = self.view._norm
            self.accept()

        btn_all.clicked.connect(all_screen)
        btn_ok.clicked.connect(accept_region)
        btn_cancel.clicked.connect(self.reject)
        i18n.apply_tree(self)
