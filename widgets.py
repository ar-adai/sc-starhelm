# -*- coding: utf-8 -*-
"""星枢自绘控件：汽车式指针仪表、弧形护盾、航向罗盘、状态条等。"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, QPropertyAnimation, QEasingCurve, Property
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient,
                           QRadialGradient, QPolygonF, QFontMetricsF)
from PySide6.QtWidgets import QWidget

import theme as T
import i18n
from theme import (BG0, BG1, BG2, BG3, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED, CREAM,
                   PURPLE, PINK, GREEN, TEXT, MUTED, DIM, alpha, mix, font, draw_text, paint_chip,
                   paint_bar)


# ===========================================================================
# 汽车式指针仪表
# ===========================================================================
class AnalogGauge(QWidget):
    """270° 扫角指针仪表：刻度、色区、发光指针、数字读数，数值变化带平滑过渡。"""

    def __init__(self, title: str, unit: str, vmax: float = 100.0, vmin: float = 0.0,
                 decimals: int = 0, zones: list | None = None, major_div: float = 0.0,
                 parent=None, accent: QColor = CYAN_B, note: str = "", icon: str = "",
                 caption: str = "", dial_scale: float = 1.0, title_below: bool = False):
        super().__init__(parent)
        self.title, self.unit = title, unit
        self.vmin, self.vmax = float(vmin), float(vmax)
        self.decimals = decimals
        self.zone_list = zones or []
        self.major_step = major_div
        self.accent = accent
        self.note = note
        self.icon = icon          # "" | "fuel" | "quantum"：表盘外沿的小油箱标志
        self.caption = caption    # 保留字段（旧版注记已不再画进表盘）
        self.dial_scale = float(dial_scale)   # 表盘相对控件的视觉比例（燃油表按汽车小表缩小）
        self.title_below = bool(title_below)   # 名称放到表盘下方，而不是叠在刻度内
        T.register_repaint(self)
        self._raw = None      # 最近一帧真实值（None = 无数据）
        self._shown = None    # 平滑后的显示值
        self._peak = None
        self._scu_cur = None  # 燃油表数字读数：当前 SCU
        self._scu_cap = None  # 燃油表数字读数：油箱容量 SCU
        self._tick_t = 0
        self.setMinimumSize(150, 150)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start()

    # -- 数据接口 ---------------------------------------------------------
    def set_value(self, v, peak: bool = False):
        if v is None:
            self._raw = None
            self._shown = None
            self._peak = None
            self._scu_cur = None
            self._scu_cap = None
            self.update()
            return
        v = float(v)
        if self._raw is None:
            self._shown = v
        self._raw = v
        if peak:
            self._peak = v if self._peak is None else max(self._peak, v)
        self.update()

    def set_fuel_scu(self, cur, cap):
        """燃油表数字读数（SCU）：未知传 None，不用百分比或 0 编造。

        小油箱（容量 < 10 SCU）保留 3 位小数显示，大油箱 2 位；当前/容量精度一致。
        """
        self._scu_cur = float(cur) if cur is not None else None
        self._scu_cap = float(cap) if cap is not None else None
        self.update()

    def value(self):
        return self._raw

    def _target_frac(self) -> float:
        if self._raw is None:
            return 0.0
        return max(0.0, min(1.0, (self._raw - self.vmin) / (self.vmax - self.vmin)))

    def _on_tick(self):
        if self._raw is None:
            return
        t = self._target_frac() * (self.vmax - self.vmin) + self.vmin
        cur = self._shown if self._shown is not None else t
        d = t - cur
        if abs(d) < (self.vmax - self.vmin) * 0.0015:
            self._shown = t
            return
        self._shown = cur + d * 0.28
        self.update()

    @staticmethod
    def _pol(cx, cy, r, deg):
        a = math.radians(deg)
        return QPointF(cx + r * math.cos(a), cy - r * math.sin(a))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        # 底部留给表盘外注记；名称移到下方时再为“名称 + 油箱读数”两行留出空间。
        footer_h = 18.0
        if self.title_below:
            footer_h = 36.0 if self.icon else 34.0
        cx, cy = w / 2.0, (h - footer_h) / 2.0 + 2.0
        R = ((min(w, h - footer_h)) / 2.0 - 4.0) * self.dial_scale
        if self.icon and not self.title_below:
            # 旧布局：把表盘适当缩小，为表盘下方的「油箱图标 + SCU 读数」留出空间。
            R = min(R, max(22.0, h - 32.0 - cy))
        A0, SWEEP = 225.0, 270.0

        # 盘面底
        g = QRadialGradient(cx, cy - R * 0.15, R * 1.05)
        g.setColorAt(0.0, QColor("#12303F"))
        g.setColorAt(0.62, QColor("#0B1E2B"))
        g.setColorAt(1.0, QColor("#07131C"))
        p.setPen(QPen(QColor("#1E4254"), 1.4))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), R, R)

        # 外圈刻度弧（270°）
        ring_r = R * 0.90
        pen = QPen(QColor("#14313F"), R * 0.055)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        rect = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
        p.drawArc(rect, int(A0 * 16), int(-SWEEP * 16))

        # 色区弧段
        for f0, f1, col in self.zone_list:
            a_start = A0 - SWEEP * f0
            span = -SWEEP * (f1 - f0)
            pen = QPen(alpha(col, 210), R * 0.05)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawArc(rect, int(a_start * 16), int(span * 16))

        # 刻度与数字
        span_v = self.vmax - self.vmin
        step = self.major_step
        if step <= 0:
            step = self._nice_step(span_v, 7)
        n_major = max(1, int(round(span_v / step)))
        tick_r0, tick_r1 = R * 0.905, R * 0.985
        f_num = font(max(9.0, R * 0.115), 500, digit=True)
        f_num_h = QFontMetricsF(f_num).height()
        p.setFont(f_num)
        for i in range(n_major + 1):
            f = i / n_major
            ang = A0 - SWEEP * f
            val = self.vmin + span_v * f
            p1, p2 = self._pol(cx, cy, tick_r0, ang), self._pol(cx, cy, tick_r1, ang)
            redzone = any(z[1] >= 0.999 and z[0] <= f <= z[1] + 1e-9 for z in self.zone_list if z[2] in (RED, ORANGE))
            p.setPen(QPen(RED if redzone else QColor("#BFD8E4"), R * 0.024))
            p.drawLine(p1, p2)
            # 次刻度
            if i < n_major:
                for j in range(1, 5):
                    fj = f + (1 / n_major) * j / 5.0
                    aj = A0 - SWEEP * fj
                    q1 = self._pol(cx, cy, R * 0.935, aj)
                    q2 = self._pol(cx, cy, R * 0.975, aj)
                    p.setPen(QPen(QColor("#5E8296"), R * 0.012))
                    p.drawLine(q1, q2)
            # 数字（避开底部开口；字号随半径缩小，位置内收留出标题带）
            lr = R * 0.775
            lp = self._pol(cx, cy, lr, ang)
            s = f"{val:,.0f}" if abs(val) >= 10 or step >= 1 else f"{val:.1f}"
            tw = QFontMetricsF(f_num).horizontalAdvance(s)
            p.setPen(QPen(QColor("#C9DEE9") if not redzone else QColor("#FF8A7E")))
            p.drawText(QRectF(lp.x() - tw / 2 - 4, lp.y() - f_num_h / 2, tw + 8, f_num_h),
                       int(Qt.AlignCenter), s)

        # 指针
        frac = self._target_frac() if self._shown is None else max(0.0, min(1.0, (self._shown - self.vmin) / span_v))
        ang = A0 - SWEEP * frac
        has = self._raw is not None
        needle_col = self.accent if has else QColor("#3C5A69")
        if has and self._in_red(frac):
            needle_col = QColor("#FF5A4A")
        # 指针尾部光晕
        if has:
            gl = QRadialGradient(cx, cy, R * 0.55)
            gl.setColorAt(0.0, alpha(needle_col, 60))
            gl.setColorAt(1.0, alpha(needle_col, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(gl))
            p.drawEllipse(QPointF(cx, cy), R * 0.55, R * 0.55)
        ux, uy = math.cos(math.radians(ang)), -math.sin(math.radians(ang))
        nx, ny = -uy, ux
        base_w, tip_r, tail_r = R * 0.045, R * 0.735, R * 0.17
        poly = QPolygonF([
            QPointF(cx + ux * tip_r, cy + uy * tip_r),
            QPointF(cx + ux * (tip_r * 0.72) + nx * base_w, cy + uy * (tip_r * 0.72) + ny * base_w),
            QPointF(cx - ux * tail_r + nx * base_w * 1.25, cy - uy * tail_r + ny * base_w * 1.25),
            QPointF(cx - ux * tail_r - nx * base_w * 1.25, cy - uy * tail_r - ny * base_w * 1.25),
            QPointF(cx + ux * (tip_r * 0.72) - nx * base_w, cy + uy * (tip_r * 0.72) - ny * base_w),
        ])
        if has:
            p.setPen(QPen(alpha(needle_col, 90), R * 0.05))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(poly)
        p.setPen(QPen(needle_col.darker(120) if has else needle_col, 1.0))
        p.setBrush(alpha(needle_col, 255 if has else 180))
        p.drawPolygon(poly)

        # 中心轴帽
        hub_r = R * 0.105
        hg = QRadialGradient(cx - hub_r * 0.3, cy - hub_r * 0.35, hub_r * 1.4)
        hg.setColorAt(0.0, QColor("#DCEFF7"))
        hg.setColorAt(0.45, QColor("#3D6377"))
        hg.setColorAt(1.0, QColor("#0A1B26"))
        p.setPen(QPen(QColor("#2B5468"), 1.0))
        p.setBrush(QBrush(hg))
        p.drawEllipse(QPointF(cx, cy), hub_r, hub_r)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#06121A"))
        p.drawEllipse(QPointF(cx, cy), hub_r * 0.36, hub_r * 0.36)

        # 标题铭牌（叠在指针之上，内收在刻度带内侧，不遮刻度数字）；
        # title_below 的表盘不在盘内画名称，稍后画在仪表下方。
        f_title = font(max(10.5, R * 0.108), 600)
        fm_title = QFontMetricsF(f_title)
        t_h = fm_title.height()
        # 标题胶囊宽度按当前界面语言的实际文本测量，否则英文标题会被中文宽度裁掉。
        t_w = max(T.text_w(f_title, self.title) + R * 0.14, R * 0.28)
        t_x, t_y = cx - t_w / 2.0, cy - R * 0.46 - t_h / 2.0
        if not self.title_below:
            p.setPen(QPen(alpha(QColor("#3D6377"), 190), 1.2))
            p.setBrush(QColor("#0C1F2C"))
            p.drawRoundedRect(QRectF(t_x, t_y, t_w, t_h + 4), (t_h + 4) / 2.0, (t_h + 4) / 2.0)
            draw_text(p, QRectF(t_x, t_y + 2, t_w, t_h), self.title, f_title, QColor("#C9DEE9"), Qt.AlignCenter)
        else:
            name_col = self.accent if self.icon else TEXT
            draw_text(p, QRectF(2, h - footer_h + 1, w - 4, 16), self.title,
                      font(max(10.0, min(11.0, R * 0.20)), 600), name_col, Qt.AlignCenter)

        # 数字读数：燃油表移到表盘外下方（见后面的油箱标志行），表盘内不再压字。
        f_val = None
        if self.icon:
            if has and self._scu_cap is not None and self._scu_cur is not None:
                dec = 3 if self._scu_cap < 10.0 else 2
                val_txt = f"{self._scu_cur:.{dec}f}/{self._scu_cap:.{dec}f} SCU"
                val_col = QColor("#FF6F60") if self._in_red(frac) else TEXT
            else:
                val_txt, val_col = "— / — SCU", DIM
        elif has:
            val_txt = f"{self._shown if self._shown is not None else self._raw:,.{self.decimals}f}"
            val_col = QColor("#FF6F60") if self._in_red(frac) else TEXT
        else:
            val_txt, val_col = "— —", DIM
        if not self.icon:
            vy = cy + R * 0.40
            if f_val is None:
                f_val = font(max(17.0, R * 0.30), 700, digit=True)
            v_h = QFontMetricsF(f_val).height()
            draw_text(p, QRectF(cx - R * 0.6, vy, R * 1.2, v_h), val_txt, f_val, val_col, Qt.AlignCenter)
            f_unit = font(max(10.0, R * 0.115), 500)
            u_h = QFontMetricsF(f_unit).height()
            draw_text(p, QRectF(cx - R * 0.6, vy + v_h - R * 0.02, R * 1.2, u_h), self.unit, f_unit,
                      MUTED, Qt.AlignCenter)
        # 燃油表：油箱图标 + SCU 数字统一放到表盘下方（表盘外），居中一行。
        # 低于 20% 时图标与读数变红，并带红色光晕。
        if self.icon:
            accent = PURPLE if self.icon == "quantum" else GREEN
            low = bool(has and self._raw is not None and float(self._raw) < 20.0)
            icol = RED if low else accent
            fs = max(9.0, min(11.0, R * 0.19))
            icon_s = max(5.0, min(8.0, R * 0.12))
            icon_w = icon_s * 2.25
            f_row = font(fs, 600, digit=True)
            while fs > 8.0 and QFontMetricsF(f_row).horizontalAdvance(val_txt) + icon_w + 5.0 > w - 12.0:
                fs -= 0.5
                f_row = font(fs, 600, digit=True)
            tw = QFontMetricsF(f_row).horizontalAdvance(val_txt)
            x0 = max(2.0, (w - (icon_w + 5.0 + tw)) / 2.0)
            iy = h - 14.0
            ix = x0 + icon_w / 2.0
            if low:
                gl = QRadialGradient(ix, iy, icon_s * 2.0)
                gl.setColorAt(0.0, alpha(RED, 130))
                gl.setColorAt(0.55, alpha(RED, 55))
                gl.setColorAt(1.0, alpha(RED, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(gl))
                p.drawEllipse(QPointF(ix, iy), icon_s * 2.0, icon_s * 2.0)
            self._paint_fuel_icon(p, ix, iy, icon_s, icol, has)
            draw_text(p, QRectF(x0 + icon_w + 5.0, iy - 9.0, tw + 4.0, 18.0), val_txt,
                      f_row, val_col, Qt.AlignLeft | Qt.AlignVCenter, elide=False)
        # 表盘外注记：SCM/加力极速、容量未收录提示等，不与指针/刻度重叠。
        if self.note:
            f_note = font(max(9.0, R * 0.086), 500)
            n_h = QFontMetricsF(f_note).height()
            draw_text(p, QRectF(4, h - n_h - 1.0, w - 8, n_h), self.note, f_note, DIM, Qt.AlignCenter)
        if self._peak is not None and has:
            pk = self._pol(cx, cy, R * 0.52, A0 - SWEEP * max(0.0, min(1.0, (self._peak - self.vmin) / span_v)))
            p.setPen(Qt.NoPen)
            p.setBrush(GOLD)
            p.drawPolygon(QPolygonF([
                QPointF(pk.x(), pk.y() - R * 0.045),
                QPointF(pk.x() + R * 0.038, pk.y() + R * 0.03),
                QPointF(pk.x() - R * 0.038, pk.y() + R * 0.03),
            ]))
        p.end()

    @staticmethod
    def _paint_fuel_icon(p: QPainter, cx: float, cy: float, s: float, col: QColor, on: bool):
        """汽车仪表盘式加油机小图标：机身 + 显示屏 + 油管油枪。s 为半高尺度。"""
        c = col if on else QColor("#3C5A69")
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        bw, bh = s * 1.05, s * 1.5
        x0, y0 = cx - bw * 0.72, cy - bh / 2.0
        # 机身
        p.setPen(QPen(c, max(1.0, s * 0.14)))
        p.setBrush(alpha(c, 36 if on else 16))
        p.drawRoundedRect(QRectF(x0, y0, bw, bh), s * 0.14, s * 0.14)
        # 显示屏
        p.setBrush(alpha(c, 120 if on else 40))
        p.setPen(Qt.NoPen)
        p.drawRect(QRectF(x0 + bw * 0.2, y0 + bh * 0.14, bw * 0.6, bh * 0.26))
        # 底座
        p.setPen(QPen(c, max(1.0, s * 0.14)))
        p.drawLine(QPointF(x0 - s * 0.12, y0 + bh), QPointF(x0 + bw + s * 0.12, y0 + bh))
        # 油管 + 油枪
        hose = QPainterPath()
        hose.moveTo(x0 + bw, y0 + bh * 0.30)
        hose.cubicTo(x0 + bw + s * 0.75, y0 + bh * 0.30,
                     x0 + bw + s * 0.75, y0 + bh * 0.95,
                     x0 + bw + s * 0.28, y0 + bh * 0.95)
        p.setPen(QPen(c, max(1.0, s * 0.13)))
        p.setBrush(Qt.NoBrush)
        p.drawPath(hose)
        p.drawLine(QPointF(x0 + bw + s * 0.28, y0 + bh * 0.95),
                   QPointF(x0 + bw + s * 0.28, y0 + bh * 0.62))
        p.restore()

    def _in_red(self, frac: float) -> bool:
        return any(f0 <= frac <= f1 for f0, f1, col in self.zone_list if col in (RED, ORANGE))
        # 仅最高色区作超限

    @staticmethod
    def _nice_step(span: float, want: int) -> float:
        raw = span / max(1, want)
        mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
        for m in (1, 2, 2.5, 5, 10):
            if raw <= m * mag * 1.15:
                return m * mag
        return 10 * mag


# ===========================================================================
# 过载 G 数字面板（用户要求：不用指针表盘，直接数字显示）
# ===========================================================================
class GForcePanel(QWidget):
    """数字 G 值 + 峰值保持 + 横向 G 条（量程随上报 g_meter.max 自适应）。

    v1.2 起整体收小：面板不再占满整行，数字字号封顶、标题右侧显示峰值。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cur = None
        self._max = None
        self._peak = None
        self._shown = None
        self.setMinimumSize(150, 108)
        T.register_repaint(self)
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_value(self, cur, gmax=None):
        self._cur = None if cur is None else float(cur)
        self._max = None if gmax is None else max(1.0, float(gmax))
        if self._cur is not None:
            if self._shown is None:
                self._shown = self._cur
            self._peak = self._cur if self._peak is None else max(self._peak, self._cur)
        else:
            self._shown = None
            self._peak = None
        self.update()

    def reset_peak(self):
        self._peak = self._cur
        self.update()

    def _tick(self):
        if self._cur is None:
            return
        cur = self._shown if self._shown is not None else self._cur
        d = self._cur - cur
        if abs(d) < 0.005:
            self._shown = self._cur
            return
        self._shown = cur + d * 0.3
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        T.paint_card(p, QRectF(0.5, 0.5, w - 1, h - 1), 14, BG1)
        cx = w / 2.0
        # 标题
        compact = w < 118
        draw_text(p, QRectF(10, 8, w - 20, 20), "过载" if compact else "过载 G",
                  font(12.5 if compact else 13.5, 600, spacing=1.2), MUTED)
        if self._peak is not None:
            pk = f"{self._peak:.2f} g" if compact else f"峰值 {self._peak:.2f} g"
        else:
            pk = "—" if compact else "峰值 —"
        draw_text(p, QRectF(12, 8, w - 24, 20), pk, font(11, 600, digit=True),
                  GOLD if self._peak is not None else DIM, Qt.AlignRight | Qt.AlignVCenter)
        has = self._cur is not None
        val = self._shown if self._shown is not None else self._cur
        # 大数字
        f_big = font(min(40.0, max(26.0, h * 0.255)), 700, digit=True)
        bh = QFontMetricsF(f_big).height()
        vy = h * 0.27
        txt = f"{val:.2f}" if has else "— —"
        col = TEXT
        if has and self._max and val > self._max * 0.85:
            col = RED
        elif has and self._max and val > self._max * 0.6:
            col = ORANGE
        draw_text(p, QRectF(8, vy, w - 16, bh), txt, f_big, col if has else DIM, Qt.AlignCenter)
        draw_text(p, QRectF(8, vy + bh - 2, w - 16, 16), "g", font(12, 500), MUTED, Qt.AlignCenter)
        # G 条（0 → 上报最大值）
        by = h - 38.0
        bw = w - 32.0
        if has and self._max:
            frac = max(0.0, min(1.0, val / self._max))
            paint_bar(p, 16, by, bw, 8, frac * 100.0, col, segments=10)
            draw_text(p, QRectF(16, by + 10, bw * 0.5, 16), "0", font(10, 500, digit=True), DIM)
            draw_text(p, QRectF(16 + bw * 0.5, by + 10, bw * 0.5, 16), f"{self._max:.1f} g",
                      font(10, 500, digit=True), DIM, Qt.AlignRight | Qt.AlignVCenter)
        else:
            paint_bar(p, 16, by, bw, 8, None, DIM)
            draw_text(p, QRectF(16, by + 10, bw, 16), "无 G 数据", font(10, 500), DIM,
                      Qt.AlignHCenter | Qt.AlignVCenter)
        p.end()

    def mouseDoubleClickEvent(self, e):
        self.reset_peak()


# ===========================================================================
# 加力余量 / 加力输出（官方 VehicleThrusterBoost；按过载 G 的样式）
# ===========================================================================
class ThrustPanel(QWidget):
    """游戏 HUD 的「加力」条 = 剩余加力燃料 reserves；当前推力 output 作次级读数。

    官方 proto（5.0.0）明确：
      - reserves = Remaining boost fuel reserves (0.0 to 1.0)
      - output = Current thrust output (0.0 to 1.0)
      - engaged = whether afterburner is currently engaged
      - critical = reserves below critical threshold
    旧版本把 output 当成主“加力”读数，未按加力时显示 0%，与游戏里的加力条（余量）
    不一致；这里改为主读数/主进度条显示 reserves，底部保留 output 的实时百分比。
    不做平滑，避免显示值比游戏/遥测滞后。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._output = None
        self._reserves = None
        self._engaged = False
        self._critical = False
        self.accent = CYAN_B
        self.setMinimumSize(150, 108)
        self.setToolTip(
            "加力余量（reserves）：剩余加力燃料，即游戏 HUD 的加力条；"
            "底部为当前加力推力输出（output）。\n"
            "字段来自官方遥测 vehicle.state.flight.instruments.boost；"
            "官方协议没有单独上报常规主推力。")
        T.register_repaint(self)

    def set_value(self, output, engaged=False, reserves=None, critical=False):
        self._output = None if output is None else float(output)
        self._reserves = None if reserves is None else float(reserves)
        self._engaged = bool(engaged)
        self._critical = bool(critical)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        T.paint_card(p, QRectF(0.5, 0.5, w - 1, h - 1), 14, BG1)
        # 中文标题“加力余量”；英文沿用官方 Viewer 的 BOOST，避免窄面板叠字。
        compact = w < 118
        title = i18n.pick("加力" if compact else "加力余量", "BOOST")
        draw_text(p, QRectF(12, 8, w - 24, 20), title, font(13.5, 600, spacing=1.2), MUTED)
        has_res = self._reserves is not None
        if self._critical:
            col, state = RED, i18n.pick("临界" if compact else "加力临界", "CRITICAL")
        elif self._engaged:
            col, state = GOLD, i18n.pick("启用" if compact else "加力启用", "ENGAGED")
        elif has_res:
            col, state = TEXT, i18n.pick("未启用" if compact else "加力未启用", "OFF")
        else:
            col, state = DIM, "—"
        draw_text(p, QRectF(12, 27, w - 24, 18), state, font(10.5, 500),
                  col if has_res else DIM, Qt.AlignRight | Qt.AlignVCenter)
        val = self._reserves
        f_big = font(min(40.0, max(26.0, h * 0.255)), 700, digit=True)
        bh = QFontMetricsF(f_big).height()
        vy = h * 0.30
        # 保留 1 位小数，不做平滑或重新取整成整数，直接反映当前遥测帧。
        draw_text(p, QRectF(8, vy, w - 16, bh), f"{val:.1f}" if has_res else "—", f_big,
                  col if has_res else DIM, Qt.AlignCenter)
        draw_text(p, QRectF(8, vy + bh - 2, w - 16, 16), "%", font(12, 500), MUTED, Qt.AlignCenter)
        by = h - 38.0
        bw = w - 32.0
        if has_res:
            frac = max(0.0, min(1.0, float(val) / 100.0))
            paint_bar(p, 16, by, bw, 8, frac * 100.0, self.accent if not self._critical else RED,
                      segments=10)
        else:
            paint_bar(p, 16, by, bw, 8, None, DIM)
        if self._output is not None:
            out_txt = i18n.pick(f"加力输出 {self._output:.1f}%",
                                f"OUTPUT {self._output:.1f}%")
        else:
            out_txt = i18n.pick("加力输出 —", "OUTPUT —")
        draw_text(p, QRectF(16, by + 10, bw, 16), out_txt, font(10, 500, digit=True),
                  DIM if not has_res else col, Qt.AlignHCenter | Qt.AlignVCenter)
        p.end()


# ===========================================================================
# 星巡者式四向弧形护盾（叠加在舰影全息图外圈）
# ===========================================================================
SHIELD_FACES = {
    4: [("前", -90.0), ("后", 90.0), ("左", 180.0), ("右", 0.0)],
    2: [("前", -90.0), ("后", 90.0)],
    1: [("全向", None)],
}


class ShieldArcs(QWidget):
    """弧形护盾：中心俯视舰影全息图，外圈按护盾面数绘制弧段。

    - 4 面：前(上)/后(下)/左(左)/右(右)，每段 ±42° 张角随余量缩放、颜色 红→橙→米白
    - 2 面：前/后；1 面：整圈气泡弧
    - 无数据：舰影与弧段都置灰并标「无护盾数据」，绝不臆造
    """

    def __init__(self, pixmap=None, parent=None):
        super().__init__(parent)
        self._pix = pixmap          # QPixmap（已裁切好的舰影）或 None
        self._faces = []            # [(label, mid_deg, pct)]
        self._level = None
        self._has_vehicle = False
        # 最小窗口 1180×720 时右栏高度有限：旧的最小 300 会把罗盘/升降挤出父面板，
        # 护盾图与底部文字相互重叠。图形按自身 min(w,h) 自适应，不需要 300 的硬下限。
        self.setMinimumSize(260, 120)
        T.register_repaint(self)

    def set_ship(self, pixmap):
        self._pix = pixmap
        self.update()

    def set_shields(self, faces, level=None, has_vehicle=True):
        """faces: list[float] 或 None。"""
        self._has_vehicle = has_vehicle
        self._level = level
        if not faces:
            self._faces = []
        else:
            n = len(faces)
            spec = SHIELD_FACES.get(n) or [(f"面{i + 1}", -90.0 + i * 360.0 / n) for i in range(n)]
            self._faces = [(spec[i][0], spec[i][1], float(faces[i])) for i in range(min(n, len(spec)))]
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        cx = w / 2.0
        cy = h / 2.0 + 4
        R = min(w, h) / 2.0 - 8

        # 背景同心环（雷达底盘感）
        for i, rr in enumerate((R * 0.99, R * 0.86, R * 0.68, R * 0.48)):
            p.setPen(QPen(alpha(CYAN, 42 if i == 0 else 24), 1.0, Qt.DashLine if i else Qt.SolidLine))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        p.setPen(QPen(alpha(CYAN, 22), 1.0))
        p.drawLine(QPointF(cx - R, cy), QPointF(cx + R, cy))
        p.drawLine(QPointF(cx, cy - R), QPointF(cx, cy + R))

        # 舰影全息图
        img_r = R * 0.60
        has_face_data = bool(self._faces)
        if self._pix is not None and not self._pix.isNull() and self._has_vehicle:
            src = self._pix
            scale = min((img_r * 2) / src.width(), (img_r * 2) / src.height())
            dw, dh = src.width() * scale, src.height() * scale
            target = QRectF(cx - dw / 2, cy - dh / 2, dw, dh)
            # 底色辉光
            gl = QRadialGradient(cx, cy, img_r * 1.15)
            gl.setColorAt(0.0, alpha(CYAN, 60))
            gl.setColorAt(0.7, alpha(CYAN, 18))
            gl.setColorAt(1.0, alpha(CYAN, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(gl))
            p.drawEllipse(QPointF(cx, cy), img_r * 1.15, img_r * 1.15)
            p.setOpacity(0.96)
            p.drawPixmap(target.toRect(), src)
            p.setOpacity(1.0)
        else:
            # 无舰影：绘制占位轮廓（仅几何示意，不冒充真实舰影）
            p.setPen(QPen(alpha(DIM, 180), 1.4, Qt.DashLine))
            p.setBrush(alpha(CYAN, 12))
            p.drawEllipse(QPointF(cx, cy), img_r * 0.62, img_r * 0.62)
            txt = "无舰船数据" if not self._has_vehicle else "未收录该舰影"
            draw_text(p, QRectF(cx - img_r, cy - 12, img_r * 2, 24), txt,
                      font(max(11.0, R * 0.10), 500), DIM, Qt.AlignCenter)

        # 弧形护盾 —— 严格对齐星巡者原文 drawShields：
        #   圆心(84,84) 半径79 线宽10 → ring_r=0.94R、笔宽=10/84R≈0.119R、FlatCap(butt)
        #   half = 42 × arc_scale；pct<=0 该面完全不画；无暗槽、无外晕、无耗尽残弧
        #   SVG mid（y 向下）：前-90 后90 左180 右0 → Qt（y 向上）取负：前+90(上) 后-90(下) 左180 右0
        if has_face_data:
            ring_r = R * 0.94
            pen_w = R * (10.0 / 84.0)
            half_full = 42.0
            rr = QRectF(cx - ring_r, cy - ring_r, ring_r * 2, ring_r * 2)
            for i, (label, mid, pct) in enumerate(self._faces):
                pct = max(0.0, min(100.0, pct))
                if len(self._faces) == 1 or mid is None:
                    # 单面载具：整圈气泡弧，颜色同口径渐变
                    if pct > 0:
                        pen = QPen(T.shield_arc_color(pct), pen_w)
                        pen.setCapStyle(Qt.FlatCap)
                        p.setPen(pen)
                        p.setBrush(Qt.NoBrush)
                        p.drawArc(rr, 90 * 16, int(-360 * 16 * pct / 100.0))
                    continue
                if pct <= 0:
                    continue  # 未开启/耗尽：不显示弧段（原文 visible=False）
                half = half_full * T.shield_arc_scale(pct)
                qt_mid = -mid  # SVG→Qt 角度换算
                col = T.shield_arc_color(pct)
                pen = QPen(col, pen_w)
                pen.setCapStyle(Qt.FlatCap)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                p.drawArc(rr, int((qt_mid + half) * 16), int(-2 * half * 16))
                # 方向标签 + 百分比：放在弧环内侧空带（0.60R 舰影 ~ 0.86R 同心环之间）
                ang = math.radians(qt_mid)
                lr_label = R * 0.745
                lx = cx + lr_label * math.cos(ang)
                ly = cy - lr_label * math.sin(ang)
                f_lb = font(max(10.5, R * 0.105), 600)
                f_pc = font(max(13.0, R * 0.135), 700, digit=True)
                lb_h = QFontMetricsF(f_lb).height()
                pc_h = QFontMetricsF(f_pc).height()
                pc_txt = f"{pct:.0f}%" if self._has_vehicle else "—"
                box_w = max(96.0, QFontMetricsF(f_pc).horizontalAdvance(pc_txt) + 16.0)
                total_h = lb_h + pc_h + 2.0
                top_y = ly - total_h / 2.0
                draw_text(p, QRectF(lx - box_w / 2.0, top_y, box_w, lb_h), label, f_lb, MUTED, Qt.AlignCenter)
                draw_text(p, QRectF(lx - box_w / 2.0, top_y + lb_h + 2.0, box_w, pc_h), pc_txt, f_pc,
                          col, Qt.AlignCenter)
        else:
            draw_text(p, QRectF(cx - R, cy + R * 0.78, R * 2, 18), "护盾：无数据",
                      font(max(10.5, R * 0.10), 500), DIM, Qt.AlignCenter)
        p.end()


# ===========================================================================
# 航向罗盘（弧形刻度带 + 中心指示）
# ===========================================================================
class CompassTape(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._heading = None
        self._shown = None
        self.setMinimumSize(240, 92)
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_heading(self, h):
        if h is None:
            self._heading = None
            self._shown = None
            self.update()
            return
        h = float(h) % 360.0
        # 航向直接跟随遥测帧，不做平滑滞后：用户反馈转动时罗盘读数必须立即变化。
        if self._heading is None or abs(((h - (self._shown if self._shown is not None else h)
                                        + 540.0) % 360.0) - 180.0) > 0.01:
            self._shown = h
        self._heading = h
        self.update()

    def _tick(self):
        if self._heading is None:
            return
        cur = self._shown if self._shown is not None else self._heading
        d = ((self._heading - cur + 540.0) % 360.0) - 180.0
        if abs(d) < 0.05:
            self._shown = self._heading
            return
        self._shown = (cur + d * 0.3) % 360.0
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cy = h * 0.74
        span = 150.0          # 视野 ±75°
        px_per_deg = w / span
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(alpha(BG2, 235)))
        p.drawRoundedRect(QRectF(0, 0, w, h), 10, 10)
        p.setPen(QPen(alpha(LINE, 230), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 10, 10)

        if self._shown is None:
            # 无航向数据（深空无行星参考时游戏不更新航向，或未坐进载具）：不要画一个假的 0°/N 刻度带。
            draw_text(p, QRectF(w / 2.0 - 70, 6, 140, 26), "— —",
                      font(max(15.0, h * 0.22), 700, digit=True), DIM, Qt.AlignCenter)
            draw_text(p, QRectF(8, h * 0.44, w - 16, h * 0.30),
                      i18n.pick("无航向数据", "No heading data"),
                      font(max(11.0, h * 0.15), 500), DIM, Qt.AlignCenter)
            p.end()
            return

        # 顶部读数行（独立于刻度带，避免与方位数字重叠）
        txt = f"{self._shown:05.1f}°"
        draw_text(p, QRectF(w / 2.0 - 70, 6, 140, 26), txt,
                  font(max(15.0, h * 0.22), 700, digit=True),
                  CYAN_B, Qt.AlignCenter)

        center = self._shown
        start = int(math.floor((center - span / 2) / 5.0) * 5)
        names = {0: "N", 90: "E", 180: "S", 270: "W"}
        tape_h = h - 34.0
        f_big = font(max(11.0, tape_h * 0.20), 700, digit=True)
        f_small = font(max(9.0, tape_h * 0.14), 500, digit=True)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 10, 10)
        p.save()
        p.setClipPath(clip)
        for deg in range(start, start + int(span) + 6, 5):
            d = deg % 360
            x = w / 2.0 + ((deg - center + 540) % 360 - 180) * px_per_deg
            if x < -30 or x > w + 30:
                continue
            major = d % 15 == 0
            tick_top = cy - (tape_h * 0.34 if major else tape_h * 0.16)
            p.setPen(QPen(alpha(CYAN_B if d % 90 == 0 else (TEXT if major else MUTED), 220 if major else 110),
                         2.0 if d % 90 == 0 else 1.2))
            p.drawLine(QPointF(x, cy), QPointF(x, tick_top))
            if d in names:
                if x - 22 >= 2 and x + 22 <= w - 2:
                    p.setFont(f_big)
                    p.setPen(QPen(GOLD if d == 0 else TEXT))
                    p.drawText(QRectF(x - 24, tick_top - tape_h * 0.30, 48, tape_h * 0.28), int(Qt.AlignCenter), names[d])
            elif major and (w >= 220 or d % 30 == 0):
                # 边缘处数字会被裁成半截，只在完整可见时才绘制
                if x - 22 >= 2 and x + 22 <= w - 2:
                    p.setFont(f_small)
                    p.setPen(QPen(MUTED))
                    p.drawText(QRectF(x - 22, tick_top - tape_h * 0.26, 44, tape_h * 0.24), int(Qt.AlignCenter), f"{d:03d}")
        p.restore()
        # 中心指示
        p.setPen(Qt.NoPen)
        p.setBrush(CYAN_B if self._shown is not None else DIM)
        tri = QPolygonF([QPointF(w / 2.0, cy - 9), QPointF(w / 2.0 - 6, cy + 1), QPointF(w / 2.0 + 6, cy + 1)])
        p.drawPolygon(tri)
        p.end()


# ===========================================================================
# 垂直速度指示条
# ===========================================================================
class VSpeedBar(QWidget):
    def __init__(self, parent=None, vrange: float = 30.0):
        super().__init__(parent)
        self._v = None
        self._rng = vrange
        self.setMinimumSize(150, 150)

    def set_value(self, v):
        self._v = None if v is None else float(v)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        # 顶部标题占位，刻度带从标题下方开始，避免与刻度数字相撞
        top_pad, bottom_pad = 38.0, 30.0
        bar_top, bar_bot = top_pad, h - bottom_pad
        mid_y = (bar_top + bar_bot) / 2.0
        x0, x1 = w * 0.30, w * 0.52
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor("#0E2230")))
        p.drawRoundedRect(QRectF(x0, bar_top, x1 - x0, bar_bot - bar_top), 5, 5)
        # 刻度
        f = font(max(9.0, h * 0.085), 500, digit=True)
        n = 6
        for i in range(n * 2 + 1):
            t = i / (n * 2)
            v = self._rng * (1 - t)
            y = bar_top + t * (bar_bot - bar_top)
            p.setPen(QPen(alpha(MUTED, 150), 1.0))
            p.drawLine(QPointF(x1 + 2, y), QPointF(x1 + (8 if i % 2 == 0 else 5), y))
            if i % 2 == 0:
                draw_text(p, QRectF(x1 + 10, y - 8, w * 0.30, 16), f"{v:+.0f}" if v else "0",
                          f, MUTED)
        # 零位线
        p.setPen(QPen(alpha(CYAN, 160), 1.0, Qt.DashLine))
        p.drawLine(QPointF(x0 - 4, mid_y), QPointF(x1 + 4, mid_y))
        # 数值填充
        if self._v is not None:
            v = max(-self._rng, min(self._rng, self._v))
            frac = abs(v) / self._rng
            bh = frac * (bar_bot - bar_top) / 2.0
            col = CYAN_B if v >= 0 else ORANGE
            if abs(v) > self._rng * 0.75:
                col = RED
            p.setBrush(col)
            if v >= 0:
                p.drawRoundedRect(QRectF(x0 + 2, mid_y - bh, x1 - x0 - 4, bh), 3, 3)
            else:
                p.drawRoundedRect(QRectF(x0 + 2, mid_y, x1 - x0 - 4, bh), 3, 3)
            draw_text(p, QRectF(0, h - bottom_pad + 3, w, 24), f"{self._v:+.1f}",
                      font(max(14.0, h * 0.14), 700, digit=True), col, Qt.AlignCenter)
        else:
            draw_text(p, QRectF(0, h - bottom_pad + 3, w, 24), "— —", font(max(14.0, h * 0.14), 700, digit=True),
                      DIM, Qt.AlignCenter)
        draw_text(p, QRectF(0, 3, w, 18), "垂直速度 m/s", font(max(9.5, h * 0.085), 500), MUTED, Qt.AlignCenter)
        p.end()


# ===========================================================================
# 环形生命/余量环
# ===========================================================================
class RingMeter(QWidget):
    def __init__(self, label: str, unit: str = "%", parent=None, color: QColor = CYAN_B,
                 size: int = 92):
        super().__init__(parent)
        self.label, self.unit, self.color = label, unit, color
        self._pct = None
        self._text = None
        self.setFixedSize(size, size + 18)
        T.register_repaint(self)

    def set_value(self, pct, text: str | None = None, color: QColor | None = None):
        self._pct = None if pct is None else max(0.0, min(100.0, float(pct)))
        self._text = text
        if color is not None:
            self.color = color
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height() - 18
        cx, cy = w / 2.0, h / 2.0
        R = min(w, h) / 2.0 - 6
        thick = max(5.0, R * 0.22)
        rect = QRectF(cx - R, cy - R, R * 2, R * 2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(T.RING_TRACK, thick))
        p.drawEllipse(rect)
        if self._pct is not None and self._pct > 0:
            col = self.color if self._pct > 20 else RED
            pen = QPen(col, thick)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, int(-360 * 16 * self._pct / 100.0))
        txt = self._text if self._text is not None else (f"{self._pct:.0f}" if self._pct is not None else "—")
        draw_text(p, QRectF(cx - R, cy - R * 0.52, R * 2, R * 0.72), txt,
                  font(max(12.0, R * 0.40), 700, digit=True),
                  TEXT if self._pct is not None else DIM, Qt.AlignCenter)
        draw_text(p, QRectF(cx - R, cy + R * 0.14, R * 2, R * 0.42), self.unit,
                  font(max(8.5, R * 0.22), 500), MUTED, Qt.AlignCenter)
        draw_text(p, QRectF(0, h + 2, w, 16), self.label, font(11.0, 500), MUTED, Qt.AlignCenter)
        p.end()
