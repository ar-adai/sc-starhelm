# -*- coding: utf-8 -*-
"""量子跃迁页：跃迁全程的专用全屏 UI（校准 → 跃迁 → 冷却）。

视觉参考社区项目 MERIDIAN 的量子过场，按本程序配色（深海军蓝 + 青/金）重新实现：
中央 ETA 环 + 逐秒滚动倒计时、汇聚箭头、星尘拖尾、底部剩余距离进度条。
数据全部来自官方遥测 vehicle.quantum_travel（目的地/剩余距离/ETA/校准/推进），
游戏在跃迁中会清空目的地，因此沿用星图页的「跃迁前记住」状态机。
"""
from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QFontMetricsF, QPainter, QPen,
                           QRadialGradient, QTransform)
from PySide6.QtWidgets import QWidget, QVBoxLayout

import i18n
from theme import (BG0, CYAN, CYAN_B, DIM, GOLD, GREEN, LINE, LINE_HI, MUTED, ORANGE, TEXT,
                   draw_text, font)

_DESIGN_W, _DESIGN_H = 1280.0, 800.0
RED_W = QColor("#F0507F")
PINK_IF = QColor("#F0507F")
_INT_DURATION = 2.9          # 中断过场时长（秒）


def _ease(x: float) -> float:
    """smoothstep 缓动。"""
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

_STATE_LABEL = {2: "待机", 3: "校准中", 4: "跃迁中", 5: "冷却中"}
# 跃迁流程中需要占据整页的两种状态（校准 + 跃迁）
ACTIVE_CODES = (3, 4)


def _fmt_dist(m) -> str:
    try:
        d = float(m)
    except (TypeError, ValueError):
        return "—"
    if d < 0:
        return "—"
    if d < 1000:
        return f"{d:.0f} m"
    km = d / 1000.0
    if km >= 1e6:                      # ≥ 100 万 km → 用 Gm（1 Gm = 100 万 km）
        return f"{km / 1e6:,.2f} Gm"
    if km >= 100000:
        return f"{km:,.0f} km"
    return f"{km:,.1f} km"


def _fmt_eta(sec) -> str:
    try:
        s = float(sec)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(s) or s < 0 or s >= 36000:
        return None
    s = int(math.ceil(s))
    return f"{s // 60:02d}:{s % 60:02d}"


class QuantumPage(QWidget):
    """全页量子跃迁场景。update_frame() 接收整帧；绘制全部自绘。

    两种模式：
    - travel（默认）：跃迁中的全屏 ETA 场景（校准/待机/冷却也在此显示）。
    - interrupt：量子中断过场（start_interrupt() 触发，动画结束后发 finished）。
    """

    finished = Signal()          # 中断过场播放完毕

    def __init__(self, parent=None):
        super().__init__(parent)
        self._qt: dict = {}
        self._has_vehicle = False
        self._fuel_pct = None
        self._mode = "travel"
        self._int_t0 = 0.0
        self._int_snap: dict = {}
        self._last_remaining = None
        self._coupled = None
        self._holo = None                # 当前舰船全息影（QPixmap，与飞船页同源）
        # 跃迁前记忆（游戏进入跃迁后会清空目的地/ETA）
        self._dest_name = ""
        self._dest_id = ""
        self._pre_total_m = None
        self._pre_total_eta = None
        self._active = False
        self._progress = None            # 0..1
        self._total_source = ""
        # 本地插值：帧间隔内 ETA 平滑倒计
        self._eta_base = None
        self._eta_at = 0.0
        self._clock = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        rng = random.Random(20270101)
        self._stars = [(rng.random(), rng.random(), 0.6 + 1.5 * rng.random() ** 2,
                        0.25 + 0.55 * rng.random(), rng.random() * 6.28) for _ in range(170)]
        self._dust = [{"a": rng.random() * math.tau, "r": 0.06 + 0.94 * rng.random(),
                       "v": 0.55 + 0.9 * rng.random(), "c": rng.random()} for _ in range(110)]

    def set_holo(self, pixmap):
        """主窗口同步当前识别到的舰影全息图（飞船页同一来源）。

        进度条沿水平方向、终点在右：全息图原生为船头朝上，这里顺时针转 90°
        让船头对准航线（指向目的地）。
        """
        if pixmap is not None and not pixmap.isNull():
            self._holo = pixmap.transformed(QTransform().rotate(90), Qt.SmoothTransformation)
        else:
            self._holo = pixmap
        self.update()

    # ------------------------------------------------------------------ data
    def update_frame(self, d: dict):
        v = d.get("vehicle") or {}
        self._has_vehicle = bool(v)
        fl = v.get("flight") or {}
        ins = fl.get("instruments") or {}
        self._fuel_pct = ins.get("quantum_fuel")
        _cm = (fl.get("settings") or {}).get("耦合模式")
        # 归一化帧的 IFCS 值是 {"active":..,"enabled":..} 字典；兼容字符串旧格式
        self._coupled = bool(_cm.get("active")) if isinstance(_cm, dict) else _cm == "启用中"
        qt = v.get("quantum_travel") or {}
        self._qt = qt
        try:
            code = int(qt.get("state_code") or 0)
        except (TypeError, ValueError):
            code = 0
        dest = str(qt.get("destination") or "").strip()
        dest_id = str(qt.get("destination_id") or "").strip()
        if dest or dest_id:
            if dest and dest != self._dest_name:
                self._dest_name = dest
            if dest_id and dest_id != self._dest_id:
                self._dest_id = dest_id
        elif not self._active and code != 3:
            self._dest_name = ""
            self._dest_id = ""

        if self._active and code not in ACTIVE_CODES:
            # 跃迁结束（待机/冷却/关闭）：清结算状态
            self._active = False
            self._progress = None
            self._pre_total_m = None
            self._pre_total_eta = None
            self._eta_base = None

        if not self._active and code in (2, 3):
            dist, eta = qt.get("distance"), qt.get("eta")
            if dist is not None:
                try:
                    dv = float(dist)
                    if dv > 0:
                        self._pre_total_m = dv
                except (TypeError, ValueError):
                    pass
            if eta is not None:
                try:
                    ev = float(eta)
                    if ev > 0:
                        self._pre_total_eta = ev
                except (TypeError, ValueError):
                    pass

        if code in ACTIVE_CODES and self._has_vehicle:
            if not self._active:
                self._active = True
                self._progress = 0.0 if self._pre_total_m else None
                self._total_source = "pre" if self._pre_total_m else ""
            total_m, total_eta = self._pre_total_m, self._pre_total_eta
            if total_m is None and qt.get("distance") is not None:
                try:
                    total_m = float(qt.get("distance"))
                    if total_m > 0:
                        self._pre_total_m = total_m
                        self._total_source = "first"
                except (TypeError, ValueError):
                    total_m = None
            if total_eta is None and qt.get("eta") is not None:
                try:
                    total_eta = float(qt.get("eta"))
                    if total_eta > 0:
                        self._pre_total_eta = total_eta
                except (TypeError, ValueError):
                    total_eta = None
            dist = qt.get("distance")
            if dist is not None:
                try:
                    dv = float(dist)
                    self._last_remaining = dv
                    if total_m and total_m > 0:
                        self._progress = max(0.0, min(1.0, 1.0 - dv / total_m))
                except (TypeError, ValueError):
                    pass
            elif qt.get("eta") is not None and total_eta:
                try:
                    ev = float(qt.get("eta"))
                    if ev >= 0 and total_eta > 0:
                        self._progress = max(0.0, min(1.0, 1.0 - ev / total_eta))
                except (TypeError, ValueError):
                    pass
            if qt.get("eta") is not None:
                try:
                    self._eta_base = float(qt.get("eta"))
                    self._eta_at = time.monotonic()
                except (TypeError, ValueError):
                    pass
        elif not self._active:
            self._eta_base = None
        # 中断界面持续显示，直到量子航行恢复：重新点亮跃迁（code 4）或再次充能
        # （状态仍报待机但 cal/spool 开始爬升）→ 切回跃迁全屏场景。
        if self._mode == "interrupt" and self._has_vehicle:
            recover = code == 4 or (code == 2 and ((qt.get("calibration") or 0) > 0.5 or (qt.get("spool") or 0) > 0.5))
            if recover:
                self._finish_interrupt()
        self._maybe_anim()
        self.update()

    def _maybe_anim(self):
        if self._mode == "interrupt":
            if self.isVisible() and not self._timer.isActive():
                self._timer.start()
            return
        code = 0
        try:
            code = int(self._qt.get("state_code") or 0)
        except (TypeError, ValueError):
            pass
        want = self.isVisible() and (code in (3, 4, 5) or self._eta_base is not None)
        if want and not self._timer.isActive():
            self._timer.start()
        elif not want and self._timer.isActive():
            self._timer.stop()

    def _tick(self):
        self._clock = time.monotonic()
        if self._mode == "interrupt":
            # 中断界面持续显示（直到量子航行恢复），定时器只负责动画刷新
            self.update()
            return
        if not self.isVisible():
            self._timer.stop()
            return
        self.update()
    # ------------------------------------------------------- interrupt scene
    def snapshot(self) -> dict:
        """捕获中断瞬间信息（目的地/剩余距离/进度/燃料/耦合状态）。"""
        return {
            "dest": self._dest_name,
            "remaining": self._last_remaining,
            "progress": self._progress,
            "fuel": self._fuel_pct,
            "coupled": self._coupled,
        }

    def start_interrupt(self, snap: dict | None = None):
        """进入中断模式：持续显示直到量子航行恢复（update_frame 检测恢复后退出）。"""
        self._int_snap = dict(snap or {})
        self._int_t0 = time.monotonic()
        self._mode = "interrupt"
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _finish_interrupt(self):
        """量子航行恢复 → 回到跃迁全屏场景（finished 仅用于清理主窗口标志）。"""
        self._mode = "travel"
        self._int_snap = {}
        self._maybe_anim()
        self.finished.emit()

    def _paint_interrupt(self, p, w, h):
        """量子中断常驻界面（对齐 MERIDIAN QT INTERRUPTED）：

        左侧：QUANTUM 标记 / 目标 / QT INTERRUPTED 大标题 / 剩余距离与虚线进度；
        右侧：双喇叭线框隧道——中部红色崩塌环 + "//" 断裂标记，两端管口呼吸旋转。
        持续显示直到量子航行恢复（update_frame 检测到跃迁/充能即切回跃迁场景）。
        """
        t = time.monotonic() - self._int_t0
        enter = min(1.0, t / 0.55)                     # 入场：0.55s 展开
        p.setOpacity(enter)

        snap = self._int_snap
        # ---- 顶部：量子跃迁标记 + 飞行模式 ----
        zx = w * 0.045
        p.setPen(QPen(QColor(RED_W), 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for dx0, dy0, dx1, dy1 in ((0, 18, 9, 0), (9, 0, 18, 18)):
            p.drawLine(QPointF(zx + dx0, 40 + dy0), QPointF(zx + dx1, 40 + dy1))
        draw_text(p, QRectF(zx + 26, 26, 220, 30), i18n.tr("量子跃迁"),
                  font(17, 650, spacing=3), QColor(TEXT), elide=False)
        coupled = bool(snap.get("coupled"))
        draw_text(p, QRectF(w * 0.55, 26, w * 0.41, 30),
                  "NAV / " + (i18n.tr("耦合") if coupled else i18n.tr("解耦")),
                  font(14, 600, digit=True, spacing=2.5), QColor(MUTED),
                  Qt.AlignRight | Qt.AlignVCenter)

        # ---- 目标行 ----
        dest = snap.get("dest") or "—"
        ty = h * 0.18
        draw_text(p, QRectF(zx, ty, 96, 24), "TARGET", font(13, 600, spacing=2.5), QColor(MUTED))
        p.setPen(QPen(QColor(MUTED), 1.4))
        p.drawLine(QPointF(zx + 100, ty + 12), QPointF(zx + 118, ty + 12))
        draw_text(p, QRectF(zx + 126, ty - 2, w * 0.44, 26), str(dest),
                  font(14.5, 650), QColor(RED_W))

        # ---- 大标题 QT / INTERRUPTED（按可用宽度自动缩字，不压隧道）----
        big = h * 0.15
        _adv = QFontMetricsF(font(big, 700, spacing=0.5)).horizontalAdvance("INTERRUPTED")
        _maxw = w * 0.52
        if _adv > _maxw:
            big = max(40.0, big * _maxw / _adv)
        draw_text(p, QRectF(zx - 4, ty + 34, w * 0.5, big * 1.05), "QT",
                  font(big, 700, digit=True, spacing=1.0), QColor(TEXT), elide=False)
        draw_text(p, QRectF(zx - 4, ty + 34 + big * 1.02, w * 0.62, big * 1.05),
                  "INTERRUPTED", font(big, 700, spacing=0.5), QColor(TEXT), elide=False)
        draw_text(p, QRectF(zx, ty + 44 + big * 2.02, 300, 24),
                  i18n.tr("量子中断"), font(13, 600, spacing=4), QColor(DIM))

        # ---- 右侧：双喇叭线框隧道（按剩余宽度定尺，不越界不压标题）----
        tcx, tcy = w * 0.775, h * 0.44
        R = max(56.0, min(h * 0.185, (w * 0.965 - tcx) / 2.1))
        self._paint_tunnel(p, tcx, tcy, R, t, enter)

        # ---- 底部：REMAINING + 虚线进度 ----
        by = h * 0.845
        rem = snap.get("remaining")
        draw_text(p, QRectF(zx, by - 44, 150, 26), "REMAINING",
                  font(13, 600, spacing=2.5), QColor(MUTED))
        draw_text(p, QRectF(zx + 152, by - 50, w * 0.5, 34), _fmt_dist(rem),
                  font(24, 700, digit=True), QColor(TEXT))
        prog = snap.get("progress")
        draw_text(p, QRectF(w - zx - 130, by - 50, 130, 34),
                  f"{max(0.0, min(1.0, float(prog or 0.0))) * 100:.0f}%",
                  font(24, 700, digit=True), QColor(TEXT),
                  Qt.AlignRight | Qt.AlignVCenter)
        # 虚线进度线：断点空心圆 + 红色双斜杠
        x0, x1, y = zx + 6, w - zx - 6, by + 8
        pen_d = QPen(QColor("#5A6B76"), 2.6, Qt.DashLine, Qt.RoundCap)
        pen_d.setDashPattern([5, 7])
        p.setPen(pen_d)
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#8FA0AB"))
        p.drawEllipse(QPointF(x1, y), 5.2, 5.2)
        if prog is not None:
            prog = max(0.0, min(1.0, float(prog)))
            ax = x0 + (x1 - x0) * (1.0 - prog)          # MERIDIAN：0% 在右端
            p.setPen(QPen(QColor(RED_W), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for sgn in (-1, 1):
                p.drawLine(QPointF(ax + sgn * 4, y - 9), QPointF(ax - sgn * 4, y + 9))
            p.setBrush(QColor(BG0))
            p.setPen(QPen(QColor(TEXT), 2.2))
            p.drawEllipse(QPointF(ax, y), 6.5, 6.5)
        p.setOpacity(1.0)

    def _paint_tunnel(self, p, cx, cy, R, t, enter):
        """双喇叭线框隧道：两端管口动画，中部红色崩塌。"""
        iso = min(1.0, t / 0.7)
        R *= 0.75 + 0.25 * iso
        # 外圈刻度环
        for i in range(48):
            a = i * math.tau / 48
            r1, r2 = R * 1.16, R * 1.16 + (7.0 if i % 4 == 0 else 3.5)
            c = QColor("#6B7C88")
            c.setAlphaF((0.55 if i % 4 == 0 else 0.3) * iso)
            p.setPen(QPen(c, 1.5 if i % 4 == 0 else 1.0))
            p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                       QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2))
        L = R * 1.05                    # 半管长
        throat_r = R * 0.16
        mouth_r = R * 0.92
        squash = 0.30
        lat_n, lon_n = 9, 12
        pts = {}
        for side in (-1, 1):
            # 纬线圆（从喉部到管口，指数外扩）
            for j in range(lat_n + 1):
                f = j / lat_n
                off = side * (R * 0.10 + f * L)
                breathe = 1.0 + 0.02 * math.sin(t * 2.1 + f * 3.0)
                r = (throat_r + (mouth_r - throat_r) * (f ** 1.75)) * breathe
                pts[(side, j)] = (off, r)
                acc = (j % 3 == 2)
                col = QColor(RED_W) if acc else QColor("#B8C4CC")
                col.setAlphaF((0.85 if acc else 0.5 + 0.35 * f) * iso)
                p.setPen(QPen(col, 1.8 if acc else 1.0))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx + off, cy), r, r * squash)
            # 经线：连接相邻纬线同角度点（背面暗、正面亮）
            for k in range(lon_n):
                a = k * math.tau / lon_n + 0.1 * math.sin(t * 0.8 + side)
                front = math.sin(a) < 0
                col = QColor("#E6EDF2") if front else QColor("#4E5C66")
                col.setAlphaF((0.75 if front else 0.4) * iso)
                p.setPen(QPen(col, 1.1 if front else 0.9))
                for j in range(lat_n):
                    o1, r1 = pts[(side, j)]
                    o2, r2 = pts[(side, j + 1)]
                    p.drawLine(QPointF(cx + o1 + r1 * math.cos(a), cy + r1 * squash * math.sin(a)),
                               QPointF(cx + o2 + r2 * math.cos(a), cy + r2 * squash * math.sin(a)))
            # 管口动画：白色管口环（旋转虚线 + 呼吸）
            mouth_pen = QPen(QColor("#DDE5EA"), 2.4, Qt.DashLine, Qt.RoundCap)
            mouth_pen.setDashPattern([10, 7])
            mouth_pen.setDashOffset(-t * 26 * side)
            oM, rM = pts[(side, lat_n)]
            col = QColor("#DDE5EA")
            col.setAlphaF(0.9 * iso)
            mouth_pen.setColor(col)
            p.setPen(mouth_pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx + oM, cy), rM, rM * squash)
            # 口部橙色高亮弧（旋转）
            sweep = (t * 1.4 * side) % math.tau
            p.setPen(QPen(QColor(ORANGE), 2.6, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(cx + oM - rM, cy - rM * squash, 2 * rM, 2 * rM * squash),
                      int(math.degrees(sweep) * 16), int(40 * 16))
        # ---- 中部红色崩塌：两颗红环相向收缩 + 中心辉光 + "//" 断裂标记 ----
        col_ring = QColor(RED_W)
        col_ring.setAlphaF(0.9 * iso)
        gap = R * 0.10 + R * 0.05 * math.sin(t * 3.0)   # 双环间距脉动
        for sgn in (-1, 1):
            r = R * 0.30 * (0.9 + 0.1 * math.sin(t * 4.0 + sgn))
            off = sgn * gap
            p.setPen(QPen(col_ring, 3.6))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx + off, cy), r, r * squash)
        # 中心辉光
        g = QRadialGradient(cx, cy, R * 0.30)
        gc = QColor(RED_W)
        gc.setAlphaF(int(255 * (0.16 + 0.08 * math.sin(t * 3.0)) * iso))
        g.setColorAt(0, gc)
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), R * 0.30, R * 0.30)
        # "//" 断裂标记（红，脉动）
        zz = 10 + 2.5 * math.sin(t * 5.0)
        p.setPen(QPen(QColor(RED_W), 4.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for sgn in (-1, 1):
            x0 = cx + sgn * zz * 0.9
            p.drawLine(QPointF(x0 + sgn * zz, cy - zz * 1.5), QPointF(x0 - sgn * zz, cy + zz * 1.5))

    # ----------------------------------------------------------------- paint

    # ----------------------------------------------------------------- paint
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), BG0)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor("#03090F"))
        grad.setColorAt(0.55, BG0)
        grad.setColorAt(1.0, QColor("#04101A"))
        p.fillRect(self.rect(), grad)
        if self._mode == "interrupt":
            self._paint_stars(p, w, h, False)
            self._paint_interrupt(p, w, h)
            p.end()
            return
        try:
            code = int(self._qt.get("state_code") or 0)
        except (TypeError, ValueError):
            code = 0
        travel = self._active and code == 4
        calib = self._active and code == 3
        self._paint_stars(p, w, h, travel or calib)
        if travel:
            self._paint_dust(p, w, h)

        cx, cy = w * 0.5, h * 0.43
        R = min(w, h) * 0.21
        self._paint_ring(p, cx, cy, R, code, travel, calib)
        self._paint_chevrons(p, w, cy, travel, calib)
        self._paint_header(p, w, h, code)
        self._paint_footer(p, w, h, code, travel, calib)
        p.end()

    def _paint_stars(self, p, w, h, active):
        t = self._clock
        p.setPen(Qt.NoPen)
        for x, y, sz, a, ph in self._stars:
            tw = a * (0.72 + 0.28 * math.sin(t * 1.7 + ph)) if active else a * 0.8
            c = QColor(210, 228, 240)
            c.setAlphaF(min(1.0, tw))
            r = sz * (1.0 + 0.4 * math.sin(t * 0.9 + ph)) if active else sz
            p.setBrush(c)
            p.drawEllipse(QPointF(x * w, y * h), r, r)

    def _paint_dust(self, p, w, h):
        """跃迁中的星尘拖尾：从中心向外加速的径向短线。"""
        dt = 0.033
        cx, cy = w * 0.5, h * 0.43
        rmax = math.hypot(w, h) * 0.62
        p.setPen(Qt.NoPen)
        for d in self._dust:
            accel = 0.22 + 0.78 * (d["r"] ** 1.6)
            d["r"] += dt * d["v"] * accel * 0.5
            if d["r"] >= 1.0:
                d["r"] = 0.05
            rr = d["r"] * rmax
            a = d["a"] + d["r"] * 0.25
            dx, dy = math.cos(a), math.sin(a)
            tail = 14 + 90 * d["r"] ** 1.7
            c = QColor(89, 223, 255) if d["c"] > 0.82 else (QColor(240, 80, 127) if d["c"] < 0.06 else QColor(214, 232, 240))
            c.setAlphaF(min(1.0, 0.10 + 0.62 * d["r"] ** 1.5))
            p.setPen(QPen(c, 1.0 + 1.6 * d["r"]))
            p.drawLine(QPointF(cx + dx * rr, cy + dy * rr),
                       QPointF(cx + dx * (rr + tail), cy + dy * (rr + tail)))
        p.setPen(Qt.NoPen)

    def _paint_ring(self, p, cx, cy, R, code, travel, calib):
        t = self._clock
        # 底环
        p.setPen(QPen(LINE, 9.0))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)
        # 旋转刻度（校准/跃迁中）
        if code in (3, 4):
            speed = 0.55 if travel else 0.22
            rot = (t * speed) % 1.0
            for i in range(24):
                a = math.tau * (i / 24.0) + rot * math.tau
                inner, outer = R + 12, R + 20 + (3.0 if i % 6 == 0 else 0.0)
                col = LINE_HI if i % 6 else (CYAN_B if travel else GOLD)
                col = QColor(col)
                col.setAlphaF(0.85 if i % 6 == 0 else 0.45)
                p.setPen(QPen(col, 1.6 if i % 6 else 2.2))
                p.drawLine(QPointF(cx + math.cos(a) * inner, cy + math.sin(a) * inner),
                           QPointF(cx + math.cos(a) * outer, cy + math.sin(a) * outer))
        # 进度弧
        if calib:
            pct = max(0.0, min(100.0, float(self._qt.get("calibration") or 0.0)))
            self._arc(p, cx, cy, R, pct / 100.0, GOLD, 10.0)
        elif travel:
            if self._progress is not None:
                self._arc(p, cx, cy, R, self._progress, CYAN_B, 10.0)
        elif code == 5:
            col = QColor(LINE_HI)
            col.setAlphaF(0.7)
            p.setPen(QPen(col, 9.0))
            p.drawEllipse(QPointF(cx, cy), R, R)

        # ---- 环内内容 ----
        top = cy - R * 0.62
        if not self._has_vehicle:
            draw_text(p, QRectF(cx - R, top, 2 * R, 44), "等待量子遥测",
                      font(17, 600), MUTED, Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
            draw_text(p, QRectF(cx - R, top + 46, 2 * R, 30),
                      "上船并设置量子目的地后，此页自动同步跃迁状态。",
                      font(12.5), DIM, Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
            return
        if self._dest_name:
            draw_text(p, QRectF(cx - R * 1.1, top, 2.2 * R, 40), self._dest_name,
                      font(21, 650, spacing=1.5), GOLD if calib else TEXT,
                      Qt.AlignHCenter | Qt.AlignVCenter)
        state_txt = _STATE_LABEL.get(code, self._qt.get("state") or "")
        if calib:
            pct = max(0.0, min(100.0, float(self._qt.get("calibration") or 0.0)))
            draw_text(p, QRectF(cx - R, cy - 44, 2 * R, 74), f"{pct:.0f}%",
                      font(54, 700, digit=True), GOLD, Qt.AlignHCenter | Qt.AlignVCenter)
            draw_text(p, QRectF(cx - R, cy + 34, 2 * R, 30),
                      i18n.tr("校准中") + " · " + i18n.tr("量子跃迁"),
                      font(13.5, 600, spacing=2.5), MUTED, Qt.AlignHCenter | Qt.AlignVCenter)
            spool = self._qt.get("spool")
            if spool is not None:
                draw_text(p, QRectF(cx - R, cy + 66, 2 * R, 26),
                          f"SP {float(spool):.0f}%", font(12, 500, digit=True), DIM,
                          Qt.AlignHCenter | Qt.AlignVCenter)
        elif travel:
            eta = self._interp_eta()
            shown = _fmt_eta(eta) if eta is not None else "--:--"
            self._paint_rolling_eta(p, cx, cy, eta)
            draw_text(p, QRectF(cx - R, cy + R * 0.42, 2 * R, 26),
                      i18n.tr("预计到达"), font(12.5, 600, spacing=2.5), MUTED,
                      Qt.AlignHCenter | Qt.AlignVCenter)
            draw_text(p, QRectF(cx - R * 1.2, cy + R * 0.42 + 28, 2.4 * R, 24),
                      f"{state_txt} · {i18n.tr('量子跃迁')}", font(12, 500, spacing=1.5),
                      QColor(CYAN_B), Qt.AlignHCenter | Qt.AlignVCenter)
        elif code == 5:
            draw_text(p, QRectF(cx - R, cy - 40, 2 * R, 70), state_txt,
                      font(34, 700, spacing=3), QColor(MUTED), Qt.AlignHCenter | Qt.AlignVCenter)
        elif code == 2:
            if self._dest_name:
                eta = self._qt.get("eta")
                if eta is not None:
                    draw_text(p, QRectF(cx - R, cy - 44, 2 * R, 74), _fmt_eta(eta) or "--:--",
                              font(54, 700, digit=True), CYAN_B, Qt.AlignHCenter | Qt.AlignVCenter)
                    draw_text(p, QRectF(cx - R, cy + 34, 2 * R, 28),
                              i18n.tr("已锁定目的地") + " · " + i18n.tr("等待跃迁"),
                              font(13, 600, spacing=2), MUTED, Qt.AlignHCenter | Qt.AlignVCenter)
                else:
                    draw_text(p, QRectF(cx - R, cy - 40, 2 * R, 70),
                              i18n.tr("已锁定目的地"),
                              font(26, 700, spacing=2.5), CYAN_B, Qt.AlignHCenter | Qt.AlignVCenter)
                    draw_text(p, QRectF(cx - R, cy + 36, 2 * R, 28),
                              i18n.tr("等待跃迁"), font(13, 600, spacing=2), MUTED,
                              Qt.AlignHCenter | Qt.AlignVCenter)
            else:
                draw_text(p, QRectF(cx - R, cy - 40, 2 * R, 70),
                          i18n.tr("未设定量子目的地"),
                          font(22, 650, spacing=2), MUTED, Qt.AlignHCenter | Qt.AlignVCenter)
                draw_text(p, QRectF(cx - R, cy + 36, 2 * R, 28),
                          i18n.tr("在游戏内星图选择目的地后自动同步"),
                          font(12.5), DIM, Qt.AlignHCenter | Qt.AlignVCenter)

    def _paint_rolling_eta(self, p, cx, cy, eta):
        """逐秒滚动倒计时：当前秒上移退场、下一秒自下方补入（参考 MERIDIAN）。"""
        H = 74.0
        rect = QRectF(cx - 150, cy - H / 2 - 6, 300, H)
        if eta is None or eta >= 36000:
            draw_text(p, rect, "--:--", font(58, 700, digit=True), DIM,
                      Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
            return
        cur = int(math.ceil(eta))
        frac = eta - (cur - 1)          # (0,1]：当前显示秒已流逝比例
        roll = 1.0 - frac               # 0→1 的滚动进度
        cur_s = f"{cur // 60:02d}:{cur % 60:02d}"
        nxt = max(0, cur - 1)
        nxt_s = f"{nxt // 60:02d}:{nxt % 60:02d}"
        f_big = font(58, 700, digit=True)
        p.save()
        p.setClipRect(rect)
        # 当前值上移退场
        c1 = QColor(CYAN_B)
        draw_text(p, rect.translated(0, -roll * H * 0.9), cur_s, f_big, c1,
                  Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
        # 下一值自下方补入
        c2 = QColor(CYAN_B)
        c2.setAlphaF(max(0.0, 1.0 - roll * 1.4))
        draw_text(p, rect.translated(0, (1.0 - roll) * H * 0.9), nxt_s, f_big, c2,
                  Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
        p.restore()

    def _interp_eta(self):
        if self._eta_base is None:
            return None
        try:
            e = float(self._eta_base) - (time.monotonic() - self._eta_at)
        except (TypeError, ValueError):
            return None
        return max(0.0, e)

    def _paint_chevrons(self, p, w, cy, travel, calib):
        """两侧向心箭头：跃迁中脉动，校准中静态微亮。"""
        if not (travel or calib):
            return
        t = self._clock
        cx = w * 0.5
        span = min(w * 0.30, 300)
        for side in (-1, 1):
            base_x = cx + side * span
            for i in range(3):
                x0 = base_x + side * (i * 26)
                if travel:
                    alpha = 0.16 + 0.62 * max(0.0, math.sin(t * 4.2 - i * 0.85))
                else:
                    alpha = 0.14 + 0.1 * math.sin(t * 1.6 - i * 0.8)
                c = QColor(CYAN_B if travel else GOLD)
                c.setAlphaF(max(0.0, min(1.0, alpha)))
                p.setPen(QPen(c, 4.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                tip = 13
                for dy in (-16, 16):
                    p.drawLine(QPointF(x0, cy + dy), QPointF(x0 - side * tip, cy))

    def _paint_header(self, p, w, h, code):
        x, y = w * 0.045, h * 0.06
        # 状态点
        if code in (3, 4, 5):
            pulse = 0.5 + 0.5 * math.sin(self._clock * (5.0 if code == 4 else 2.0))
        else:
            pulse = 0.5
        col = {3: GOLD, 4: CYAN_B, 5: MUTED}.get(code, DIM)
        c = QColor(col)
        c.setAlphaF(0.35 + 0.65 * pulse)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(x + 6, y + 13), 6, 6)
        draw_text(p, QRectF(x + 24, y, 220, 28), i18n.tr("量子跃迁"),
                  font(17, 650, spacing=2.5), TEXT, elide=False)
        st = _STATE_LABEL.get(code, self._qt.get("state") or "—")
        draw_text(p, QRectF(x + 24, y + 30, 220, 24), st,
                  font(13, 600, spacing=2), col, elide=False)
        # 量子燃料
        if self._fuel_pct is not None:
            try:
                fp = float(self._fuel_pct)
            except (TypeError, ValueError):
                fp = None
            if fp is not None:
                cc = QColor(GREEN if fp > 25 else (GOLD if fp > 10 else RED_W))
                draw_text(p, QRectF(x + 24, y + 56, 260, 22),
                          f"{i18n.tr('量子燃料')} {fp:.1f}%",
                          font(12.5, 600, digit=True), cc, elide=False)
        # 右上：数据来源注记
        draw_text(p, QRectF(w - 330, y + 4, 300, 22),
                  "SC Telemetry · quantum_travel", font(10.5, 500, digit=True), DIM,
                  Qt.AlignRight | Qt.AlignVCenter)

    def _paint_footer(self, p, w, h, code, travel, calib):
        bar_w = min(w * 0.62, 760)
        x0, x1 = (w - bar_w) / 2, (w + bar_w) / 2
        y = h * 0.855
        qt = self._qt
        if travel:
            remaining = qt.get("distance")
            if remaining is None and self._pre_total_m is not None and self._progress is not None:
                remaining = max(0.0, self._pre_total_m * (1.0 - self._progress))
            prog = self._progress
        elif calib:
            remaining = qt.get("distance")
            try:
                prog = max(0.0, min(1.0, float(qt.get("calibration") or 0.0) / 100.0))
            except (TypeError, ValueError):
                prog = None
        else:
            remaining, prog = None, None
        # 左：剩余距离；右：百分比
        col = CYAN_B if travel else GOLD
        draw_text(p, QRectF(x0, y - 40, bar_w * 0.5, 24),
                  f"{i18n.tr('剩余')}  {_fmt_dist(remaining)}" if remaining is not None
                  else (i18n.tr("剩余距离") if travel or calib else " "),
                  font(13.5, 600, digit=True), TEXT, Qt.AlignLeft | Qt.AlignVCenter)
        if prog is not None:
            draw_text(p, QRectF(x1 - bar_w * 0.3, y - 40, bar_w * 0.3, 24),
                      f"{prog * 100:.0f}%", font(15, 700, digit=True), col,
                      Qt.AlignRight | Qt.AlignVCenter)
        # 进度线
        p.setPen(QPen(LINE, 4.6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        if prog is not None:
            ax = x0 + (x1 - x0) * max(0.0, min(1.0, prog))
            g = QLinearGradient(x0, y, x1, y)
            c0 = QColor(GOLD if calib else CYAN)
            c1 = QColor(GOLD if calib else CYAN_B)
            g.setColorAt(0, c0)
            g.setColorAt(1, c1)
            p.setPen(QPen(c1 if calib else QColor(CYAN_B), 4.6, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y), QPointF(ax, y))
            # 端点：当前舰船全息影（飞船页识别到的同一模型）；无舰影时回退圆点
            hc = QColor(GOLD if calib else CYAN_B)
            pix = self._holo
            if pix is not None and not pix.isNull():
                hh = 56.0
                iw, ih = pix.width(), pix.height()
                scale = hh / ih if ih else 1.0
                dw, dh = iw * scale, hh
                rg = QRadialGradient(ax, y, dh * 0.85)
                hc.setAlphaF(0.30)
                rg.setColorAt(0, hc)
                rg.setColorAt(1, QColor(0, 0, 0, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(rg))
                p.drawEllipse(QPointF(ax, y), dh * 0.85, dh * 0.85)
                p.setOpacity(0.95)
                p.drawPixmap(QRectF(ax - dw / 2, y - dh / 2, dw, dh).toRect(), pix)
                p.setOpacity(1.0)
            else:
                rg = QRadialGradient(ax, y, 16)
                hc.setAlphaF(0.35)
                rg.setColorAt(0, hc)
                rg.setColorAt(1, QColor(0, 0, 0, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(rg))
                p.drawEllipse(QPointF(ax, y), 16, 16)
                p.setBrush(QColor(GOLD if calib else CYAN_B))
                p.drawEllipse(QPointF(ax, y), 6.5, 6.5)
            # 起点小点
            p.setBrush(QColor(MUTED))
            p.drawEllipse(QPointF(x0, y), 4.0, 4.0)
        elif travel or calib:
            draw_text(p, QRectF(x0, y - 6, bar_w, 22), i18n.tr("等待遥测数据"),
                      font(12), DIM, Qt.AlignHCenter | Qt.AlignVCenter)

    def _arc(self, p, cx, cy, R, frac, color, width):
        frac = max(0.0, min(1.0, frac))
        if frac <= 0:
            return
        pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        start = 90 * 16
        span = int(-360 * 16 * frac)
        rect = QRectF(cx - R, cy - R, 2 * R, 2 * R)
        p.drawArc(rect, start, span)


# ===========================================================================
# 飞船页内嵌「量子充能」动画（参考 MERIDIAN 的螺旋环充能效果）
# ===========================================================================
class QuantumCharge(QWidget):
    """螺旋环充能动画：校准时高速旋转增亮，待机慢转，冷却/关闭暗淡。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code = 0
        self._calib = 0.0
        self._spool = 0.0
        self._clock = time.monotonic()
        rng = random.Random(77)
        self._rings = [{"off": rng.random() * math.tau, "w": 0.85 + 0.75 * rng.random(),
                        "acc": rng.random(), "tilt": rng.random() * math.tau}
                       for _ in range(15)]
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def set_state(self, code: int, calib, spool):
        self._code = code
        try:
            self._calib = max(0.0, min(100.0, float(calib or 0.0)))
            self._spool = max(0.0, min(100.0, float(spool or 0.0)))
        except (TypeError, ValueError):
            self._calib = self._spool = 0.0
        # 只在充能/校准时旋转（code 3 = 充能中映射）；待机/跃迁/冷却均静止
        want = self.isVisible() and code == 3
        if want and not self._timer.isActive():
            self._timer.start()
        elif not want and self._timer.isActive():
            self._timer.stop()
        self.update()

    def _tick(self):
        if not self.isVisible():
            self._timer.stop()
            return
        self._clock = time.monotonic()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        R = min(w, h) * 0.40
        t = self._clock
        calib_mode = self._code == 3
        if calib_mode:
            speed, base_a = 1.9, 0.30
        elif self._code == 4:
            speed, base_a = 2.6, 0.34
        elif self._code == 5:
            speed, base_a = 0.4, 0.10
        else:
            speed, base_a = 0.55, 0.14
        boost = 0.5 + 0.5 * (self._calib / 100.0) if calib_mode else 1.0
        p.setPen(Qt.NoPen)
        for i, rg in enumerate(self._rings):
            ph = t * rg["w"] * speed + rg["off"]
            squash = math.sin(ph)                       # -1..1：环在水平/垂直间翻转
            rot = rg["tilt"] + ph * 0.5                 # 平面内旋转
            rx, ry = R, R * max(0.12, abs(squash))
            bright = 0.35 + 0.4 * abs(squash) * boost
            acc = rg["acc"]
            if acc > 0.86:
                col = QColor(GOLD if calib_mode else CYAN_B)
                col.setAlphaF(min(1.0, (0.55 + 0.4 * abs(squash)) * boost * (base_a / 0.14)))
            elif acc < 0.08:
                col = QColor(RED_W) if calib_mode else QColor(214, 232, 240)
                col.setAlphaF(0.5 * boost)
            else:
                col = QColor(214, 232, 240)
                col.setAlphaF(min(1.0, bright * (base_a / 0.14)))
            p.setPen(QPen(col, 1.25 if acc < 0.86 else 1.7))
            p.save()
            p.translate(cx, cy)
            p.rotate(math.degrees(rot))
            p.drawEllipse(QPointF(0, 0), rx, ry)
            p.restore()
        # 中央亮点（校准时随进度增亮并放大）
        core_r = R * (0.10 + 0.05 * math.sin(t * 3.0)) * (1.15 if calib_mode else 1.0)
        g = QRadialGradient(cx, cy, core_r * 3)
        hot = QColor(GOLD if calib_mode else CYAN_B)
        hot.setAlphaF(0.9 if calib_mode else 0.55)
        g.setColorAt(0, hot)
        g.setColorAt(0.45, QColor(hot.red(), hot.green(), hot.blue(), 90))
        g.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(g))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), core_r * 3, core_r * 3)
        p.setBrush(hot)
        p.drawEllipse(QPointF(cx, cy), core_r * 0.45, core_r * 0.45)
        p.end()


class ChargeBars(QWidget):
    """SPOOL / CALIBRATION 双进度条（校准阶段显示）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._spool = None
        self._calib = None
        self.setMinimumHeight(44)

    def set_values(self, spool, calib):
        self._spool = spool
        self._calib = calib
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        rows = []
        if self._spool is not None:
            rows.append(("SPOOL", self._spool, QColor(CYAN_B)))
        if self._calib is not None:
            rows.append(("CALIBRATION", self._calib, QColor(GOLD)))
        if not rows:
            draw_text(p, QRectF(0, 0, w, h), i18n.tr("等待遥测数据"),
                      font(11.5), QColor(DIM), Qt.AlignVCenter)
            p.end()
            return
        rh = min(20.0, h / len(rows))
        for i, (label, val, col) in enumerate(rows):
            try:
                v = max(0.0, min(100.0, float(val or 0.0)))
            except (TypeError, ValueError):
                v = 0.0
            y = i * rh
            lw = 78.0
            draw_text(p, QRectF(0, y, lw, rh), label, font(10.5, 600, digit=True, spacing=1.2),
                      QColor(MUTED), Qt.AlignLeft | Qt.AlignVCenter)
            bx0, bx1 = lw + 6, w - 40
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(LINE))
            bg = QColor(LINE)
            bg.setAlphaF(0.9)
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(bx0, y + rh / 2 - 3.5, bx1 - bx0, 7), 3.5, 3.5)
            if v > 0:
                p.setBrush(col)
                p.drawRoundedRect(QRectF(bx0, y + rh / 2 - 3.5, max(4.0, (bx1 - bx0) * v / 100.0), 7),
                                  3.5, 3.5)
            draw_text(p, QRectF(w - 38, y, 38, rh), f"{v:.0f}%",
                      font(11, 700, digit=True), col, Qt.AlignRight | Qt.AlignVCenter)
        p.end()
