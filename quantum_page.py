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
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget, QVBoxLayout

import i18n
from theme import BG0, CYAN, CYAN_B, DIM, GOLD, GREEN, LINE, LINE_HI, MUTED, TEXT, draw_text, font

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

    # ------------------------------------------------------------------ data
    def update_frame(self, d: dict):
        v = d.get("vehicle") or {}
        self._has_vehicle = bool(v)
        ins = (v.get("flight") or {}).get("instruments") or {}
        self._fuel_pct = ins.get("quantum_fuel")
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
            # 中断过场必须收尾，不依赖页面可见性（离屏/隐藏环境也要能结束）
            if time.monotonic() - self._int_t0 >= _INT_DURATION:
                self._finish_interrupt()
            else:
                self.update()
            return
        if not self.isVisible():
            self._timer.stop()
            return
        self.update()
    # ------------------------------------------------------- interrupt scene
    def snapshot(self) -> dict:
        """捕获中断瞬间信息（目的地/剩余距离/进度/燃料）。"""
        return {
            "dest": self._dest_name,
            "remaining": self._last_remaining,
            "progress": self._progress,
            "fuel": self._fuel_pct,
        }

    def start_interrupt(self, snap: dict | None = None):
        """进入中断过场模式：播放 2.9s 动画后自动发 finished。"""
        self._int_snap = dict(snap or {})
        self._int_t0 = time.monotonic()
        self._mode = "interrupt"
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _finish_interrupt(self):
        self._mode = "travel"
        self._int_snap = {}
        self._maybe_anim()
        self.finished.emit()

    def _paint_interrupt(self, p, w, h):
        t = time.monotonic() - self._int_t0
        u = t / _INT_DURATION
        fade_out = 1.0 if u < 0.78 else max(0.0, 1.0 - (u - 0.78) / 0.22)
        rise = min(1.0, t / 0.55)
        cx, cy = w * 0.5, h * 0.44

        # 收缩的虚线环（0~1.1s 从大到小收拢，随后呼吸脉动）
        ring_t = min(1.0, t / 1.1)
        R = min(w, h) * (0.30 - 0.135 * _ease(ring_t)) + (2.5 if t > 1.1 else 0.0)
        pulse = 1.0 + (0.02 * math.sin(t * 6.0) if t > 1.1 else 0.0)
        R *= pulse
        dash_n, rot = 26, t * 1.35
        pen = QPen(QColor(RED_W), 3.0, Qt.DashLine, Qt.RoundCap)
        pen.setDashPattern([0.28, 0.16])
        c = QColor(RED_W)
        c.setAlphaF(int(255 * fade_out) / 255.0)
        pen.setColor(c)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)
        # 内圈反向旋转的细环
        c2 = QColor(PINK_IF)
        c2.setAlphaF(0.35 * fade_out)
        p.setPen(QPen(c2, 1.4, Qt.DashLine))
        p.drawEllipse(QPointF(cx, cy), R * 0.72, R * 0.72)

        # 标题：量子中断
        ty = cy - R - 46 + (1.0 - rise) * 26
        p.setOpacity(fade_out)
        draw_text(p, QRectF(0, ty, w, 64), i18n.tr("量子中断"),
                  font(40, 700, spacing=6), RED_W, Qt.AlignHCenter | Qt.AlignVCenter,
                  elide=False)
        draw_text(p, QRectF(0, ty + 66, w, 26), "QUANTUM  INTERRUPTED",
                  font(13, 600, digit=True, spacing=5), QColor(MUTED),
                  Qt.AlignHCenter | Qt.AlignVCenter, elide=False)
        # 目的地
        dest = self._int_snap.get("dest") or ""
        if dest:
            draw_text(p, QRectF(0, cy - 34, w, 34), dest, font(19, 650, spacing=1.5),
                      QColor(TEXT), Qt.AlignHCenter | Qt.AlignVCenter)

        # 中央：中断时剩余距离
        rem = self._int_snap.get("remaining")
        draw_text(p, QRectF(0, cy + 6, w, 56), _fmt_dist(rem),
                  font(40, 700, digit=True), QColor(TEXT), Qt.AlignHCenter | Qt.AlignVCenter,
                  elide=False)
        draw_text(p, QRectF(0, cy + 64, w, 24), i18n.tr("中断时剩余"),
                  font(12.5, 600, spacing=2.5), QColor(MUTED), Qt.AlignHCenter | Qt.AlignVCenter)
        draw_text(p, QRectF(0, cy + 92, w, 22),
                  i18n.tr("跃迁已被中断，驱动器重新校准后可再次跃迁。"),
                  font(12), QColor(DIM), Qt.AlignHCenter | Qt.AlignVCenter)
        p.setOpacity(1.0)

        # 底部路线条：在断点处分裂（实线已走段 + 虚线断口 + 空心断点）
        bar_w = min(w * 0.56, 680)
        x0, x1 = (w - bar_w) / 2, (w + bar_w) / 2
        y = h * 0.82
        prog = self._int_snap.get("progress")
        p.setOpacity(fade_out)
        p.setPen(QPen(QColor(LINE_HI), 4.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        if prog is not None:
            prog = max(0.0, min(1.0, float(prog)))
            ax = x0 + (x1 - x0) * prog
            p.setPen(QPen(QColor(CYAN_B), 4.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y), QPointF(ax, y))
            # 断口虚线
            pen_d = QPen(QColor(RED_W), 3.2, Qt.DashLine, Qt.RoundCap)
            pen_d.setDashPattern([5, 6])
            p.setPen(pen_d)
            p.drawLine(QPointF(ax + 9, y), QPointF(x1, y))
            # 实心已走端 + 空心断点
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(CYAN_B))
            p.drawEllipse(QPointF(ax, y), 6.5, 6.5)
            p.setBrush(BG0)
            p.setPen(QPen(QColor(RED_W), 3.0))
            p.drawEllipse(QPointF(ax, y), 9.5, 9.5)
            draw_text(p, QRectF(x0, y - 38, bar_w * 0.6, 24),
                      f"{i18n.tr('中断时剩余')}  {_fmt_dist(rem)}",
                      font(13, 600, digit=True), QColor(TEXT), Qt.AlignLeft | Qt.AlignVCenter)
            draw_text(p, QRectF(x1 - bar_w * 0.3, y - 38, bar_w * 0.3, 24),
                      f"{prog * 100:.0f}%", font(14, 700, digit=True), QColor(RED_W),
                      Qt.AlignRight | Qt.AlignVCenter)
        p.setOpacity(1.0)
        if u >= 1.0:
            self._finish_interrupt()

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
            # 端点光晕 + 实心点
            rg = QRadialGradient(ax, y, 16)
            hc = QColor(GOLD if calib else CYAN_B)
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
    """飞船页内嵌「量子充能」拨盘（对齐 MERIDIAN prepDial 的行为）：

    - 校准中（未锁定）：环旋转、径向刻线随进度向内收拢、十字线长出；
    - SPOOL 与 CALIBRATION 都 ≥99.5%（锁定）：动画完全静止，收拢成静态锁定准星；
    - 待机/跃迁/冷却/关闭：静态显示（跃迁中会自动切全屏页，此处只是安静回显）。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code = 0
        self._calib = 0.0
        self._spool = 0.0
        self._has_data = False
        self._clock = time.monotonic()
        rng = random.Random(77)
        self._rings = [{"off": rng.random() * math.tau, "w": 0.85 + 0.75 * rng.random(),
                        "acc": rng.random(), "tilt": rng.random() * math.tau}
                       for _ in range(13)]
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)

    def set_state(self, code: int, calib, spool):
        self._code = code
        self._has_data = code > 0
        try:
            self._calib = max(0.0, min(100.0, float(calib or 0.0)))
            self._spool = max(0.0, min(100.0, float(spool or 0.0)))
        except (TypeError, ValueError):
            self._calib = self._spool = 0.0
        # 只有「校准中且尚未锁定」才需要动画；锁定后完全静止（对齐 MERIDIAN）
        locked = min(self._calib, self._spool) >= 99.5
        want = self.isVisible() and code == 3 and not locked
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

    # ---- 绘制 ------------------------------------------------------------
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        R = min(w, h) * 0.40
        t = self._clock
        code = self._code
        lock = min(self._calib, self._spool) / 100.0
        calib_mode = code == 3 and lock < 0.995
        accent = QColor(GOLD) if (code == 3 or (code == 2 and lock >= 0.995)) else QColor(CYAN_B)

        if calib_mode:
            # ---- 校准中：旋转环 + 向内收拢的径向刻线（对齐 prepDial 的收拢感）----
            for i, rg in enumerate(self._rings):
                ph = t * rg["w"] * 1.9 + rg["off"]
                squash = math.sin(ph)
                rot = rg["tilt"] + ph * 0.5
                rx, ry = R, R * max(0.12, abs(squash))
                acc = rg["acc"]
                if acc > 0.85:
                    col = QColor(GOLD)
                    col.setAlphaF(0.55 + 0.4 * abs(squash))
                elif acc < 0.08:
                    col = QColor(RED_W)
                    col.setAlphaF(0.5)
                else:
                    col = QColor(214, 232, 240)
                    col.setAlphaF(0.22 + 0.38 * abs(squash) * (0.5 + 0.5 * lock))
                p.setPen(QPen(col, 1.25 if acc < 0.85 else 1.7))
                p.save()
                p.translate(cx, cy)
                p.rotate(math.degrees(rot))
                p.drawEllipse(QPointF(0, 0), rx, ry)
                p.restore()
        else:
            # ---- 静态基底：淡外圈（待机/冷却/关闭/跃迁回显）----
            base = QColor(LINE_HI) if code in (2, 4) else QColor(LINE)
            base.setAlphaF(0.55 if code in (2, 4) else 0.4)
            p.setPen(QPen(base, 1.3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), R, R)

        # ---- MERIDIAN prepDial：4 根径向刻线 + 十字线 + 中心点，随 lock 收拢 ----
        stage = R * 1.06
        inner = stage * (0.985 - 0.10 * lock)     # 校准推进时刻线向内收拢
        outer = stage * (1.115 - 0.155 * lock)
        p.setPen(QPen(accent if calib_mode or lock >= 0.995 else QColor(MUTED), 2.4, Qt.SolidLine, Qt.RoundCap))
        for j in range(4):
            a = j * math.pi / 2
            p.drawLine(QPointF(cx + math.cos(a) * inner, cy + math.sin(a) * inner),
                       QPointF(cx + math.cos(a) * outer, cy + math.sin(a) * outer))
        # 十字线：锁定时长出（MERIDIAN: r = 10 + 16*lock）
        cr = R * (0.10 + 0.28 * lock)
        cc = QColor(accent) if lock >= 0.995 else QColor(TEXT)
        cc.setAlphaF(0.9 if lock >= 0.995 else 0.45)
        p.setPen(QPen(cc, 1.8))
        p.drawLine(QPointF(cx - cr, cy), QPointF(cx + cr, cy))
        p.drawLine(QPointF(cx, cy - cr), QPointF(cx, cy + cr))
        # 中心：暗底点 + 亮核心（MERIDIAN: dot 10 BG + dot 6 SIGNAL）
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(BG0))
        p.drawEllipse(QPointF(cx, cy), R * 0.085, R * 0.085)
        p.setBrush(accent)
        p.drawEllipse(QPointF(cx, cy), R * (0.045 + 0.02 * lock), R * (0.045 + 0.02 * lock))
        # 未锁定时保留推进弧（MERIDIAN: radius 22-6*sp，锁定即消失）
        if code == 3 and lock < 0.995:
            p.setPen(QPen(QColor(GOLD), 1.65))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), R * (0.20 - 0.055 * self._spool / 100.0),
                          R * (0.20 - 0.055 * self._spool / 100.0))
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
