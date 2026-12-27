# -*- coding: utf-8 -*-
"""Offline UI localisation layer (zh / en).

English strings are shipped in assets/i18n/en.json. The runtime never calls the
network. Custom-painted text is translated in theme.draw_text(); common Qt
widgets are translated through idempotent runtime hooks installed before any
window is created, and retranslated in-place when Settings switches language.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

try:  # Qt is optional for pure logic/tests
    from PySide6.QtCore import QLocale
    from PySide6.QtWidgets import (QApplication, QLabel, QAbstractButton, QComboBox, QLineEdit,
                                   QTableWidget, QWidget)
    _QT = True
except Exception:  # pragma: no cover
    _QT = False

ASSETS = Path(__file__).resolve().parent / "assets" / "i18n"
LANGUAGES = {"zh": "简体中文", "en": "English"}
LANG = "zh"
_CJK = re.compile(r"[\u4e00-\u9fff]")
_CJK_RUN = re.compile(r"[\u4e00-\u9fff]+")
# Language names are always shown in their own language (the usual convention in
# language pickers), even when the rest of the UI is in English.
_KEEP = {"简体中文", "English"}
_strings: dict[str, str] = {}
_patterns: list[tuple[re.Pattern, str]] = []
_cache: dict[str, str] = {}
_orig = {}
_hooks = False


def system_default_language() -> str:
    """Follow the OS UI language when the user has not chosen one."""
    if not _QT:
        return "zh"
    try:
        name = (QLocale.system().name() or "").lower()
        return "zh" if name.startswith("zh") else "en"
    except Exception:
        return "zh"


def get_language() -> str:
    return LANG


def set_language(lang: str):
    global LANG, _strings, _patterns
    lang = lang if lang in LANGUAGES else "zh"
    LANG = lang
    _cache.clear()
    _strings = {}
    _patterns = []
    if lang == "zh":
        return
    path = ASSETS / f"{lang}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        _strings = {str(k): str(v) for k, v in (data.get("strings") or {}).items()}
        for p in data.get("patterns") or []:
            try:
                _patterns.append((re.compile(p["regex"], re.S), str(p["replace"])))
            except Exception:
                continue
    except Exception:
        _strings = {}
        _patterns = []


def tr(text, _depth: int = 0):
    """Translate a UI string; unknown strings (e.g. user names) are returned unchanged."""
    if LANG == "zh" or not isinstance(text, str) or not text:
        return text
    if text in _cache:
        return _cache[text]
    if not _CJK.search(text):
        return text
    if text in _KEEP:
        return text
    out = _strings.get(text)
    if out is None:
        for rx, repl in _patterns:
            m = rx.match(text)
            if m:
                groups = list(m.groups())
                if _depth < 2:
                    groups = [tr(g, _depth + 1) if g and _CJK.search(g) else g for g in groups]

                def sub(mm):
                    idx = int(mm.group(1))
                    return groups[idx] if idx < len(groups) else mm.group(0)

                out = re.sub(r"\{(\d+)\}", sub, repl)
                break
        if out is None:
            # 混合文本（emoji + 中文按钮、英文数据名 + 中文状态、时钟等）：
            # 对其中可独立翻译的中文片段逐个查词，避免整串查不到就全部保留中文。
            if _depth < 2 and not _CJK_RUN.fullmatch(text):
                def _tr_run(m):
                    run = m.group(0)
                    t = tr(run, _depth + 1)
                    return t if t != run else run

                cand = _CJK_RUN.sub(_tr_run, text)
                if cand != text:
                    out = cand
        if out is None:
            out = text
    if len(_cache) > 4000:
        _cache.clear()
    _cache[text] = out
    return out


def pick(zh: str, en: str) -> str:
    """Pick a bilingual data name according to the current UI language."""
    if LANG == "en" and en:
        return en
    return zh or en or ""


def install_qt_hooks():
    global _hooks
    if not _QT or _hooks:
        return
    _hooks = True

    # ---- text setters (only display text; user data is left alone) ----
    _orig["label_text"] = QLabel.setText
    orig = _orig["label_text"]

    def label_set(self, text, orig=orig):
        try:
            self._i18n_src = text
        except Exception:
            pass
        return orig(self, tr(text))

    QLabel.setText = label_set

    _orig["button_text"] = QAbstractButton.setText
    orig = _orig["button_text"]

    def button_set(self, text, orig=orig):
        try:
            self._i18n_src = text
        except Exception:
            pass
        return orig(self, tr(text))

    QAbstractButton.setText = button_set

    _orig["placeholder"] = QLineEdit.setPlaceholderText
    orig = _orig["placeholder"]

    def placeholder_set(self, text, orig=orig):
        try:
            self._i18n_placeholder = text
        except Exception:
            pass
        return orig(self, tr(text))

    QLineEdit.setPlaceholderText = placeholder_set

    _orig["tooltip"] = QWidget.setToolTip
    orig = _orig["tooltip"]

    def tooltip_set(self, text, orig=orig):
        try:
            self._i18n_tooltip = text
        except Exception:
            pass
        return orig(self, tr(text))

    QWidget.setToolTip = tooltip_set

    _orig["window_title"] = QWidget.setWindowTitle
    orig = _orig["window_title"]

    def title_set(self, text, orig=orig):
        try:
            self._i18n_window_title = text
        except Exception:
            pass
        return orig(self, tr(text))

    QWidget.setWindowTitle = title_set

    # ---- combo boxes: keep source list, display translated ----
    _orig["combo_add"] = QComboBox.addItem
    orig = _orig["combo_add"]

    def combo_add(self, text, *args, orig=orig):
        src = getattr(self, "_i18n_items", None)
        if src is None:
            src = []
            self._i18n_items = src
        src.append(text)
        return orig(self, tr(text), *args)

    QComboBox.addItem = combo_add

    _orig["combo_adds"] = QComboBox.addItems
    orig = _orig["combo_adds"]

    def combo_adds(self, texts, orig=orig):
        src = getattr(self, "_i18n_items", None)
        if src is None:
            src = []
            self._i18n_items = src
        for t in texts:
            src.append(t)
        return orig(self, [tr(t) for t in texts])

    QComboBox.addItems = combo_adds

    _orig["combo_clear"] = QComboBox.clear
    orig = _orig["combo_clear"]

    def combo_clear(self, orig=orig):
        try:
            self._i18n_items = []
        except Exception:
            pass
        return orig(self)

    QComboBox.clear = combo_clear

    _orig["combo_settext"] = QComboBox.setItemText
    orig = _orig["combo_settext"]

    def combo_settext(self, index, text, orig=orig):
        src = getattr(self, "_i18n_items", None)
        if isinstance(src, list) and 0 <= index < len(src):
            src[index] = text
        return orig(self, index, tr(text))

    QComboBox.setItemText = combo_settext

    _orig["combo_remove"] = QComboBox.removeItem
    orig = _orig["combo_remove"]

    def combo_remove(self, index, orig=orig):
        src = getattr(self, "_i18n_items", None)
        if isinstance(src, list) and 0 <= index < len(src):
            src.pop(index)
        return orig(self, index)

    QComboBox.removeItem = combo_remove

    # ---- table headers ----
    _orig["table_headers"] = QTableWidget.setHorizontalHeaderLabels
    orig = _orig["table_headers"]

    def table_headers(self, labels, orig=orig):
        try:
            self._i18n_headers = list(labels)
        except Exception:
            pass
        return orig(self, [tr(x) for x in labels])

    QTableWidget.setHorizontalHeaderLabels = table_headers


def apply_tree(root):
    """Translate widgets constructed with literal text (constructors bypass setText hooks)."""
    if not _QT or root is None:
        return
    try:
        widgets = [root] + root.findChildren(QWidget)
    except Exception:
        return
    for w in widgets:
        if isinstance(w, (QLabel, QAbstractButton)) and not hasattr(w, "_i18n_src"):
            try:
                txt = w.text()
            except Exception:
                txt = ""
            if txt:
                w._i18n_src = txt
                fn = _orig["label_text"] if isinstance(w, QLabel) else _orig["button_text"]
                try:
                    fn(w, tr(txt))
                except Exception:
                    pass
        elif isinstance(w, QComboBox) and not hasattr(w, "_i18n_items"):
            try:
                items = [w.itemText(i) for i in range(w.count())]
                w._i18n_items = items
                fn = _orig["combo_settext"]
                for i, s in enumerate(items):
                    fn(w, i, tr(s))
            except Exception:
                pass
        if isinstance(w, QLineEdit) and not hasattr(w, "_i18n_placeholder"):
            try:
                s = w.placeholderText()
                if s:
                    w._i18n_placeholder = s
                    _orig["placeholder"](w, tr(s))
            except Exception:
                pass
        if isinstance(w, QTableWidget) and not hasattr(w, "_i18n_headers"):
            try:
                cols = w.columnCount()
                hs = []
                for i in range(cols):
                    it = w.horizontalHeaderItem(i)
                    hs.append(it.text() if it is not None else "")
                if any(hs):
                    w._i18n_headers = hs
                    _orig["table_headers"](w, [tr(x) if x else x for x in hs])
            except Exception:
                pass
        try:
            if not hasattr(w, "_i18n_tooltip"):
                tt = w.toolTip()
                if tt:
                    w._i18n_tooltip = tt
                    _orig["tooltip"](w, tr(tt))
            if not hasattr(w, "_i18n_window_title"):
                wt = w.windowTitle()
                if wt:
                    w._i18n_window_title = wt
                    _orig["window_title"](w, tr(wt))
        except Exception:
            pass


def retranslate_all():
    """Re-apply all stored source strings after a live language switch."""
    if not _QT:
        return
    app = QApplication.instance()
    if app is None:
        return
    for w in app.allWidgets():
        blocked = None
        try:
            blocked = w.signalsBlocked()
            w.blockSignals(True)
            if isinstance(w, QLabel) and hasattr(w, "_i18n_src"):
                _orig["label_text"](w, tr(w._i18n_src))
            elif isinstance(w, QAbstractButton) and hasattr(w, "_i18n_src"):
                _orig["button_text"](w, tr(w._i18n_src))
            if isinstance(w, QLineEdit) and hasattr(w, "_i18n_placeholder"):
                _orig["placeholder"](w, tr(w._i18n_placeholder))
            if isinstance(w, QComboBox):
                src = getattr(w, "_i18n_items", None)
                if isinstance(src, list):
                    for i in range(min(w.count(), len(src))):
                        _orig["combo_settext"](w, i, tr(src[i]))
            if isinstance(w, QTableWidget):
                hs = getattr(w, "_i18n_headers", None)
                if isinstance(hs, list) and len(hs) == w.columnCount():
                    _orig["table_headers"](w, [tr(x) if x else x for x in hs])
            if hasattr(w, "_i18n_tooltip"):
                _orig["tooltip"](w, tr(w._i18n_tooltip))
            if hasattr(w, "_i18n_window_title"):
                _orig["window_title"](w, tr(w._i18n_window_title))
        except Exception:
            pass
        finally:
            # 无论某个控件重译是否失败，都必须恢复原来的信号屏蔽状态。
            if blocked is not None:
                try:
                    w.blockSignals(blocked)
                except Exception:
                    pass
            try:
                w.update()
            except Exception:
                pass


if _QT:
    install_qt_hooks()
