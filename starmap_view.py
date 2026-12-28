# -*- coding: utf-8 -*-
"""可交互星图（支持平移/缩放/点选/聚焦/搜索），并叠加真实遥测位置与量子跃迁路线。

数据：assets/starmap_community.json（玩家社区公开导出数据，284 个节点·3 星系，xyz 米→Gm）。
遥测提供层级地点名/ID、量子目标/剩余距离/ETA，没有连续 XY。跃迁中的移动「我」是按剩余距离
(必要时 ETA) 与跃迁前捕获的总距离/ETA 插值到星图航线上，只作进度估算；不是游戏连续坐标。
目的地可能在跃迁中变为空，因此在待机/校准阶段就先记住，并在星门类目标上配对跃迁点作为起点。
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath, QPolygonF
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QComboBox

import theme as T
import i18n
import localization
from theme import (BG0, BG1, BG2, BG3, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED, CREAM,
                   PURPLE, PINK, GREEN, TEXT, MUTED, DIM, alpha, mix, font, draw_text)

ASSETS = Path(__file__).resolve().parent / "assets"
_SYS_NAME = {"stanton": "斯坦顿", "pyro": "派罗", "nyx": "尼克斯"}
_SYS_EN = {"stanton": "Stanton", "pyro": "Pyro", "nyx": "Nyx"}
_KIND_ZH = {"body": "天体", "station": "空间站", "lagrange": "拉格朗日点",
            "jump": "跃迁点", "area": "区域"}
_KIND_EN = {"body": "Celestial body", "station": "Station", "lagrange": "Lagrange point",
            "jump": "Jump point", "area": "Area"}


def _sys_label(key: str) -> str:
    return i18n.pick(_SYS_NAME.get(key, str(key)), _SYS_EN.get(key, str(key)))


def _kind_label(key) -> str:
    k = str(key or "")
    return i18n.pick(_KIND_ZH.get(k, k), _KIND_EN.get(k, k))


def _node_label(n, fallback: str = "") -> str:
    """节点显示名：英文界面优先官方英文行，缺失时用 global.ini 官方简中→英文反查。"""
    if not n:
        return localization.english_name(fallback) if fallback else fallback
    zh = n.get("zh") or ""
    en = n.get("en") or ""
    if i18n.get_language() == "en":
        return en or localization.english_name(zh) or zh or fallback
    return zh or en or fallback
_KIND_COLOR = {"body": QColor("#FFD166"), "station": CYAN_B, "lagrange": QColor("#B18CFF"),
               "jump": PURPLE, "area": QColor("#6FA8B6")}


def _norm(s: str) -> str:
    return re.sub(r"[\s_\-·—/\\]+", "", str(s or "").lower())


class StarMapCanvas(QWidget):
    """2D 星图：左键拖动平移、滚轮以鼠标为中心缩放、单击选中、双击聚焦。"""

    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self._data = {}
        for sys_key, nodes in (data or {}).items():
            arr = []
            for n in nodes or []:
                xyz = n.get("xyz") or [0, 0, 0]
                nn = dict(n)
                nn["x"] = float(xyz[0]) / 1e9
                nn["y"] = float(xyz[1]) / 1e9
                arr.append(nn)
            self._data[str(sys_key)] = arr
        self._system = "stanton" if "stanton" in self._data else (next(iter(self._data), "") if self._data else "")
        self._center = [0.0, 0.0]
        self._ppm = 0.0
        self._fit_ppm = 0.0
        self._view_ready = False
        self._selected = None
        self._current_id = None
        self._origin_id = None
        self._dest_id = None
        self._dest_name = ""
        self._qt_active = False
        self._qt_total_m = None
        self._qt_total_eta = None
        self._qt_pre_total_m = None
        self._qt_pre_eta = None
        self._qt_total_source = ""
        self._qt_progress = None
        self._qt_last_distance_m = None
        self._qt_last_eta = None
        self._search_ids = set()
        self._filter = "all"
        self._dragging = False
        self._drag_moved = False
        self._press_pos = QPointF()
        self._last_pos = QPointF()
        self._follow = True
        self.on_select = None
        self.setMinimumSize(420, 360)
        self.setMouseTracking(False)
        self.setCursor(Qt.OpenHandCursor)
        self.setFocusPolicy(Qt.ClickFocus)
        T.register_repaint(self)

    # ------------------------------------------------------------------
    def _nodes(self):
        return self._data.get(self._system) or []

    def _by_id(self):
        return {str(n.get("id")): n for n in self._nodes()}

    def _node_for_system(self, nid):
        nid = str(nid or "").lower()
        if not nid:
            return None
        for sys_key, arr in self._data.items():
            for n in arr:
                if str(n.get("id") or "").lower() == nid:
                    return sys_key, n
        return None

    def _match_item(self, item, systems=None):
        """item 可为 hierarchy 的 {id,name} 或纯字符串，返回 (system, node) 或 None。"""
        if isinstance(item, dict):
            cands = [item.get("id"), item.get("name")]
        else:
            cands = [item]
        cn = [_norm(x) for x in cands if x]
        if not cn:
            return None
        order = list(systems) if systems else list(self._data.keys())
        for sys_key in order:
            arr = self._data.get(sys_key) or []
            for n in arr:
                aliases = {str(n.get("id") or "").lower(), str(n.get("code") or "").lower(),
                           _norm(n.get("zh")), _norm(n.get("en")),
                           _norm(localization.english_name(n.get("zh") or ""))}
                aliases.discard("")
                for c in cn:
                    if c in aliases or any(c == _norm(str(n.get(k) or "")) for k in ("zh", "en", "code", "id")):
                        return sys_key, n
        return None

    def _current_system(self):
        if self._current_id:
            got = self._node_for_system(self._current_id)
            if got:
                return got[0]
        return self._system

    def _quantum_dest(self, dest_id, dest_name):
        """优先用目标 ID；只有名称时优先在当前星系/当前画布星系找，避免同名星门跨系误配。"""
        if dest_id:
            got = self._node_for_system(dest_id)
            if got:
                return got
        if not dest_name:
            return None
        order = []
        for k in (self._current_system(), self._system):
            if k and k not in order:
                order.append(k)
        got = self._match_item({"name": dest_name}, systems=order)
        if got:
            return got
        return self._match_item({"name": dest_name})

    def _paired_jump_origin(self, hit):
        """目标若是星门站，配对的跃迁点就是本次跃迁隧道的起点。"""
        if not hit:
            return None
        sys_key, n = hit
        label = f"{n.get('zh', '')} {n.get('en', '')}".lower()
        if not any(w in label for w in ("星门", "gateway", "跃迁点", "jump point")):
            return None
        code = str(n.get("code") or "").lower()
        if not code:
            return None
        want = "station" if n.get("kind") == "jump" else "jump"
        for m in self._data.get(sys_key) or []:
            if m.get("kind") == want and str(m.get("code") or "").lower() == code:
                return sys_key, m
        return None

    def _fit_quantum_view(self):
        o = self._node_for_system(self._origin_id) if self._origin_id else None
        d = self._node_for_system(self._dest_id) if self._dest_id else None
        sys_to_show = d[0] if d else (o[0] if o else None)
        if sys_to_show and sys_to_show != self._system:
            self._system = sys_to_show
            self._view_ready = False
            self._fit_ppm = 0.0
            self.auto_fit()
        if o and d and o[0] == d[0] == self._system:
            self._fit_route(o, d)
        elif not self._view_ready:
            self.auto_fit()

    def set_system(self, key: str):
        if key in self._data and key != self._system:
            self._system = key
            self._selected = None
            self._view_ready = False
            self._follow = True
            self.update()

    def auto_fit(self):
        w, h = max(200, self.width()), max(160, self.height())
        nodes = self._nodes()
        if not nodes:
            return
        xs = [n["x"] for n in nodes if n.get("kind") != "area"]
        ys = [n["y"] for n in nodes if n.get("kind") != "area"]
        if not xs:
            xs = [n["x"] for n in nodes]
            ys = [n["y"] for n in nodes]
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
        spanx = max(1e-3, max(xs) - min(xs))
        spany = max(1e-3, max(ys) - min(ys))
        self._fit_ppm = min((w - 160.0) / spanx, (h - 150.0) / spany) * 0.9
        self._ppm = self._fit_ppm
        self._center = [cx, cy]
        self._view_ready = True

    def reset_view(self):
        self._view_ready = False
        self._follow = True
        self._selected = None
        self.auto_fit()
        self.update()

    def _sx(self, x):
        return self.width() / 2.0 + (x - self._center[0]) * self._ppm

    def _sy(self, y):
        return self.height() / 2.0 - (y - self._center[1]) * self._ppm

    def _focus_node(self, n, target_rel=None):
        self._center = [n["x"], n["y"]]
        if target_rel is None:
            target_rel = min(200000.0, max(20.0, self._zoom_rel() * 1.8))
        self._ppm = self._fit_ppm * max(1.5, min(200000.0, float(target_rel)))
        self._view_ready = True
        self.update()

    def locate_current(self):
        """定位：有真实当前位置节点则聚焦它；否则回全图。"""
        if self._current_id:
            got = self._node_for_system(self._current_id)
            if got:
                sys_key, n = got
                if sys_key != self._system:
                    self._system = sys_key
                self._focus_node(n, target_rel=12.0)
                self._follow = True
                self.update()
                return
        self.reset_view()

    # ------------------------------------------------------------------
    def set_location_path(self, path: list):
        """兼容旧接口：只给文本 path。"""
        self.set_location([{"name": str(x)} for x in (path or [])])

    def set_location(self, hierarchy: list, path: list | None = None):
        items = list(hierarchy or [])
        if not items and path:
            items = [{"name": str(x)} for x in path]
        hit = None
        for item in reversed(items):          # 最内层优先：最深的匹配节点就是「我」
            hit = self._match_item(item)
            if hit:
                break
        if hit:
            sys_key, n = hit
            changed = str(n.get("id")) != str(self._current_id)
            self._current_id = str(n.get("id"))
            if sys_key != self._system:
                self._system = sys_key
                self._view_ready = False
                self._follow = True
            if not self._view_ready:
                self.auto_fit()
            if changed and self._follow and not self._qt_active:
                # 当前位置变化（换了星球/站）：重新适配当前星系，保持能看见「我」
                self.auto_fit()
        else:
            self._current_id = None
            if len(items) >= 1:
                # 至少尝试按星系名切图
                name = items[0].get("name") if isinstance(items[0], dict) else str(items[0])
                for k, zh in _SYS_NAME.items():
                    if name and (zh in str(name) or k in str(name).lower()
                                 or _SYS_EN.get(k, k).lower() in str(name).lower()):
                        if k != self._system:
                            self._system = k
                            self._view_ready = False
                        break
            if not self._view_ready:
                self.auto_fit()
        self.update()

    def set_quantum(self, qt: dict | None, state_code: int, current_id=None):
        """量子状态机：跃迁前记住目的地/总距离，跃迁中按剩余距离更新插值进度。"""
        qt = qt or {}
        try:
            state = int(state_code or 0)
        except (TypeError, ValueError):
            state = 0
        active = state == 4
        dest_name = str(qt.get("destination") or "").strip()
        dest_id = str(qt.get("destination_id") or "").strip()
        dest_updated = False

        # 跃迁前（待机/校准）先记住目的地；进入跃迁后游戏可能把 destination 清空，
        # 这时不能把已经记住的终点丢掉。
        if dest_name or dest_id:
            hit = self._quantum_dest(dest_id, dest_name)
            if hit:
                new_id = str(hit[1].get("id"))
                new_name = _node_label(hit[1]) or dest_name or self._dest_name
                if new_id != str(self._dest_id or "") or new_name != self._dest_name:
                    self._dest_id, self._dest_name = new_id, new_name
                    dest_updated = True
            elif dest_id:
                if dest_id != str(self._dest_id or ""):
                    self._dest_id = dest_id
                    self._dest_name = dest_name or self._dest_name
                    dest_updated = True
            elif dest_name and dest_name != self._dest_name:
                self._dest_name = dest_name
                dest_updated = True
        elif not active and state != 3:
            # 待机/关闭/冷却且没有选择目的地：清掉旧提示。
            self._dest_id = None
            self._dest_name = ""

        if dest_updated and not active:
            # 换了目的地：旧的预跃迁总距离不再适用。
            self._qt_pre_total_m = None
            self._qt_pre_eta = None

        if not active and state in (2, 3):
            dist = qt.get("distance")
            if dist is not None:
                try:
                    d = float(dist)
                    if d > 0:
                        self._qt_pre_total_m = d
                except (TypeError, ValueError):
                    pass
            eta = qt.get("eta")
            if eta is not None:
                try:
                    e = float(eta)
                    if e > 0:
                        self._qt_pre_eta = e
                except (TypeError, ValueError):
                    pass

        if active:
            if not self._qt_active:
                self._qt_active = True
                self._qt_total_m = self._qt_pre_total_m
                self._qt_total_eta = self._qt_pre_eta
                self._qt_total_source = "pre-jump" if self._qt_total_m else ""
                # 目标是星门站时，配对的跃迁点就是本次跃迁隧道起点；
                # 否则退回到遥测里的上一个已知位置（引擎能拿到的仅此而已）。
                origin_id = None
                hit_dest = self._node_for_system(self._dest_id) if self._dest_id else None
                if hit_dest:
                    pair = self._paired_jump_origin(hit_dest)
                    if pair:
                        origin_id = str(pair[1].get("id"))
                if not origin_id:
                    origin_id = current_id or self._current_id
                self._origin_id = origin_id
                if self._qt_total_m is None and qt.get("distance") is not None:
                    try:
                        self._qt_total_m = float(qt.get("distance"))
                    except (TypeError, ValueError):
                        self._qt_total_m = None
                    if self._qt_total_m:
                        self._qt_total_source = "first-active"
                if self._qt_total_eta is None and qt.get("eta") is not None:
                    try:
                        self._qt_total_eta = float(qt.get("eta"))
                    except (TypeError, ValueError):
                        self._qt_total_eta = None
                self._qt_progress = 0.0 if self._qt_total_m else None
                self._fit_quantum_view()
            elif dest_updated:
                # 目的地晚到：若它是星门，补上配对的跃迁点起点。
                hit_dest = self._node_for_system(self._dest_id) if self._dest_id else None
                if hit_dest:
                    pair = self._paired_jump_origin(hit_dest)
                    if pair:
                        self._origin_id = str(pair[1].get("id"))
                        self._fit_quantum_view()
            dist = qt.get("distance")
            if dist is not None:
                try:
                    d = float(dist)
                    self._qt_last_distance_m = d
                    if self._qt_total_m and self._qt_total_m > 0:
                        self._qt_progress = max(0.0, min(1.0, 1.0 - d / self._qt_total_m))
                except (TypeError, ValueError):
                    pass
            elif qt.get("eta") is not None:
                try:
                    e = float(qt.get("eta"))
                    if self._qt_total_eta and self._qt_total_eta > 0:
                        self._qt_progress = max(0.0, min(1.0, 1.0 - e / self._qt_total_eta))
                except (TypeError, ValueError):
                    pass
            if qt.get("eta") is not None:
                self._qt_last_eta = qt.get("eta")
        else:
            if self._qt_active:
                self._qt_active = False
                self._origin_id = None
                self._dest_id = None
                self._dest_name = ""
                self._qt_total_m = None
                self._qt_total_eta = None
                self._qt_pre_total_m = None
                self._qt_pre_eta = None
                self._qt_total_source = ""
                self._qt_progress = None
                self._qt_last_distance_m = None
                self._qt_last_eta = None
                if self._follow:
                    self.auto_fit()
            elif state == 1:
                self._origin_id = None
                self._dest_id = None
                self._dest_name = ""
                self._qt_pre_total_m = None
                self._qt_pre_eta = None
        self.update()

    def _fit_route(self, o, d):
        """把同星系的起点与终点都放进视野（约 68% 画布）。"""
        if not o or not d or o[0] != d[0] or o[0] != self._system:
            self.auto_fit()
            return
        n1, n2 = o[1], d[1]
        cx, cy = (n1["x"] + n2["x"]) / 2.0, (n1["y"] + n2["y"]) / 2.0
        sx, sy = abs(n1["x"] - n2["x"]), abs(n1["y"] - n2["y"])
        w, h = max(200, self.width()), max(160, self.height())
        ppm = min((w - 260.0) / max(sx, 1e-6), (h - 230.0) / max(sy, 1e-6))
        self._center = [cx, cy]
        self._ppm = max(self._fit_ppm * 0.8, min(ppm * 0.55, self._fit_ppm * 200000.0))
        self._view_ready = True

    def set_search(self, text: str):
        q = _norm(text)
        if not q:
            self._search_ids = set()
            self.update()
            return 0
        hits = set()
        for n in self._nodes():
            hay = " ".join(str(n.get(k) or "") for k in ("id", "zh", "en", "code")) + " " \
                + localization.english_name(n.get("zh") or "")
            if q in _norm(hay):
                hits.add(str(n.get("id")))
        self._search_ids = hits
        self.update()
        return len(hits)

    def focus_first_search(self, text: str):
        self.set_search(text)
        for n in self._nodes():
            if str(n.get("id")) in self._search_ids:
                self._selected = str(n.get("id"))
                target = 40.0 if n.get("kind") in ("station", "lagrange") else 15.0
                self._focus_node(n, target_rel=target)
                self._follow = False
                self._emit_select()
                return True
        return False

    def set_filter(self, kind: str):
        self._filter = kind or "all"
        self.update()

    def focus_id(self, nid):
        n = self._by_id().get(str(nid))
        if n:
            self._selected = str(nid)
            self._focus_node(n, target_rel=40.0)
            self._follow = False
            self._emit_select()

    def _emit_select(self):
        n = self._by_id().get(str(self._selected)) if self._selected else None
        if callable(self.on_select):
            self.on_select(n)

    # ------------------------------------------------------------------
    def _special_ids(self):
        s = {str(self._current_id) if self._current_id else "", str(self._selected) if self._selected else "",
             str(self._origin_id) if self._origin_id else "", str(self._dest_id) if self._dest_id else ""}
        s.update(str(x) for x in self._search_ids)
        s.discard("")
        return s

    def _zoom_rel(self):
        return self._ppm / self._fit_ppm if self._fit_ppm > 0 else 1.0

    def _visible(self, n):
        sid = str(n.get("id"))
        if sid in self._special_ids():
            return True
        kind = n.get("kind") or "body"
        if self._filter != "all" and kind != self._filter:
            return False
        z = self._zoom_rel()
        if kind == "area":
            return z >= 1.0
        if kind == "station":
            return z >= 0.8
        if kind == "lagrange":
            return z >= 1.0
        return True

    def _label_visible(self, n):
        sid = str(n.get("id"))
        if sid in self._special_ids():
            return True
        z = self._zoom_rel()
        kind = n.get("kind") or "body"
        if kind == "body":
            return (not n.get("parent")) or z >= 2.0
        if kind == "station":
            return z >= 2.2
        if kind == "lagrange":
            return z >= 2.8
        if kind == "jump":
            return True
        return False

    def _hit_node(self, pos):
        best, best_d = None, 14.0 ** 2
        for n in self._nodes():
            if not self._visible(n):
                continue
            sx, sy = self._sx(n["x"]), self._sy(n["y"])
            if sx < -40 or sx > self.width() + 40 or sy < -40 or sy > self.height() + 40:
                continue
            d2 = (sx - pos.x()) ** 2 + (sy - pos.y()) ** 2
            # 特殊节点优先一点
            if str(n.get("id")) in self._special_ids():
                d2 *= 0.55
            if d2 < best_d:
                best, best_d = n, d2
        return best

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_moved = False
            self._press_pos = e.position()
            self._last_pos = e.position()
            self.setCursor(Qt.ClosedHandCursor)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._dragging and self._ppm > 0:
            p = e.position()
            if (p - self._press_pos).manhattanLength() > 4:
                self._drag_moved = True
                self._follow = False
            dx, dy = p.x() - self._last_pos.x(), p.y() - self._last_pos.y()
            self._center[0] -= dx / self._ppm
            self._center[1] += dy / self._ppm
            self._last_pos = p
            self.update()
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.setCursor(Qt.OpenHandCursor)
            if not self._drag_moved:
                n = self._hit_node(e.position())
                self._selected = str(n.get("id")) if n else None
                self._emit_select()
                self.update()
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton and self._ppm > 0:
            n = self._hit_node(e.position())
            if n:
                self._selected = str(n.get("id"))
                self._follow = False
                self._focus_node(n)
                self._emit_select()
            else:
                # 双击空白：以该屏幕点为中心放大（社区星图常见操作）
                wx = self._center[0] + (e.position().x() - self.width() / 2.0) / self._ppm
                wy = self._center[1] - (e.position().y() - self.height() / 2.0) / self._ppm
                self._center = [wx, wy]
                self._ppm = min(self._ppm * 2.0, self._fit_ppm * 200000.0)
                self._follow = False
                self.update()
        super().mouseDoubleClickEvent(e)

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy == 0 or self._ppm <= 0:
            return
        pos = e.position()
        wx = self._center[0] + (pos.x() - self.width() / 2.0) / self._ppm
        wy = self._center[1] - (pos.y() - self.height() / 2.0) / self._ppm
        f = math.exp(max(-600, min(600, dy)) * 0.0015)
        new_ppm = max(self._fit_ppm * 0.55, min(self._ppm * f, self._fit_ppm * 200000.0))
        self._center[0] = wx - (pos.x() - self.width() / 2.0) / new_ppm
        self._center[1] = wy + (pos.y() - self.height() / 2.0) / new_ppm
        self._ppm = new_ppm
        self._follow = False
        self.update()
        e.accept()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self._view_ready:
            self.auto_fit()

    # ------------------------------------------------------------------
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        p.setPen(Qt.NoPen)
        p.setBrush(BG0)
        p.drawRoundedRect(QRectF(0, 0, w, h), 12, 12)
        seed = 20261227
        for i in range(150):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x = (seed % 10000) / 10000.0 * w
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            y = (seed % 10000) / 10000.0 * h
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            rr = 0.5 + (seed % 100) / 100.0 * 1.1
            p.setBrush(alpha(QColor("#9FD8EA"), 26 + (seed % 50)))
            p.drawEllipse(QPointF(x, y), rr, rr)
        if not self._data:
            draw_text(p, QRectF(0, 0, w, h), "无星图数据", font(14), DIM, Qt.AlignCenter)
            p.end()
            return
        if not self._view_ready:
            self.auto_fit()
        if self._ppm <= 0:
            p.end()
            return
        nodes = self._nodes()
        by = self._by_id()
        special = self._special_ids()
        z = self._zoom_rel()
        # 先画点/符号
        for n in nodes:
            if not self._visible(n):
                continue
            sx, sy = self._sx(n["x"]), self._sy(n["y"])
            if sx < -60 or sx > w + 60 or sy < -60 or sy > h + 60:
                continue
            kind = n.get("kind") or "body"
            col = _KIND_COLOR.get(kind, TEXT)
            sid = str(n.get("id"))
            hot = sid == str(self._current_id) or sid == str(self._selected) or \
                  sid == str(self._origin_id) or sid == str(self._dest_id) or sid in self._search_ids
            if kind == "body":
                if n.get("parent") and z < 1.0:
                    continue
                rad = 4.5 if not n.get("parent") else 3.0
                for gr, a in ((rad * 3.2, 16), (rad * 2.0, 30)):
                    p.setPen(Qt.NoPen)
                    p.setBrush(alpha(col, a))
                    p.drawEllipse(QPointF(sx, sy), gr, gr)
                p.setBrush(col)
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(sx, sy), rad, rad)
            elif kind == "station":
                p.setPen(QPen(col, 1.0))
                p.setBrush(alpha(col, 60 if not hot else 130))
                p.drawPolygon(QPolygonF([QPointF(sx, sy - 4.2), QPointF(sx + 4.2, sy),
                                         QPointF(sx, sy + 4.2), QPointF(sx - 4.2, sy)]))
            elif kind == "lagrange":
                p.setPen(QPen(col, 1.3))
                p.drawLine(QPointF(sx - 4, sy), QPointF(sx + 4, sy))
                p.drawLine(QPointF(sx, sy - 4), QPointF(sx, sy + 4))
            elif kind == "jump":
                p.setPen(QPen(col, 1.5))
                p.setBrush(alpha(col, 60))
                p.drawPolygon(QPolygonF([QPointF(sx, sy - 6.5), QPointF(sx + 6.5, sy),
                                         QPointF(sx, sy + 6.5), QPointF(sx - 6.5, sy)]))
            else:  # area
                p.setPen(Qt.NoPen)
                p.setBrush(alpha(col, 120 if hot else 70))
                p.drawEllipse(QPointF(sx, sy), 2.2 if hot else 1.5, 2.2 if hot else 1.5)
        # 标签（避免拥挤）
        f_name = font(11.0, 500)
        for n in nodes:
            if not self._visible(n) or not self._label_visible(n):
                continue
            sx, sy = self._sx(n["x"]), self._sy(n["y"])
            if sx < -100 or sx > w + 40 or sy < -30 or sy > h + 30:
                continue
            sid = str(n.get("id"))
            if self._qt_active and sid in (str(self._origin_id), str(self._dest_id)):
                # 跃迁路线本身已经画出起点/终点，顶部路线条也写明了两端名称；
                # 两节点在星图坐标上很近（跳点与星门站），隐藏长节点名避免叠字。
                continue
            kind = n.get("kind") or "body"
            col = _KIND_COLOR.get(kind, TEXT)
            hot = sid in special
            label = str(_node_label(n) or sid)
            if hot:
                col = GOLD if sid == str(self._dest_id) or sid == str(self._selected) else CYAN_B
            draw_text(p, QRectF(sx + 10, sy - 8, 180, 18), label, f_name, col if hot else alpha(col, 220),
                      elide=True)
        # 量子路线：起点 → 目的地（只画同星系线段）
        if self._qt_active and self._origin_id and self._dest_id and by:
            o, d = self._by_id().get(str(self._origin_id)), self._by_id().get(str(self._dest_id))
            if o and d and o is not d:
                x1, y1 = self._sx(o["x"]), self._sy(o["y"])
                x2, y2 = self._sx(d["x"]), self._sy(d["y"])
                p.setPen(QPen(alpha(CYAN_B, 70), 7.0, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
                p.setPen(QPen(CYAN_B, 2.0, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
                # 箭头（朝目的地）
                ang = math.atan2(y2 - y1, x2 - x1)
                ax, ay = x2 - math.cos(ang) * 16, y2 - math.sin(ang) * 16
                p.setBrush(GOLD)
                p.setPen(Qt.NoPen)
                p.drawPolygon(QPolygonF([
                    QPointF(ax, ay),
                    QPointF(ax - 10 * math.cos(ang - 0.42), ay - 10 * math.sin(ang - 0.42)),
                    QPointF(ax - 10 * math.cos(ang + 0.42), ay - 10 * math.sin(ang + 0.42)),
                ]))
                # 起点标记
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(CYAN_B, 2.0))
                p.drawEllipse(QPointF(x1, y1), 12, 12)
                draw_text(p, QRectF(x1 - 18, y1 - 32, 70, 18), "起点", font(11.0, 600), CYAN_B)
                # 目的地标记
                p.setPen(QPen(GOLD, 2.4))
                p.drawEllipse(QPointF(x2, y2), 14, 14)
                draw_text(p, QRectF(x2 + 8, y2 - 32, 80, 18), "目的地", font(11.0, 600), GOLD)
            elif d:
                x2, y2 = self._sx(d["x"]), self._sy(d["y"])
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(GOLD, 2.4))
                p.drawEllipse(QPointF(x2, y2), 14, 14)
                draw_text(p, QRectF(x2 + 16, y2 + 6, 80, 18), "目的地", font(11.0, 600), GOLD)
        # 量子跃迁中的实时估算位置：按剩余距离/跃迁初始距离插值到航线上。
        # 遥测没有连续 XY，这是星图上的进度估算，不是游戏真实坐标。
        if self._qt_active and self._origin_id and self._dest_id and by:
            o = by.get(str(self._origin_id))
            d = by.get(str(self._dest_id))
            if o and d and o is not d and self._qt_progress is not None:
                t = max(0.0, min(1.0, float(self._qt_progress)))
                mx = o["x"] + (d["x"] - o["x"]) * t
                my = o["y"] + (d["y"] - o["y"]) * t
                sx, sy = self._sx(mx), self._sy(my)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(alpha(CYAN_B, 130), 2.0))
                p.drawEllipse(QPointF(sx, sy), 12, 12)
                p.setBrush(CYAN_B)
                p.setPen(QPen(QColor("#FFFFFF"), 1.4))
                p.drawEllipse(QPointF(sx, sy), 5.5, 5.5)
                draw_text(p, QRectF(sx - 32, sy + 16, 140, 18),
                          i18n.pick("我（估算）", "Me (estimated)"), font(11.0, 700), CYAN_B)
        # 当前位置（非跃迁中）蓝环「我」
        cur = by.get(str(self._current_id)) if self._current_id else None
        if cur and not self._qt_active:
            x, y = self._sx(cur["x"]), self._sy(cur["y"])
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(CYAN_B, 2.0))
            p.drawEllipse(QPointF(x, y), 11, 11)
            p.setPen(QPen(alpha(CYAN_B, 110), 1.0))
            p.drawEllipse(QPointF(x, y), 16, 16)
            draw_text(p, QRectF(x + 14, y + 6, 60, 18), "我", font(11.0, 700), CYAN_B)
        # 选中节点
        sel = by.get(str(self._selected)) if self._selected else None
        if sel and str(sel.get("id")) not in (str(self._origin_id), str(self._dest_id)):
            x, y = self._sx(sel["x"]), self._sy(sel["y"])
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#FFFFFF"), 1.4, Qt.DashLine))
            p.drawEllipse(QPointF(x, y), 13, 13)

        # 左上：量子路线文字
        if self._qt_active:
            # 起点可能在另一个星系（跨星系跃迁时画布显示目的地星系），按全局节点取名称。
            og = self._node_for_system(self._origin_id) if self._origin_id else None
            o = og[1] if og else None
            d = by.get(str(self._dest_id)) if self._dest_id else None
            txt = (f"量子跃迁中  {_node_label(o, '起点未收录')}  →  "
                   f"{_node_label(d, self._dest_name or '目的地未收录')}")
            f_r = font(12.0, 600)
            tw = T.text_w(f_r, txt)
            rr = QRectF(14, 12, tw + 24, 28)
            p.setPen(QPen(alpha(CYAN_B, 150), 1.0))
            p.setBrush(alpha(BG2, 230))
            p.drawRoundedRect(rr, 8, 8)
            draw_text(p, rr.adjusted(12, 0, -12, 0), txt, f_r, CYAN_B, elide=False)
            # 实时进度条（按剩余距离/初始距离插值；不是连续坐标）。
            if self._qt_progress is not None:
                t = max(0.0, min(1.0, float(self._qt_progress)))
                bar = QRectF(14, 52, 220, 6)
                p.setPen(Qt.NoPen)
                p.setBrush(alpha(CYAN_B, 45))
                p.drawRoundedRect(bar, 3, 3)
                p.setBrush(CYAN_B)
                p.drawRoundedRect(QRectF(14, 52, 220 * t, 6), 3, 3)
                draw_text(p, QRectF(242, 44, 90, 18), f"{t * 100:.1f}%",
                          font(11.0, 600), CYAN_B)

        # 左下角图例
        legend = [("天体", _KIND_COLOR["body"]), ("空间站", _KIND_COLOR["station"]),
                  ("拉格朗日点", _KIND_COLOR["lagrange"]), ("跃迁点", _KIND_COLOR["jump"]),
                  ("区域", _KIND_COLOR["area"])]
        lx, ly = 14, h - 114
        for i, (lb, c) in enumerate(legend):
            yy = ly + i * 19
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(QPointF(lx + 5, yy + 8), 3.8, 3.8)
            draw_text(p, QRectF(lx + 16, yy, 130, 16), lb, font(10.8), MUTED)
        # 右下角操作提示
        hint = "拖动平移 · 滚轮缩放 · 单击选中 · 双击聚焦 · 全图/定位"
        draw_text(p, QRectF(w - 360, h - 28, 346, 18), hint, font(10.5), DIM,
                  Qt.AlignRight | Qt.AlignVCenter)
        p.end()


class StarmapPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = {}
        for name in ("starmap_community.json", "starmap.json"):
            try:
                p = ASSETS / name
                if p.is_file():
                    raw = json.loads(p.read_text(encoding="utf-8"))
                    if raw and isinstance(next(iter(raw.values())), list):
                        self._data = raw
                        break
            except Exception:
                pass
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        title = QLabel("星图")
        title.setFont(font(15, 600))
        title.setStyleSheet("color:#7C99A8; letter-spacing:2px;")
        bar.addWidget(title)
        bar.addSpacing(6)
        self._btns = {}
        for k in ("stanton", "pyro", "nyx"):
            if k not in self._data and k not in _SYS_NAME:
                continue
            b = QPushButton(_sys_label(k))
            b.setCheckable(True)
            b.setFont(font(12.5, 500))
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(30)
            b.setStyleSheet(
                "QPushButton{background:#102836;border:1px solid #1C3A4A;border-radius:15px;color:#9FBBC9;padding:0 14px;}"
                "QPushButton:hover{border-color:#2A576C;color:#DCEBF2;}"
                "QPushButton:checked{background:rgba(27,155,181,64);border-color:#59DFFF;color:#59DFFF;}")
            b.clicked.connect(lambda _=False, kk=k: self._select(kk))
            self._btns[k] = b
            bar.addWidget(b)
        for text, fn in (("全图", lambda: self._action("fit")), ("定位", lambda: self._action("loc"))):
            b = QPushButton(text)
            b.setFont(font(12.0, 500))
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(30)
            b.setStyleSheet(
                "QPushButton{background:transparent;border:1px solid #2A576C;border-radius:15px;color:#9FBBC9;padding:0 12px;}"
                "QPushButton:hover{color:#DCEBF2;border-color:#59DFFF;}")
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索地点 / 英文 / 代码，回车定位")
        self.ed_search.setFont(font(12.0))
        self.ed_search.setFixedWidth(205)
        self.ed_search.setStyleSheet(
            "QLineEdit{background:#0B1E2B;border:1px solid #1C3A4A;border-radius:8px;color:#DCEBF2;padding:5px 9px;}"
            "QLineEdit:focus{border-color:#59DFFF;}")
        self.ed_search.textChanged.connect(self._on_search_changed)
        self.ed_search.returnPressed.connect(self._on_search_enter)
        bar.addWidget(self.ed_search)
        self.cmb_kind = QComboBox()
        self.cmb_kind.setFont(font(12.0))
        for text, key in (("全部类型", "all"), ("天体", "body"), ("空间站", "station"),
                          ("拉格朗日点", "lagrange"), ("跃迁点", "jump"), ("区域", "area")):
            self.cmb_kind.addItem(text, key)
        self.cmb_kind.setStyleSheet(
            "QComboBox{background:#0B1E2B;border:1px solid #1C3A4A;border-radius:8px;color:#DCEBF2;padding:4px 8px;}"
            "QComboBox QAbstractItemView{background:#0B1E2B;color:#DCEBF2;border:1px solid #1C3A4A;}")
        self.cmb_kind.currentIndexChanged.connect(
            lambda _: self.canvas.set_filter(self.cmb_kind.currentData()) if hasattr(self, "canvas") else None)
        bar.addWidget(self.cmb_kind)
        bar.addStretch(1)
        self.info = QLabel("")
        self.info.setFont(font(11.5))
        self.info.setStyleSheet("color:#7C99A8;")
        bar.addWidget(self.info)
        root.addLayout(bar)
        self.canvas = StarMapCanvas(self._data)
        self.canvas.on_select = self._on_select
        root.addWidget(self.canvas, 1)
        self.detail = QLabel("单击节点查看详情；量子跃迁中自动显示「起点 → 目的地」。")
        self.detail.setFont(font(11.5))
        self.detail.setStyleSheet("color:#9FBBC9;")
        self.detail.setWordWrap(True)
        root.addWidget(self.detail)
        self._note = QLabel()
        self._note.setFont(font(11.0))
        self._note.setWordWrap(True)
        self._note.setStyleSheet("color:#4D6B7A;")
        self._note_lang = None
        self._apply_note()
        root.addWidget(self._note)
        if self._data:
            self._select(self.canvas._system)
        self.update_frame(None)

    def _apply_note(self):
        self._note_lang = i18n.get_language()
        self._note.setText(i18n.pick(
            "星图坐标来自玩家社区公开导出的数据（284 节点/3 星系，仅作相对位置示意，非连续实时定位）。"
            "跃迁中的移动「我」是按遥测剩余距离/时长插值到航线上的估算位置，不是游戏连续坐标；"
            "起点/终点定位到已收录节点（星门目标会配对对应的跃迁点）。",
            "Star-map coordinates are publicly exported player-community data (284 nodes / 3 systems, "
            "relative positions only, not continuous live coordinates). The moving marker during "
            "quantum travel is interpolated along the route from telemetry remaining distance/time; "
            "it is an estimate, not continuous game coordinates. Origin/destination are matched to "
            "recorded nodes (gateway targets are paired with their jump point)."))

    def _select(self, key):
        if key not in self._data:
            return
        self.canvas.set_system(key)
        for k, b in self._btns.items():
            b.setChecked(k == self.canvas._system)
        self._refresh_info()

    def _action(self, what):
        if what == "fit":
            self.canvas.reset_view()
        elif what == "loc":
            # 如果当前定位节点在其他星系，先切系统
            self.canvas.locate_current()
            for k, b in self._btns.items():
                b.setChecked(k == self.canvas._system)
        self._refresh_info()

    def _on_select(self, n):
        if not n:
            self.detail.setText("未选中节点。滚动缩放/拖动平移，双击节点聚焦。")
            return
        x, y = n.get("x", 0), n.get("y", 0)
        lines = [f"选中：{_node_label(n) or n.get('id')}",
                 f"类型：{_kind_label(n.get('kind'))}",
                 f"英文：{n.get('en') or localization.english_name(n.get('zh') or '') or '—'}",
                 f"代码：{n.get('code') or '—'}",
                 f"ID：{n.get('id') or '—'}",
                 f"坐标：X {x:.3f} Gm / Y {y:.3f} Gm"]
        if str(n.get("id")) == str(self.canvas._current_id):
            lines.append("★ 这是遥测解析到的当前所在节点")
        if str(n.get("id")) == str(self.canvas._dest_id):
            lines.append("★ 这是当前量子跃迁目的地")
        self.detail.setText("  ·  ".join(lines))

    def _on_search_changed(self, text):
        n = self.canvas.set_search(text)
        if text.strip():
            self.detail.setText(f"搜索“{text.strip()}”：匹配 {n} 个地点（回车定位第一个）")

    def _on_search_enter(self):
        if not self.ed_search.text().strip():
            return
        if not self.canvas.focus_first_search(self.ed_search.text()):
            self.detail.setText(f"未找到“{self.ed_search.text().strip()}”")
        for k, b in self._btns.items():
            b.setChecked(k == self.canvas._system)
        self._refresh_info()

    def _refresh_info(self):
        ns = self.canvas._nodes()
        cur = self.canvas._by_id().get(str(self.canvas._current_id)) if self.canvas._current_id else None
        where = _node_label(cur, "—") if cur else "—"
        self.info.setText(f"{_sys_label(self.canvas._system)} · {len(ns)} 个地点 · 当前位置：{where}")
        for k, b in self._btns.items():
            b.setChecked(k == self.canvas._system)

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        if self._note_lang != i18n.get_language():
            self._apply_note()
        a = d.get("actor") or {}
        st = a.get("state") or {}
        loc = st.get("location") or {}
        hierarchy = loc.get("hierarchy") or []
        path = loc.get("path") or []
        v = d.get("vehicle") or {}
        qt = v.get("quantum_travel") or {}
        code = qt.get("state_code")
        if code is None:
            code = {"关闭": 1, "待机": 2, "校准中": 3, "跃迁中": 4, "冷却中": 5}.get(qt.get("state"), 0)
        # 跃迁开始时先冻结进入前的当前位置：同一帧 actor.location 可能已经变成目的地附近
        origin_before = None
        if code == 4 and not self.canvas._qt_active and self.canvas._current_id:
            origin_before = self.canvas._current_id
        self.canvas.set_location(hierarchy, path)
        self.canvas.set_quantum(qt, code, current_id=origin_before)
        self._refresh_info()
        if code == 4:
            dest = qt.get("destination") or self.canvas._dest_name or "—"
            extra = []
            prog = self.canvas._qt_progress
            if prog is not None and self.canvas._dest_id and self.canvas._origin_id:
                suffix = (i18n.pick("（自本次跟踪）", " (since tracking)")
                          if self.canvas._qt_total_source == "first-active" else "")
                extra.append(i18n.pick(f"进度 {prog * 100:.1f}%{suffix}",
                                       f"Progress {prog * 100:.1f}%{suffix}"))
            if qt.get("distance") is not None:
                dkm = float(qt.get("distance")) / 1000.0
                extra.append(i18n.pick(f"剩余 {dkm:,.1f} 公里", f"{dkm:,.1f} km remaining"))
            if qt.get("eta") is not None:
                extra.append(i18n.pick(f"ETA {T.fmt(qt.get('eta'), 1)} 秒",
                                       f"ETA {T.fmt(qt.get('eta'), 1)} s"))
            prefix = i18n.pick("量子跃迁中：", "Quantum travel: ")
            self.detail.setText(f"{prefix}{self._origin_label()} → {dest}    " + " · ".join(extra))
        elif a and self.detail.text().startswith("量子跃迁中"):
            self.detail.setText("单击节点查看详情；量子跃迁中自动显示「起点 → 目的地」。")

    def _origin_label(self):
        got = self.canvas._node_for_system(self.canvas._origin_id) if self.canvas._origin_id else None
        n = got[1] if got else None
        return (_node_label(n) or n.get("id")) if n else "起点未收录"
