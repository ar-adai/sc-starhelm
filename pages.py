# -*- coding: utf-8 -*-
"""星枢页面（一）：飞行仪表盘、飞船综合监控、系统状态。全部为纯 Qt 自绘。"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import Qt, QRectF, QPointF, QSize, Signal, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPolygonF, QFontMetricsF, QRadialGradient
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                               QSizePolicy, QFrame, QScrollArea, QPushButton)

import theme as T
import i18n
import core
import localization
import ship_actions
from theme import (BG0, BG1, BG2, BG3, LINE, LINE_HI, CYAN, CYAN_B, GOLD, ORANGE, RED, CREAM,
                   PURPLE, PINK, GREEN, TEXT, MUTED, DIM, alpha, mix, font, draw_text,
                   paint_card, paint_chip, paint_led, paint_bar, paint_metric_row, paint_title)
from widgets import (AnalogGauge, ShieldArcs, CompassTape, VSpeedBar, RingMeter, GForcePanel,
                     ThrustPanel)


# ===========================================================================
# 基础容器
# ===========================================================================
class Panel(QWidget):
    """带标题的圆角卡片容器，内容放在 self.body 布局里。"""

    def __init__(self, title: str = "", right: str = "", parent=None, pad: int = 16,
                 title_h: int = 38, bg: QColor = BG1, radius: float = 14.0, spacing: int = 8):
        super().__init__(parent)
        self._title, self._right, self._right_color = title, right, MUTED
        self._pad, self._title_h = pad, title_h
        self._bg, self._radius = bg, radius
        top = (title_h + pad - 2) if title else pad
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(pad, top, pad, pad)
        self.body.setSpacing(spacing)

    def set_right(self, text: str, color: QColor | None = None):
        self._right = text
        if color is not None:
            self._right_color = color
        self.update()

    def set_title(self, text: str):
        self._title = text
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_card(p, QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), self._radius, self._bg)
        if self._title:
            paint_title(p, self._pad, 12, self._title)
            if self._right:
                draw_text(p, QRectF(self._pad, 12, self.width() - self._pad * 2, 20), self._right,
                          font(12.5, 500), self._right_color, Qt.AlignRight | Qt.AlignVCenter)
        p.end()


class MetricGrid(QWidget):
    """两列「标签 → 数值」网格（自绘）。data: list[(label, value, color)]"""

    def __init__(self, rows: list | None = None, cols: int = 1, row_h: int = 30, parent=None):
        super().__init__(parent)
        self._rows = rows or []
        self._cols = cols
        self._row_h = row_h
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    def set_rows(self, rows: list):
        self._rows = rows
        n = max(1, (len(rows) + self._cols - 1) // self._cols)
        self.setMinimumHeight(n * self._row_h)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w = self.width()
        colw = w / self._cols
        f_l, f_v = font(12.5), font(14.0, 600, digit=True)
        for i, it in enumerate(self._rows):
            label, value, color = (it + (TEXT,))[:3] if len(it) == 2 else it
            c, r = i % self._cols, i // self._cols
            x = c * colw
            y = r * self._row_h
            lab_w = colw * 0.44 - 4.0
            val_x = x + colw * 0.44
            val_w = colw * 0.56 - 8.0
            draw_text(p, QRectF(x, y, lab_w, self._row_h), label, f_l, MUTED)
            val_s = str(value)
            # 窗口缩窄后单元格变窄：数值过长时逐级缩小字号，避免与左侧标签挤在一起或只剩省略号。
            fv = f_v
            if QFontMetricsF(fv).horizontalAdvance(i18n.tr(val_s)) > val_w:
                for sz in (13.0, 12.0, 11.0):
                    cand = font(sz, 600, digit=True)
                    fv = cand
                    if QFontMetricsF(cand).horizontalAdvance(i18n.tr(val_s)) <= val_w:
                        break
            draw_text(p, QRectF(val_x, y, val_w, self._row_h), val_s,
                      fv, color, Qt.AlignRight | Qt.AlignVCenter)
            if r < ((len(self._rows) - 1) // self._cols):
                p.setPen(QPen(alpha(LINE, 130), 1.0))
                p.drawLine(QPointF(x, y + self._row_h - 0.5), QPointF(x + colw - 12, y + self._row_h - 0.5))
        p.end()


class ChipStrip(QWidget):
    """底部状态胶囊条：items = [(label, value, color)]"""

    def __init__(self, items: list | None = None, parent=None, h: int = 56):
        super().__init__(parent)
        self._items = items or []
        self.setFixedHeight(h)

    def set_items(self, items: list):
        self._items = items
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_card(p, QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12, BG1)
        items = [it for it in self._items if it]
        if not items:
            draw_text(p, QRectF(16, 0, self.width() - 32, self.height()), "等待遥测数据…", font(13), DIM)
            p.end()
            return
        n = len(items)
        avail = max(60.0, self.width() - 24.0)
        f_lab, f_val = font(10.5, 500), font(13.0, 600)
        fm_l, fm_v = QFontMetricsF(f_lab), QFontMetricsF(f_val)
        need = [max(fm_l.horizontalAdvance(str(lb)), fm_v.horizontalAdvance(str(val))) + 24.0
                for lb, val, _ in items]
        tot = max(1.0, sum(need))
        widths = [avail * x / tot for x in need]
        x = 12.0
        for i, (label, value, color) in enumerate(items):
            seg = widths[i]
            draw_text(p, QRectF(x + 8, 6, seg - 12, 16), label, f_lab, DIM)
            draw_text(p, QRectF(x + 8, 24, seg - 10, 24), str(value), f_val, color)
            if i < n - 1:
                p.setPen(QPen(alpha(LINE, 200), 1.0))
                p.drawLine(QPointF(x + seg - 1, 12), QPointF(x + seg - 1, self.height() - 12))
            x += seg
        p.end()


# ===========================================================================
# 飞行仪表盘（汽车式指针仪表）
# ===========================================================================
class FlightPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        main = QHBoxLayout()
        main.setSpacing(12)
        # ---- 左栏：飞行仪表 + 发动机数值面板（v1.2 合并了原「飞船」页） ----
        left = QVBoxLayout()
        left.setSpacing(12)
        left_top = QHBoxLayout()
        left_top.setSpacing(12)
        # 航速量程不再固定 500：按船型极速档案自适应（未知则随实测速度扩展）
        self.g_speed = AnalogGauge("航速", "m/s", 300, 0, 0, major_div=0, accent=CYAN_B)
        # 推力不再用仪表盘：按用户要求改成和过载 G 一样的数字面板。
        self.g_thrust = ThrustPanel()
        self.g_panel = GForcePanel()
        num_col = QVBoxLayout()
        num_col.setSpacing(12)
        num_col.addWidget(self.g_thrust, 1)
        num_col.addWidget(self.g_panel, 1)
        left_top.addWidget(self.g_speed, 6)
        left_top.addLayout(num_col, 5)
        left.addLayout(left_top, 5)
        # 燃油表按汽车小表比例缩小：视觉直径约为航速大表的 60%（由 dial_scale 控制）。
        left_bottom = QHBoxLayout()
        left_bottom.setSpacing(12)
        self.g_hydrogen = AnalogGauge("氢燃料", "", 100, 0, 1, major_div=10, accent=GREEN,
                                      zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                      icon="fuel", dial_scale=0.60)
        self.g_quantum = AnalogGauge("量子燃料", "", 100, 0, 1, major_div=10, accent=PURPLE,
                                     zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                     icon="quantum", dial_scale=0.60)
        left_bottom.addWidget(self.g_hydrogen, 1)
        left_bottom.addWidget(self.g_quantum, 1)
        left.addLayout(left_bottom, 4)
        main.addLayout(left, 6)
        self._speed_cap = 300.0     # 当前航速表量程
        self._speed_class = None    # 已应用极速档案的船型

        # ---- 右栏：舰影/护盾 + 舰船系统摘要 + 罗盘 + 升降速度 ----
        right = QVBoxLayout()
        right.setSpacing(12)
        self.ship_panel = Panel("当前载具 · 护盾与综合状态", "无数据")
        self.arcs = ShieldArcs()
        self.ship_panel.body.addWidget(self.arcs, 1)
        self.ship_line = QLabel("— —")
        self.ship_line.setFont(font(12.5, 500))
        self.ship_line.setStyleSheet("color:#9FBBC9;")
        self.ship_panel.body.addWidget(self.ship_line)
        # 由原「飞船」页合并来的精简系统摘要：动力状态、船体、武备、IFCS 启用数。
        self.ship_brief = ShipBriefWidget()
        self.ship_panel.body.addWidget(self.ship_brief)
        right.addWidget(self.ship_panel, 1)

        bottom_right = QHBoxLayout()
        bottom_right.setSpacing(12)
        nav_panel = Panel("航向", "")
        self.compass = CompassTape()
        self.compass.setMinimumHeight(94)
        nav_panel.body.addWidget(self.compass, 1)
        self.compass_meta = QLabel("")
        self.compass_meta.setFont(font(11.5))
        self.compass_meta.setStyleSheet("color:#7C99A8;")
        nav_panel.body.addWidget(self.compass_meta)
        bottom_right.addWidget(nav_panel, 3)

        vs_panel = Panel("升降", "")
        self.vspeed = VSpeedBar()
        self.vspeed.setFixedHeight(150)
        vs_panel.body.addWidget(self.vspeed)
        bottom_right.addWidget(vs_panel, 1)
        right.addLayout(bottom_right, 0)
        main.addLayout(right, 5)

        root.addLayout(main, 1)

        # ---- 底部状态条 ----
        self.chips = ChipStrip()
        root.addWidget(self.chips)

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        v = d.get("vehicle") or {}
        actor = d.get("actor") or {}
        fl = v.get("flight") or {}
        ins = fl.get("instruments") or {}
        st = fl.get("state") or {}
        has_v = bool(v)
        self.ship_brief.set_frame(d)

        # 四只表 + G 数字面板
        if has_v and ins:
            spd = ins.get("speed")
            # --- 航速量程：优先该船极速档案（NAV>SCM），未知则随实测扩展，绝不固定 500 ---
            prof = v.get("speed_profile") or {}
            cls = v.get("class_name")
            if cls != self._speed_class:
                self._speed_class = cls
                self._speed_cap = 0.0
            cap = speed_range(v, ins, self._speed_cap)
            # 取整到漂亮刻度
            step = AnalogGauge._nice_step(cap, 6)
            vmax = math.ceil(cap / step - 1e-9) * step
            if abs(self.g_speed.vmax - vmax) > 0.01:
                self.g_speed.vmax = vmax
                self.g_speed.major_step = step
            self._speed_cap = cap
            if prof:
                self.g_speed.note = f"SCM {prof.get('scm') or '—'} · 加力 {prof.get('boost') or '—'} m/s"
            else:
                self.g_speed.note = "该船极速未收录 · 量程随实测"
            self.g_speed.set_value(spd)
            boost = ins.get("boost") or {}
            thrust = boost.get("output")
            # 加力余量：数字面板主读数/主进度条显示 reserves，底部副读数为 output。
            self.g_thrust.accent = GOLD if boost.get("engaged") else CYAN_B
            self.g_thrust.set_value(thrust, engaged=bool(boost.get("engaged")),
                                    reserves=boost.get("reserves"),
                                    critical=bool(boost.get("critical")))
            # --- 氢 / 量子燃料：数字读数改为「当前SCU/油箱容量SCU」 ---
            h_pct, q_pct = ins.get("hydrogen_fuel"), ins.get("quantum_fuel")
            scu = ins.get("fuel_scu") or {}
            if not scu:
                # 样本帧/旧缓存可能没有 fuel_scu；按 class_name 现场换算，口径与 normalize 相同。
                scu = core.fuel_scu(cls, h_pct, q_pct) or {}
            self.g_hydrogen.set_value(h_pct)
            self.g_quantum.set_value(q_pct)
            h_cap = scu.get("hydrogen_capacity")
            q_cap = scu.get("quantum_capacity")
            if h_cap is not None and scu.get("hydrogen") is not None:
                self.g_hydrogen.set_fuel_scu(scu.get("hydrogen"), h_cap)
                self.g_hydrogen.setToolTip(
                    f"氢燃料 {float(scu.get('hydrogen')):.2f} / {float(h_cap):.2f} SCU")
            else:
                self.g_hydrogen.set_fuel_scu(None, None)
                if h_cap is None:
                    tip = "该船油箱容量未收录，无法把百分比换算成 SCU；表盘仍显示真实液位百分比。"
                else:
                    tip = "氢燃料液位尚未上报。"
                self.g_hydrogen.setToolTip(tip)
            self.g_hydrogen.note = ""
            if q_cap is not None and scu.get("quantum") is not None:
                self.g_quantum.set_fuel_scu(scu.get("quantum"), q_cap)
                self.g_quantum.setToolTip(
                    f"量子燃料 {float(scu.get('quantum')):.2f} / {float(q_cap):.2f} SCU")
            else:
                self.g_quantum.set_fuel_scu(None, None)
                if q_cap is None and q_pct is None:
                    tip = "该船未配备量子油箱（遥测未上报 quantum_fuel）。"
                elif q_cap is None:
                    tip = "该船油箱容量未收录，无法把百分比换算成 SCU；表盘仍显示真实液位百分比。"
                else:
                    tip = "量子燃料液位尚未上报。"
                self.g_quantum.setToolTip(tip)
            self.g_quantum.note = ""
            # --- 过载 G：数字面板 ---
            gm = ins.get("g_meter") or {}
            self.g_panel.set_value(gm.get("current"), gm.get("max"))
        else:
            for g in (self.g_speed, self.g_thrust, self.g_hydrogen, self.g_quantum):
                g.set_value(None)
            self.g_panel.set_value(None)
            self.g_hydrogen.set_fuel_scu(None, None)
            self.g_quantum.set_fuel_scu(None, None)
            self.g_hydrogen.note = ""
            self.g_quantum.note = ""
            self.g_hydrogen.setToolTip("")
            self.g_quantum.setToolTip("")
            self.g_speed.note = ""

        # 护盾弧 + 舰影
        if has_v:
            sh = v.get("shields")
            # 用原始双语名称按当前界面语言取；切换语言时无需重启即可重新取词。
            raw_name = v.get("name_raw") or v.get("name") or ""
            name = localization.display_name(raw_name, "") or v.get("class_name") or "未知载具"
            mfr = localization.manufacturer(v.get("manufacturer_raw") or v.get("manufacturer") or "")
            vtype = v.get("type") or ""
            if sh and sh.get("faces"):
                self.arcs.set_shields(sh.get("faces"), sh.get("level"), True)
                lvl = sh.get("level")
                faces = sh.get("faces") or []
                self.ship_panel.set_right(f"总护盾 {lvl:.0f}%" if lvl is not None else "护盾已上报", T.CYAN_B)
            else:
                self.arcs.set_shields(None, None, True)
                self.ship_panel.set_right("该载具未上报护盾", MUTED)
            self.ship_line.setText(f"{name}   ·   {mfr}   ·   {vtype}")
            self._ship_title = name
            # 罗盘 & 升降
            self.compass.set_heading(ins.get("heading") if ins else None)
            self.vspeed.set_value(ins.get("vertical_speed") if ins else None)
            alt = ins.get("altitude") if ins else None
            ralt = ins.get("radar_altitude") if ins else None
            self.compass_meta.setText(
                f"海拔 {T.fmt(alt, 0)} m   ·   雷达离地 {T.fmt(ralt, 1)} m   ·   大气密度 {T.fmt(ins.get('air_density'), 3) if ins else '—'} kg/m³")
        else:
            self.arcs.set_shields(None, None, False)
            self.ship_panel.set_right("无数据", DIM)
            self.ship_line.setText("未检测到载具 · 当前可能处于步行 / 菜单 / 加载")
            self.compass.set_heading(None)
            self.vspeed.set_value(None)
            self.compass_meta.setText("海拔 —   ·   雷达离地 —   ·   大气密度 —")

        # 底部胶囊
        items = []
        if has_v:
            mm = v.get("master_mode") or {}
            items.append(("主模式", mm.get("mode") or "—",
                          GOLD if "战斗" in str(mm.get("mode")) else CYAN_B))
            mode_txt = "着陆" if st.get("landed") else "飞行中"
            items.append(("飞行状态", mode_txt, GREEN if st.get("landed") else CYAN_B))
            items.append(("起落架", st.get("gear") or "—",
                          GREEN if st.get("gear") == "已展开" else (ORANGE if st.get("gear") in ("展开中", "收起中") else MUTED)))
            items.append(("垂直起降", st.get("vtol") or "—", MUTED))
            doors = v.get("doors") or {}
            items.append(("舱门", f"{doors.get('open','—')} / {doors.get('lock','—')}", MUTED))
            qt = v.get("quantum_travel") or {}
            items.append(("量子引擎", qt.get("state") or "—",
                          CYAN_B if qt.get("state") in ("待机", "关闭") else GOLD))
            bst = ins.get("boost") or {}
            items.append(("加力", "启用" if bst.get("engaged") else "未启用",
                          GOLD if bst.get("engaged") else MUTED))
            ast = actor.get("state") or {}
            loc = ast.get("location") or {}
            place = " / ".join((loc.get("path") or [])[-2:]) or "—"
            items.append(("位置", place, TEXT))
            items.append(("司法管辖", loc.get("jurisdiction") or "—", MUTED))
        elif actor:
            ast = actor.get("state") or {}
            loc = ast.get("location") or {}
            op_mode = ast.get("operator_mode") or "—"
            if op_mode in ("—", "未知") and ast.get("operator_mode_present") is False:
                op_mode = i18n.pick("未上报（仅就座时）", "Not reported (seated only)")
            items.append(("操作模式", op_mode, CYAN_B))
            items.append(("姿态", ast.get("locomotion") or "—", TEXT))
            items.append(("位置", " / ".join((loc.get("path") or [])[-2:]) or "—", TEXT))
            items.append(("司法管辖", loc.get("jurisdiction") or "—", MUTED))
        self.chips.set_items(items)


# ===========================================================================
# 合并进飞行页的「舰船系统摘要」：原飞船页的动力/武备/IFCS 关键信息
# ===========================================================================
class ShipBriefWidget(QWidget):
    """紧凑的系统摘要：动力状态 + 船体 + 武备 + IFCS 启用计数（全部来自当前遥测帧）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._d = None
        self.setMinimumHeight(102)
        self.setMaximumHeight(132)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        T.register_repaint(self)

    def sizeHint(self):
        return QSize(480, 124)

    def set_frame(self, d):
        self._d = d or {}
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        d = self._d or {}
        v = d.get("vehicle") or {}
        if not v:
            draw_text(p, QRectF(0, 0, w, h), "未接入载具 · 无舰船系统数据", font(11.5), DIM,
                      Qt.AlignCenter)
            p.end()
            return
        ins = ((v.get("flight") or {}).get("instruments") or {})
        power = v.get("power") or {}
        qt = v.get("quantum_travel") or {}
        ann = v.get("annunciators") or {}
        lw = int(w * 0.54)
        x2 = lw + 12
        rw = max(80, w - x2)
        fh = font(11.2, 600, spacing=0.6)
        fl = font(10.8, 500)
        fv = font(10.8, 600)
        # 左列：动力与系统（3 列 × 3 行）
        draw_text(p, QRectF(0, 0, lw, 17), "动力与系统", fh, MUTED)
        st = ((v.get("flight") or {}).get("settings") or {})
        n_act = sum(1 for z in st.values() if (z or {}).get("active"))
        if st:
            draw_text(p, QRectF(lw - 110, 0, 110, 17), f"IFCS {n_act}/{len(st)} 启用",
                      font(10.3, 500, digit=True), DIM, Qt.AlignRight | Qt.AlignVCenter)

        def pstate(*keys):
            vals = [power.get(k) for k in keys if k in power]
            if not vals:
                return "未上报", DIM
            return ("在线", CYAN_B) if any(vals) else ("离线", ORANGE)

        rows = [("电力",) + pstate("反应堆"), ("武器",) + pstate("武器")]
        th_on = power.get("主引擎")
        if th_on is None:
            rows.append(("推进器", "未上报", DIM))
        elif not th_on:
            rows.append(("推进器", "离线", ORANGE))
        else:
            out = (ins.get("boost") or {}).get("output")
            rows.append(("推进器", f"在线 {out:.0f}%" if out is not None else "在线", CYAN_B))
        rows += [("护盾",) + pstate("护盾发生器", "护盾发射器"), ("冷却",) + pstate("冷却")]
        qst = qt.get("state")
        if qst is None:
            rows.append(("量子", "未上报", DIM))
        elif qst in ("待机", "关闭"):
            rows.append(("量子", qst, CYAN_B if qst == "待机" else MUTED))
        else:
            rows.append(("量子", qst, GOLD))
        rows.append(("雷达",) + pstate("传感器"))
        hp = v.get("health")
        rows.append(("船体", f"{hp:.0f}%" if hp is not None else "未上报",
                     T.level_color(hp) if hp is not None else DIM))
        cw = lw / 3.0
        for i, (lb, val, col) in enumerate(rows[:9]):
            rr, cc = i // 3, i % 3
            yy = 19.0 + rr * 23.0
            xx = cc * cw
            draw_text(p, QRectF(xx, yy, cw, 19), lb, fl, MUTED)
            draw_text(p, QRectF(xx, yy, cw - 3, 19), val, fv, col, Qt.AlignRight | Qt.AlignVCenter)

        # 右列：武备与对抗措施（官方枚举 DECOY/NOISE → 诱饵弹/噪声场）
        draw_text(p, QRectF(x2, 0, rw, 17), "武备与对抗措施", fh, MUTED)
        wdata = d.get("weapons") or {}
        if not wdata:
            draw_text(p, QRectF(x2, 20, rw, 19), "未上报（可能不在驾驶/炮塔位）", fl, DIM)
            p.end()
            return
        ws = wdata.get("weapons") or []
        ready = sum(1 for z in ws if z.get("ready"))
        powered = sum(1 for z in ws if z.get("powered"))
        draw_text(p, QRectF(x2, 19, rw, 19), f"就绪 {ready}/{len(ws)} · 已通电 {powered}/{len(ws)}",
                  fv, CYAN_B if ready else MUTED)
        cms = wdata.get("countermeasures") or []
        y = 38.0
        if cms:
            cmt = "对抗措施 " + " · ".join(f"{c.get('type') or '对抗措施'} {c.get('amount', '—')}"
                                           for c in cms)
            draw_text(p, QRectF(x2, y, rw, 19), cmt, fl,
                      GOLD if min((c.get("amount") or 0) for c in cms) > 3 else RED)
            y += 19.0
        max_lines = max(0, int((h - y - 2) // 19.0))
        ship_class = ((d.get("vehicle") or {}).get("class_name") or "")
        for i, x in enumerate(ws[:max_lines]):
            nm = (localization.weapon_name(x.get("name") or "", ship_class=ship_class)
                  or x.get("display") or "—")
            state = "就绪" if x.get("ready") else ("通电" if x.get("powered") else "离线")
            col = GREEN if x.get("ready") else (MUTED if x.get("powered") else ORANGE)
            draw_text(p, QRectF(x2, y, rw - 42, 19), nm, fl, TEXT)
            draw_text(p, QRectF(x2 + rw - 42, y, 42, 19), state, fv, col,
                      Qt.AlignRight | Qt.AlignVCenter)
            y += 19.0
        p.end()


# ===========================================================================
# 飞船综合监控（社区 MFD 式布局）
# ===========================================================================
SIM_LABELS = {
    "reactor": ("电力", "reactor"),
    "weapons": ("武器", "weapons"),
    "thrusters": ("推进器", "thrusters"),
    "shields": ("护盾", "shields"),
    "cooling": ("冷却", "cooling"),
    "quantum": ("量子引擎", "quantum"),
    "radar": ("雷达", "radar"),
}


class StatusList(QWidget):
    """左列系统状态列表：每行 图标点 + 名称 + 右对齐状态值。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []      # [(label, state_text, color)]
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_rows(self, rows):
        self._rows = rows
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        if not self._rows:
            draw_text(p, QRectF(0, 0, self.width(), self.height()), "无数据", font(13), DIM, Qt.AlignCenter)
            p.end()
            return
        n = len(self._rows)
        rh = self.height() / n
        for i, (label, state, color) in enumerate(self._rows):
            y = i * rh
            cy = y + rh / 2
            paint_led(p, 10, cy, 4.0, color, on=(state not in ("离线", "未上报", "—")))
            draw_text(p, QRectF(26, y, self.width() * 0.6, rh), label, font(14.5, 500), TEXT)
            draw_text(p, QRectF(self.width() * 0.45, y, self.width() * 0.55, rh), state,
                      font(14.0, 600), color, Qt.AlignRight | Qt.AlignVCenter)
            if i < n - 1:
                p.setPen(QPen(alpha(LINE, 200), 1.0))
                p.drawLine(QPointF(6, y + rh), QPointF(self.width() - 6, y + rh))
        p.end()


def speed_range(v: dict, ins: dict, prev: float = 0.0) -> float:
    """航速量程：按船型极速档案（跃迁/NAV→nav，否则加力→SCM）与实测速度取大；未知不封顶。"""
    prof = v.get("speed_profile") or {}
    mm = (v.get("master_mode") or {}).get("mode") or ""
    qt_state = (v.get("quantum_travel") or {}).get("state") or ""
    cap = prev
    if prof:
        if qt_state == "跃迁中" and prof.get("nav"):
            cap = max(cap, float(prof["nav"]) * 1.1)
        elif "NAV" in mm and prof.get("nav"):
            cap = max(cap, float(prof["nav"]) * 1.1)
        elif prof.get("boost"):
            cap = max(cap, float(prof["boost"]) * 1.1)
        elif prof.get("scm"):
            cap = max(cap, float(prof["scm"]) * 1.15)
    spd = ins.get("speed")
    if spd is not None:
        cap = max(cap, float(spd) * 1.15)
    return cap if cap > 0 else 300.0


class SpeedBar(QWidget):
    """右侧航速条：量程按船型极速自适应 + 实际航速填充 + 大数字。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._speed = None
        self._vmax = 300.0
        self.setMinimumHeight(120)
        T.register_repaint(self)

    def set_speed(self, v, vmax=None):
        if vmax:
            self._vmax = float(vmax)
        self._speed = None if v is None else max(0.0, min(self._vmax * 1.2, float(v)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        # 大数字
        txt = f"{self._speed:.0f}" if self._speed is not None else "—"
        draw_text(p, QRectF(0, 0, w * 0.62, 38), txt, font(30, 700, digit=True),
                  TEXT if self._speed is not None else DIM)
        draw_text(p, QRectF(w * 0.55, 8, w * 0.45, 26), "m/s", font(15, 500), MUTED,
                  Qt.AlignRight | Qt.AlignVCenter)
        # 条形轨道
        x0, y0, bw, bh = 0.0, 50.0, w, 10.0
        p.setPen(Qt.NoPen)
        p.setBrush(T.TRACK)
        p.drawRoundedRect(QRectF(x0, y0, bw, bh), 5, 5)
        if self._speed is not None:
            frac = max(0.0, min(1.0, self._speed / self._vmax))
            col = CYAN_B if self._speed < self._vmax * 0.8 else ORANGE
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x0, y0, max(bh, bw * frac), bh), 5, 5)
        # 刻度（0 / 半程 / 满量程，随自适应量程变化）
        p.setPen(QPen(alpha(MUTED, 180), 1.0))
        for i in range(11):
            x = x0 + bw * i / 10.0
            p.drawLine(QPointF(x, y0 + bh + 2), QPointF(x, y0 + bh + (8 if i % 5 == 0 else 5)))
        f = font(10.5, 500, digit=True)
        vm = self._vmax
        for frac, val in ((0.0, 0.0), (0.5, vm / 2), (1.0, vm)):
            x = x0 + bw * frac
            align = Qt.AlignLeft if frac == 0 else (Qt.AlignRight if frac == 1 else Qt.AlignHCenter)
            rx = x if frac == 0 else (x - 48 if frac == 1 else x - 24)
            draw_text(p, QRectF(rx, y0 + bh + 8, 48, 16), f"{val:.0f}", f, MUTED, align)
        p.end()


class _GaugeFrame(QWidget):
    """给航速/燃油三只仪表用的统一卡片框（与推力/过载/罗盘卡片同款深色圆角边）。"""

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_card(p, QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0), 14, BG1)
        p.end()


class _HullBar(QWidget):
    """Compact hull bar placed at the bottom of the centre ship card."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pct = None
        self.setFixedHeight(42)
        self.setToolTip("船体耐久来自官方 vehicle.state.health；未上报时不显示百分比。")
        T.register_repaint(self)

    def set_value(self, pct):
        try:
            self._pct = None if pct is None else max(0.0, min(100.0, float(pct)))
        except (TypeError, ValueError):
            self._pct = None
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        paint_card(p, QRectF(0.5, 0.5, w - 1, h - 1), 10, alpha(BG2, 210))
        draw_text(p, QRectF(12, 0, 56, h), "船体", font(12.0, 600), MUTED)
        bx = 64.0
        bw = max(30.0, w - bx - 78.0)
        col = T.level_color(self._pct) if self._pct is not None else DIM
        paint_bar(p, bx, h / 2.0 - 5.0, bw, 10.0, self._pct, col, segments=10)
        draw_text(p, QRectF(w - 72, 0, 62, h),
                  f"{self._pct:.0f}%" if self._pct is not None else "—",
                  font(15.0, 700, digit=True), col if self._pct is not None else DIM,
                  Qt.AlignRight | Qt.AlignVCenter)
        p.end()


class _ShipControlButton(QPushButton):
    """Annunciator-style ship control: dark when inactive, lit when telemetry says on."""

    def __init__(self, label: str, parent=None):
        super().__init__(label, parent)
        self._lit = False
        self._tone = CYAN_B
        self._momentary = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFont(font(11.8, 600))
        T.register_repaint(self)

    def set_lamp(self, lit: bool, tone: QColor | None = None, momentary: bool = False):
        lit = bool(lit)
        tone = tone or CYAN_B
        if lit == self._lit and tone == self._tone and momentary == self._momentary:
            return
        self._lit, self._tone, self._momentary = lit, tone, momentary
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        enabled = self.isEnabled()
        hover = enabled and self.underMouse()
        accent = self._tone
        if self._lit:
            bg = alpha(accent, 54 if enabled else 28)
            border = accent if enabled else alpha(accent, 145)
            fg = QColor("#F4FAFF") if enabled else alpha(accent, 220)
        elif hover:
            bg, border, fg = alpha(CYAN, 22), alpha(CYAN_B, 180), TEXT
        else:
            bg = BG1 if enabled else alpha(BG1, 170)
            border = LINE_HI if enabled else LINE
            fg = MUTED if enabled else DIM
        p.setPen(QPen(border, 1.2 if self._lit else 1.0))
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6.0, 6.0)
        led_col = accent if self._lit else (DIM if not enabled else alpha(MUTED, 190))
        cx, cy = 13.0, h / 2.0
        if self._lit:
            glow = QRadialGradient(cx, cy, 9.0)
            glow.setColorAt(0.0, alpha(accent, 135))
            glow.setColorAt(1.0, alpha(accent, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
        paint_led(p, cx, cy, 3.5, led_col, on=self._lit)
        fm = QFontMetricsF(self.font())
        avail = max(8.0, w - 26.0 - 6.0)
        shown = fm.elidedText(i18n.tr(self.text()), Qt.ElideRight, avail)
        p.setFont(self.font())
        p.setPen(fg)
        p.drawText(QRectF(25.0, 0.0, avail, float(h)),
                   int(Qt.AlignLeft | Qt.AlignVCenter), shown)
        p.end()


class BoostReadout(QWidget):
    """「加力」紧凑读数（无边框，用户样图样式）：∧ 加力 + 分段余量条 + 百分比 + 增益行。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._reserves = None
        self._output = None
        self._engaged = False
        self._critical = False
        self.setMinimumSize(92, 170)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip(
            "加力余量（reserves）：剩余加力燃料，即游戏 HUD 的加力条；下方为当前加力推力输出。"
            "\n字段来自官方遥测 vehicle.state.flight.instruments.boost。")
        T.register_repaint(self)

    def set_data(self, boost: dict | None):
        boost = boost or {}
        self._reserves = None if boost.get("reserves") is None else float(boost["reserves"])
        self._output = None if boost.get("output") is None else float(boost["output"])
        self._engaged = bool(boost.get("engaged"))
        self._critical = bool(boost.get("critical"))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        col = RED if self._critical else (GOLD if self._engaged else CYAN_B)
        # ∧ 加力（图例样式：小箭头 + 标签）
        p.setPen(QPen(col, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(QPointF(8, 26), QPointF(15, 18))
        p.drawLine(QPointF(15, 18), QPointF(22, 26))
        draw_text(p, QRectF(28, 10, w - 34, 20), i18n.pick("加力", "BOOST"),
                  font(13.5, 650, spacing=1.5), MUTED)
        val = self._reserves
        seg_n, seg_w, seg_h, gap = 8, (w - 28) / 8.0, 9.0, 3.0
        y = 40
        # 归一化帧的 reserves/output 已是百分比（×100），不再重复换算
        filled = 0.0 if val is None else max(0.0, min(1.0, val / 100.0))
        lit = filled * seg_n
        for i in range(seg_n):
            on = (i + 1) <= lit
            f = min(1.0, max(0.0, lit - i))
            c = QColor(col) if on else QColor(LINE)
            if 0 < f < 1:
                c = QColor(LINE)
            c.setAlphaF(1.0 if on else 0.85)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(6 + i * (seg_w + gap), y, seg_w, seg_h), 2.5, 2.5)
        draw_text(p, QRectF(6, y + 16, w - 12, 30),
                  f"{val:.1f}%" if val is not None else "—",
                  font(24, 700, digit=True), col if val is not None else DIM)
        # 增益（output）行
        y2 = y + 54
        draw_text(p, QRectF(6, y2, w - 12, 18), i18n.pick("加力增益", "GAIN"),
                  font(11.5, 500), MUTED)
        out = self._output
        p.setPen(QPen(alpha(LINE, 200), 1))
        p.drawLine(QPointF(6, y2 + 22), QPointF(w - 6, y2 + 22))
        draw_text(p, QRectF(6, y2 + 26, w - 12, 20),
                  f"{out:.1f}%" if out is not None else "—",
                  font(13.5, 650, digit=True), CYAN_B if out else DIM)
        p.end()


class GForceReadout(QWidget):
    """「过载」紧凑读数（无边框）：过载 + 当前值 + 峰值 + 分段 G 条（量程随 g_meter.max）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cur = None
        self._peak = None
        self._max = 2.8
        self.setMinimumSize(92, 170)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setToolTip(
            "过载（g_meter）：当前 G 值与峰值保持；分段条量程随上报的 g_meter.max 自适应。"
            "\n字段来自官方遥测 vehicle.state.flight.instruments.g_meter。")
        T.register_repaint(self)

    def set_data(self, cur, gmax=None):
        self._cur = None if cur is None else float(cur)
        if gmax is None:
            self._max = 2.8
        else:
            try:
                self._max = max(1.0, float(gmax))
            except (TypeError, ValueError):
                self._max = 2.8
        if self._cur is None:
            self._peak = None
        else:
            self._peak = self._cur if self._peak is None else max(self._peak, self._cur)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        col = CYAN_B
        draw_text(p, QRectF(8, 10, w - 16, 20), i18n.pick("过载", "G-FORCE"),
                  font(13.5, 650, spacing=1.5), MUTED)
        draw_text(p, QRectF(6, 34, w - 12, 34),
                  f"{self._cur:.2f} g" if self._cur is not None else "—",
                  font(24, 700, digit=True), TEXT if self._cur is not None else DIM)
        draw_text(p, QRectF(6, 72, w - 12, 18),
                  (i18n.pick("峰值", "PEAK") + f" {self._peak:.2f} g") if self._peak is not None
                  else (i18n.pick("峰值", "PEAK") + " —"),
                  font(11.5, 500, digit=True), MUTED)
        seg_n, seg_w, seg_h, gap = 8, (w - 28) / 8.0, 9.0, 3.0
        y = 100
        filled = 0.0 if self._cur is None else max(0.0, min(1.0, self._cur / self._max))
        lit = filled * seg_n
        for i in range(seg_n):
            on = (i + 1) <= lit
            c = QColor(GOLD if on else LINE)
            c.setAlphaF(1.0 if on else 0.85)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(6 + i * (seg_w + gap), y, seg_w, seg_h), 2.5, 2.5)
        draw_text(p, QRectF(6, y + 16, w - 12, 18),
                  f"0 g — {self._max:.1f} g", font(10.5, 500, digit=True), DIM)
        p.end()


class ShipPage(QWidget):
    """社区 MFD 风格『飞船综合监控』：整行仪表带（方向靠右）· 左系统状态 · 中舰影/船体 · 右列飞船控制+武备（与舰船识别同高）。"""

    action = Signal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._frame = {}
        self._available_actions = None
        self._ship_buttons: dict[str, _ShipControlButton] = {}
        self._visible_ops: tuple[str, ...] = ship_actions.sanitize_button_list(None)
        self._pending: dict[str, tuple[object, float]] = {}
        self._flash_until: dict[str, float] = {}
        self._result_seq = 0
        self._glow_timer = QTimer(self)
        self._glow_timer.setSingleShot(True)
        self._glow_timer.timeout.connect(lambda: self._refresh_ship_buttons())
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        # ---- 顶部飞行仪表带（v1.2.1：恢复原版飞船页后把飞行仪表加进来）----
        # 航速大表 / 两只小燃油表 / 推力数字 / 过载 G / 航向带。原飞船页的右侧航速条被
        # 指针大表取代；其余系统状态、IFCS、护盾、武备、告警灯、高度、位置全部保留。
        strip = QHBoxLayout()
        strip.setSpacing(6)
        self.g_speed = AnalogGauge("航速", "m/s", 300, 0, 0, major_div=0, accent=CYAN_B)
        self.g_hydrogen = AnalogGauge("氢燃料", "", 100, 0, 1, major_div=10, accent=GREEN,
                                      zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                      icon="fuel", dial_scale=0.80, title_below=True)
        self.g_quantum = AnalogGauge("量子燃料", "", 100, 0, 1, major_div=10, accent=PURPLE,
                                     zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                     icon="quantum", dial_scale=0.80, title_below=True)
        self.boost_ro = BoostReadout()
        self.gforce_ro = GForceReadout()
        self.compass = CompassTape()
        # 恢复旧版整行仪表带的比例：表组 47.5 / 加力 13 / 过载 13 / 航向 26.5。
        # （用户要求航向带再向左延伸一点，因此由 24% 调整为 26.5%。）
        for gw in (self.g_speed, self.g_hydrogen, self.g_quantum, self.compass):
            gw.setMinimumHeight(160)
        # 三只表限宽靠拢（表盘直径受行高限制，宽控件只会产生两侧空白）
        self.g_speed.setMaximumWidth(178)
        self.g_hydrogen.setMaximumWidth(128)
        self.g_quantum.setMaximumWidth(128)
        for gw in (self.g_speed, self.g_hydrogen, self.g_quantum):
            gw.setMinimumWidth(110)
        self.compass.setMinimumWidth(200)
        self._speed_cap = 300.0
        self._speed_class = None
        # 航速 + 氢/量子三只仪表统一放进一个卡片框里（用户要求：航速仪表盘用框框起来）。
        self.gauge_frame = _GaugeFrame()
        gf = QHBoxLayout(self.gauge_frame)
        gf.setContentsMargins(2, 0, 2, 0)
        gf.setSpacing(0)
        gf.addWidget(self.g_speed, 30)
        gf.addWidget(self.g_hydrogen, 20)
        gf.addWidget(self.g_quantum, 20)
        strip.addWidget(self.gauge_frame, 0)
        # 航向带移到原「加力余量 / 过载 G」位置并占满剩余宽度（加力/过载移入舰船识别卡）
        strip.addWidget(self.compass, 1)
        root.addLayout(strip, 0)

        mid = QHBoxLayout()
        mid.setSpacing(10)

        # 左列：系统状态 + 飞行辅助
        left_w = QWidget()
        left = QVBoxLayout(left_w)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(10)
        self.p_status = Panel("系统状态", "", pad=10, title_h=28)
        self.status_list = StatusList()
        self.status_list.setMinimumHeight(136)
        self.p_status.body.addWidget(self.status_list, 1)
        left.addWidget(self.p_status, 1)
        self.p_ifcs = Panel("飞行辅助 · IFCS", "", pad=10, title_h=28)
        self.ifcs_rows = MetricGrid([], cols=2, row_h=21)
        self.p_ifcs.body.addWidget(self.ifcs_rows)
        left.addWidget(self.p_ifcs)
        mid.addWidget(left_w, 3)

        # 中央
        self.p_center = Panel("舰船识别", "", pad=12, title_h=32)
        self.ship_name = QLabel("未接入载具")
        self.ship_name.setFont(font(22, 700))
        self.ship_name.setStyleSheet("color:#DCEBF2;")
        self.p_center.body.addWidget(self.ship_name)
        self.ship_sub = QLabel("舰船识别")
        self.ship_sub.setFont(font(12))
        self.ship_sub.setStyleSheet("color:#7C99A8;")
        self.p_center.body.addWidget(self.ship_sub)
        # 护盾环左右两侧：左=加力余量，右=过载 G（原顶部两块面板移入本卡）
        center_row = QHBoxLayout()
        center_row.setSpacing(8)
        center_row.addWidget(self.boost_ro, 0)
        self.arcs = ShieldArcs()
        self.arcs.setMinimumWidth(210)
        center_row.addWidget(self.arcs, 1)
        center_row.addWidget(self.gforce_ro, 0)
        self.p_center.body.addLayout(center_row)
        self.hull_bar = _HullBar()
        self.p_center.body.addWidget(self.hull_bar)
        mid.addWidget(self.p_center, 5)

        # 右列
        right_w = QWidget()
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        self.p_actions = Panel("飞船控制", "官方动作", pad=10, title_h=30, spacing=3)
        self.actions_host = QWidget()
        self.actions_host.setStyleSheet("background:transparent;")
        self.actions_grid = QGridLayout(self.actions_host)
        self.actions_grid.setContentsMargins(0, 0, 0, 0)
        self.actions_grid.setHorizontalSpacing(7)
        self.actions_grid.setVerticalSpacing(5)
        self.actions_grid.setAlignment(Qt.AlignTop)
        self.actions_grid.setColumnStretch(0, 1)
        self.actions_grid.setColumnStretch(1, 1)
        self.actions_hint = QLabel("在「飞船按钮」页可增删控制")
        self.actions_hint.setFont(font(10.2))
        self.actions_hint.setAlignment(Qt.AlignCenter)
        self.actions_hint.setStyleSheet(f"color:{T.DIM.name()}; background:transparent; padding-top:3px;")
        self.actions_scroll = QScrollArea()
        self.actions_scroll.setWidgetResizable(True)
        self.actions_scroll.setFrameShape(QFrame.NoFrame)
        self.actions_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.actions_scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:none;}"
            "QScrollBar:vertical{background:transparent;width:7px;margin:1px;}"
            "QScrollBar::handle:vertical{background:#1C3A4A;border-radius:3px;min-height:24px;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}")
        self.actions_scroll.setWidget(self.actions_host)
        self.p_actions.body.addWidget(self.actions_scroll, 1)
        self.lb_action_result = QLabel("等待官方动作列表")
        self.lb_action_result.setFont(font(10.5))
        self.lb_action_result.setFixedHeight(16)
        self.lb_action_result.setStyleSheet(f"color:{T.DIM.name()};")
        self.p_actions.body.addWidget(self.lb_action_result)
        right.addWidget(self.p_actions, 1)
        # 量子跃迁卡（v1.9.6）：校准/充能阶段在本卡内显示螺旋充能动画；
        # 真正进入跃迁中时由主窗口状态机自动切到全屏量子跃迁页。
        self.p_qt = Panel("量子跃迁", "", pad=10, title_h=28)
        qt_row = QHBoxLayout()
        qt_row.setSpacing(10)
        self.qt_charge = QuantumCharge()
        self.qt_charge.setMinimumSize(92, 92)
        self.qt_charge.setMaximumSize(118, 118)
        self.qt_charge.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        qt_row.addWidget(self.qt_charge, 0, Qt.AlignVCenter)
        qt_info = QVBoxLayout()
        qt_info.setSpacing(2)
        self.lb_qt_state = QLabel("—")
        self.lb_qt_state.setFont(font(15, 700, spacing=1.5))
        self.lb_qt_state.setStyleSheet(f"color:{T.MUTED.name()};")
        qt_info.addWidget(self.lb_qt_state)
        self.lb_qt_dest = QLabel("目的地 —")
        self.lb_qt_dest.setFont(font(12.5, 500))
        self.lb_qt_dest.setStyleSheet(f"color:{T.TEXT.name()};")
        self.lb_qt_dest.setWordWrap(False)
        self.lb_qt_dest.setMinimumWidth(60)
        qt_info.addWidget(self.lb_qt_dest)
        self.lb_qt_fuel = QLabel("量子燃料 —")
        self.lb_qt_fuel.setFont(font(12, 600))
        self.lb_qt_fuel.setStyleSheet(f"color:{T.MUTED.name()};")
        self.lb_qt_fuel.setMinimumWidth(60)
        qt_info.addWidget(self.lb_qt_fuel)
        self.qt_bars = ChargeBars()
        qt_info.addWidget(self.qt_bars, 1)
        qt_row.addLayout(qt_info, 1)
        self.p_qt.body.addLayout(qt_row)
        right.addWidget(self.p_qt, 0)
        # 右列按旧版布局上下叠放：飞船控制 + 武备与对抗措施，整列与舰船识别同高。
        self.p_wpn = Panel("武备与对抗措施", "", pad=10, title_h=30, spacing=4)
        self.wpn_rows = MetricGrid([], cols=1, row_h=19)
        self.p_wpn.body.addWidget(self.wpn_rows)
        right.addWidget(self.p_wpn, 0)
        mid.addWidget(right_w, 4)
        root.addLayout(mid, 1)

        # 底部三张卡（旧版布局）：告警灯 / 高度 / 位置与司法管辖
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.p_alert = Panel("告警灯", "", pad=10, title_h=28)
        self.alert_host = _AlertRow()
        self.p_alert.body.addWidget(self.alert_host)
        bottom.addWidget(self.p_alert, 4)

        self.p_alt = Panel("高度", "", pad=10, title_h=28)
        self.alt_rows = MetricGrid([], cols=1, row_h=24)
        self.p_alt.body.addWidget(self.alt_rows)
        bottom.addWidget(self.p_alt, 3)

        self.p_loc = Panel("位置与司法管辖", "", pad=10, title_h=28)
        self.loc_rows = MetricGrid([], cols=1, row_h=24)
        self.p_loc.body.addWidget(self.loc_rows)
        bottom.addWidget(self.p_loc, 4)

        root.addLayout(bottom, 0)
        self._rebuild_ship_buttons()

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        self._frame = d
        v = d.get("vehicle") or {}
        actor = d.get("actor") or {}
        fl = v.get("flight") or {}
        ins = fl.get("instruments") or {}
        st = fl.get("state") or {}
        has_v = bool(v)

        # ---- 顶部仪表带：航速 / 氢 / 量子 / 推力 / 过载 G / 航向 ----
        if has_v and ins:
            cls = v.get("class_name")
            if cls != self._speed_class:
                self._speed_class = cls
                self._speed_cap = 0.0
            cap = speed_range(v, ins, self._speed_cap)
            step = AnalogGauge._nice_step(cap, 6)
            vmax = math.ceil(cap / step - 1e-9) * step
            if abs(self.g_speed.vmax - vmax) > 0.01:
                self.g_speed.vmax = vmax
                self.g_speed.major_step = step
            self._speed_cap = cap
            prof = v.get("speed_profile") or {}
            self.g_speed.note = (f"SCM {prof.get('scm') or '—'} · 加力 {prof.get('boost') or '—'} m/s"
                                 if prof else "该船极速未收录 · 量程随实测")
            self.g_speed.set_value(ins.get("speed"))

            h_pct, q_pct = ins.get("hydrogen_fuel"), ins.get("quantum_fuel")
            sc = ins.get("fuel_scu") or core.fuel_scu(cls, h_pct, q_pct) or {}
            self.g_hydrogen.set_value(h_pct)
            self.g_quantum.set_value(q_pct)
            hcap, qcap = sc.get("hydrogen_capacity"), sc.get("quantum_capacity")
            if hcap is not None and sc.get("hydrogen") is not None:
                hd = 3 if hcap < 10.0 else 2
                self.g_hydrogen.set_fuel_scu(sc["hydrogen"], hcap)
                self.g_hydrogen.setToolTip(f"氢燃料 {float(sc['hydrogen']):.{hd}f} / {float(hcap):.{hd}f} SCU"
                                           + (f"（{float(h_pct):.1f}%）" if h_pct is not None else ""))
            else:
                self.g_hydrogen.set_fuel_scu(None, None)
                self.g_hydrogen.setToolTip("该船油箱容量未收录，无法把百分比换算成 SCU；表盘仍显示真实液位。" if hcap is None
                                           else "氢燃料液位尚未上报。")
            if qcap is not None and sc.get("quantum") is not None:
                qd = 3 if qcap < 10.0 else 2
                self.g_quantum.set_fuel_scu(sc["quantum"], qcap)
                self.g_quantum.setToolTip(f"量子燃料 {float(sc['quantum']):.{qd}f} / {float(qcap):.{qd}f} SCU"
                                          + (f"（{float(q_pct):.1f}%）" if q_pct is not None else ""))
            else:
                self.g_quantum.set_fuel_scu(None, None)
                self.g_quantum.setToolTip(
                    "该船未配备量子油箱（遥测未上报 quantum_fuel）。" if (qcap is None and q_pct is None)
                    else ("该船油箱容量未收录，无法把百分比换算成 SCU；表盘仍显示真实液位。" if qcap is None
                          else "量子燃料液位尚未上报。"))
            self.g_hydrogen.note = ""
            self.g_quantum.note = ""

            boost = ins.get("boost") or {}
            self.boost_ro.set_data(boost)
            gm = ins.get("g_meter") or {}
            self.gforce_ro.set_data(gm.get("current"), gm.get("max"))
            hdg = ins.get("heading")
            self.compass.set_heading(hdg)
            self.compass.setToolTip(
                "深空没有行星参考时，游戏遥测不会更新航向（会一直发最后一个值），因此这里不显示假航向；"
                "接近行星 / 进入大气层后自动恢复实时航向。" if hdg is None else "")
        else:
            for g in (self.g_speed, self.g_hydrogen, self.g_quantum):
                g.set_value(None)
            self.boost_ro.set_data(None)
            self.gforce_ro.set_data(None, None)
            self.g_speed.note = ""
            self.g_hydrogen.note = ""
            self.g_quantum.note = ""
            self.g_hydrogen.set_fuel_scu(None, None)
            self.g_quantum.set_fuel_scu(None, None)
            self.g_hydrogen.setToolTip("")
            self.g_quantum.setToolTip("")
            self.compass.set_heading(None)
            self.compass.setToolTip("")

        if has_v:
            raw_name = v.get("name_raw") or v.get("name") or ""
            name = localization.display_name(raw_name, "") or v.get("class_name") or "未命名载具"
            self.ship_name.setText(name or v.get("class_name") or "未命名载具")
            manu = localization.manufacturer(v.get("manufacturer_raw") or v.get("manufacturer") or "—")
            self.ship_sub.setText(f"{manu or '—'}  ·  {v.get('type') or '—'}  ·  {v.get('class_name') or ''}")
            self.p_center.set_title("舰船识别")
        else:
            self.ship_name.setText("未接入载具")
            self.ship_sub.setText("当前未控制载具 · 步行 / 菜单 / 加载中")
            self.p_center.set_title("舰船识别")

        # 左列：系统状态
        power = v.get("power") or {}
        ann = v.get("annunciators") or {}
        qt = v.get("quantum_travel") or {}
        sh = v.get("shields") or {}

        def pstate(*keys):
            vals = [power.get(k) for k in keys if k in power]
            if not vals:
                return ("未上报", DIM)
            return ("在线", CYAN_B) if any(vals) else ("离线", ORANGE)

        rows = []
        if has_v:
            rows.append(("电力",) + pstate("反应堆"))
            rows.append(("武器",) + pstate("武器"))
            # 推进器：主引擎供电 + 推力输出
            th_on = power.get("主引擎")
            if th_on is None:
                rows.append(("推进器", "未上报", DIM))
            elif not th_on:
                rows.append(("推进器", "离线", ORANGE))
            else:
                out = (ins.get("boost") or {}).get("output")
                rows.append(("推进器", f"在线 {out:.0f}%" if out is not None else "在线", CYAN_B))
            rows.append(("护盾",) + pstate("护盾发生器", "护盾发射器"))
            rows.append(("冷却",) + pstate("冷却"))
            qst = qt.get("state")
            if qst is None:
                rows.append(("量子引擎", "未上报", DIM))
            elif qst in ("待机", "关闭"):
                rows.append(("量子引擎", qst, CYAN_B if qst == "待机" else MUTED))
            else:
                rows.append(("量子引擎", qst, GOLD))
            rows.append(("雷达",) + pstate("传感器"))
        else:
            rows = [(lb, "未上报", DIM) for lb, _ in SIM_LABELS.values()]
        self.status_list.set_rows(rows)

        # 中央：护盾弧 + 四向数值
        if has_v and sh.get("faces"):
            faces = sh.get("faces") or []
            self.arcs.set_shields(faces, sh.get("level"), True)
            nxt = min(4, len(faces))
            self.p_center.set_right(f"总护盾 {sh.get('level', 0):.0f}%  ·  {nxt} 面", T.shield_arc_color(sh.get('level') or 0))
        else:
            self.arcs.set_shields(None, None, has_v)
            self.p_center.set_right("护盾未上报" if has_v else "", DIM)

        # The former "Reserves" card was removed: shields already have the centre
        # arc display and hull health now sits in that centre card's bottom slot.
        self.hull_bar.set_value(v.get("health") if has_v else None)
        self._refresh_ship_buttons()

        # 武备
        w = d.get("weapons") or {}
        wrows = []
        if w:
            ws = w.get("weapons") or []
            ready = sum(1 for x in ws if x.get("ready"))
            powered = sum(1 for x in ws if x.get("powered"))
            wrows.append(("武器就绪", f"{ready} / {len(ws)}", CYAN_B if ready else MUTED))
            wrows.append(("已通电", f"{powered} / {len(ws)}", TEXT))
            cms = w.get("countermeasures") or []
            if cms:
                parts = [f"{c.get('type') or '干扰'} {c.get('amount', '—')}" for c in cms]
                low = min((c.get("amount") or 0) for c in cms)
                wrows.append(("对抗措施", " · ".join(parts), GOLD if low > 3 else RED))
            else:
                wrows.append(("对抗措施", "未上报", DIM))
            ship_class = ((d.get("vehicle") or {}).get("class_name") or "")
            for x in ws[:3]:
                short = (localization.weapon_name(x.get("name") or "", ship_class=ship_class)
                         or x.get("display") or "—")
                state = "就绪" if x.get("ready") else ("通电" if x.get("powered") else "离线")
                wrows.append((short, state, GREEN if x.get("ready") else (MUTED if x.get("powered") else ORANGE)))
        else:
            wrows = [("武备", "未上报（可能不在驾驶/炮塔位）", DIM)]
        self.wpn_rows.set_rows(wrows)

        # 左列下方：IFCS（短标签 + 短状态，避免两列网格被截断）
        settings = fl.get("settings") or {}
        IFCS_SHORT = {
            "耦合模式": "耦合", "ESP 瞄准辅助": "ESP", "重力补偿": "重力补偿",
            "G-Safe": "G-Safe", "巡航控制": "巡航", "限速器": "限速",
            "近距辅助": "近距辅助", "着陆近距辅助": "着陆近距", "稳定辅助": "稳定",
            "IFCS 核心": "核心", "风阻补偿": "风阻", "指令姿态": "指令姿态",
        }
        irows = []
        if settings:
            for k, val in settings.items():
                act = bool((val or {}).get("active"))
                en = bool((val or {}).get("enabled"))
                irows.append((IFCS_SHORT.get(k, k), "启用中" if act else ("待命" if en else "关闭"),
                              GREEN if act else (MUTED if en else DIM)))
        else:
            irows = [("IFCS", "未上报", DIM)]
        self.ifcs_rows.set_rows(irows)

        # 告警灯
        self.alert_host.set_ann(ann if has_v else None)
        self.p_alert.set_right("近距告警" if (v.get("proximity_alert") or {}).get("active") else "")

        # 高度
        arows = []
        if has_v and ins:
            arows = [
                ("海拔", f"{T.fmt(ins.get('altitude'), 0)} m" if ins.get("altitude") is not None else "仅近行星上报",
                 TEXT if ins.get("altitude") is not None else DIM),
                ("雷达离地", f"{T.fmt(ins.get('radar_altitude'), 1)} m", TEXT),
                ("垂直速度", f"{T.fmt(ins.get('vertical_speed'), 1)} m/s", TEXT),
                ("大气密度", f"{T.fmt(ins.get('air_density'), 3)} kg/m³", TEXT),
            ]
        else:
            arows = [("海拔", "—", DIM), ("雷达离地", "—", DIM), ("垂直速度", "—", DIM), ("大气密度", "—", DIM)]
        self.alt_rows.set_rows(arows)

        # 位置
        ast = actor.get("state") or {}
        loc = ast.get("location") or {}
        path = loc.get("path") or []
        lrows = [
            ("当前位置", " / ".join(path) if path else "—", TEXT if path else DIM),
            ("司法管辖", loc.get("jurisdiction") or "—", TEXT if loc.get("jurisdiction") else DIM),
            ("停火区", ("是" if loc.get("armistice") else "否") if loc else "—",
             GREEN if loc.get("armistice") else MUTED),
            ("量子目标", qt.get("destination") or "—", CYAN_B if qt.get("destination") else DIM),
        ]
        self.loc_rows.set_rows(lrows)

        self._update_qt_card(v, ins)

    def _update_qt_card(self, v: dict, ins: dict):
        """飞船页「量子跃迁」卡：状态 / 目的地 / 燃料 / SPOOL-CALIBRATION 进度与动画。"""
        has_v = bool(v)
        qt = (v.get("quantum_travel") or {}) if has_v else {}
        try:
            code = int(qt.get("state_code") or 0)
        except (TypeError, ValueError):
            code = 0
        state = qt.get("state") or ("—" if not has_v else "")
        # 实测（监视器 02:53）：游戏充能期间状态恒报「待机」，只有 calibration/spool
        # 两个百分比在爬升——游戏不存在独立的「校准中」状态码。
        charging = code == 2 and ((qt.get("calibration") or 0) > 0.5 or (qt.get("spool") or 0) > 0.5)
        if charging:
            state, col = "充能中", T.GOLD
        else:
            col = {3: T.GOLD, 4: T.CYAN_B, 5: T.MUTED, 2: T.TEXT}.get(code, T.DIM)
        self.lb_qt_state.setText(i18n.tr(state) if state else "—")
        self.lb_qt_state.setStyleSheet(f"color:{col.name()};")
        dest = (qt.get("destination") or "").strip()
        self.lb_qt_dest.setText(("目的地 " + dest) if dest else "目的地 —")
        self.lb_qt_dest.setToolTip(dest if len(dest) > 24 else "")
        q_pct = ins.get("quantum_fuel")
        if q_pct is not None:
            try:
                sc = ins.get("fuel_scu") or core.fuel_scu(v.get("class_name") or "", None, q_pct) or {}
                qcap, qv = sc.get("quantum_capacity"), sc.get("quantum")
                extra = f"（{float(qv):.2f}/{float(qcap):.2f} SCU）" if (qv is not None and qcap is not None) else ""
                self.lb_qt_fuel.setText(f"量子燃料 {float(q_pct):.1f}%{extra}")
            except Exception:
                self.lb_qt_fuel.setText(f"量子燃料 {float(q_pct):.1f}%")
        else:
            self.lb_qt_fuel.setText("量子燃料 —" if has_v else "量子燃料")
        in_calib = code == 3
        self.qt_bars.set_values(qt.get("spool") if (in_calib or code == 2) else None,
                                qt.get("calibration") if (in_calib or code == 2) else None)
        # 「量子跃迁」卡常显（用户 2027-01-01 要求不再隐藏）；拨盘只在校准/充能时旋转
        # 先显隐再更新拨盘：首次显示的同帧动画定时器就能启动。
        # 充能进行中把拨盘置为校准模式（金色旋转）；状态码 3 游戏从不发送，仅作兼容
        self.qt_charge.set_state((3 if charging else code) if has_v else 0,
                                 qt.get("calibration"), qt.get("spool"))

    # ------------------------------------------------------------------
    def visible_buttons(self) -> list[str]:
        return list(self._visible_ops)

    def set_visible_buttons(self, ops):
        """Choose which catalogued controls appear in the Ship Controls card."""
        self._visible_ops = ship_actions.sanitize_button_list(ops)
        self._pending.clear()
        self._flash_until.clear()
        self._rebuild_ship_buttons()
        self._refresh_ship_buttons()

    def _rebuild_ship_buttons(self):
        for b in self._ship_buttons.values():
            self.actions_grid.removeWidget(b)
            b.setParent(None)
            b.deleteLater()
        self._ship_buttons = {}
        for i, op in enumerate(self._visible_ops):
            b = _ShipControlButton(ship_actions.op_label(op))
            b.clicked.connect(lambda _=False, o=op: self._on_ship_button(o))
            row, col = divmod(i, 2)
            span = 2 if (i == len(self._visible_ops) - 1 and len(self._visible_ops) % 2 == 1) else 1
            self.actions_grid.addWidget(b, row, col, 1, span)
            self._ship_buttons[op] = b
        self.actions_grid.removeWidget(self.actions_hint)
        self.actions_grid.addWidget(self.actions_hint, (len(self._visible_ops) + 1) // 2, 0, 1, 2)

    @staticmethod
    def _button_tone(op: str) -> QColor:
        return GOLD if op in ("doors_lock", "master_scm", "gimbal") else CYAN_B

    def _pending_lit(self, op: str, target, state: dict) -> bool:
        if isinstance(target, str):
            return state.get("detail") == target
        return bool(target)

    def set_actions(self, actions: list | None):
        """Receive the game's current official action whitelist (None = not loaded)."""
        if actions is None:
            self._available_actions = None
            self._pending.clear()
            self._flash_until.clear()
        else:
            self._available_actions = {
                str(a.get("name")) for a in actions
                if isinstance(a, dict) and a.get("name")
            }
        self._refresh_ship_buttons()

    def _refresh_ship_buttons(self):
        if not hasattr(self, "_ship_buttons"):
            return
        now = time.monotonic()
        # Pending is optimistic feedback only: it ends as soon as telemetry
        # reports the requested state, or after 2.5 seconds if it never does.
        for op in list(self._pending):
            target, until = self._pending[op]
            state = ship_actions.button_state(op, self._frame)
            confirmed = (state.get("mode") == "stateful"
                         and (isinstance(target, str) and state.get("detail") == target
                              or isinstance(target, bool) and bool(state.get("lit")) == target))
            if until <= now or confirmed or not self._frame.get("vehicle"):
                self._pending.pop(op, None)
        for op in list(self._flash_until):
            if self._flash_until[op] <= now:
                self._flash_until.pop(op, None)
        for op, b in self._ship_buttons.items():
            res = ship_actions.resolve(op, self._frame, self._available_actions)
            state = ship_actions.button_state(op, self._frame)
            label = ship_actions.op_label(op)
            tone = self._button_tone(op)
            momentary = state.get("mode") == "momentary"
            if momentary:
                lit = self._flash_until.get(op, 0.0) > now
            elif op in self._pending:
                lit = self._pending_lit(op, self._pending[op][0], state)
            else:
                lit = bool(state.get("lit"))
            b.setText(label)
            b.set_lamp(lit, tone, momentary)
            b.setEnabled(bool(res.get("ok") and not res.get("noop")))
            state_txt = ship_actions.describe_state(op, self._frame) if state.get("mode") != "momentary" else ""
            if state_txt and state.get("mode") == "stateful":
                action_tip = i18n.pick(f"当前：{state_txt}。", f"Current: {state_txt}. ")
            elif state.get("mode") == "transition":
                action_tip = i18n.pick(f"正在动作：{state.get('detail')}。", f"Moving: {state.get('detail')}. ")
            else:
                action_tip = ""
            if res.get("action"):
                tip = action_tip + i18n.pick(
                    f"官方动作：{res['action']}。点击后由 TriggerGameAction 触发一次。",
                    f"Official action: {res['action']}. Click to trigger once.")
            else:
                tip = action_tip + (res.get("reason") or i18n.tr("不可用"))
            b.setToolTip(tip)
        if not self._visible_ops:
            self.lb_action_result.setText(i18n.tr("尚未选择飞船按钮，请在「飞船按钮」页选择"))
            self.lb_action_result.setStyleSheet(f"color:{T.MUTED.name()};")
        elif self._available_actions is None and self._result_seq == 0:
            self.lb_action_result.setText(i18n.tr("等待官方动作列表"))
            self.lb_action_result.setStyleSheet(f"color:{T.DIM.name()};")
        elif self._available_actions is not None and self._result_seq == 0:
            self.lb_action_result.setText(i18n.pick(
                f"已加载 {len(self._available_actions)} 项官方动作；按钮仅在状态允许时可用",
                f"{len(self._available_actions)} official actions loaded; buttons enable only when state allows"))
            self.lb_action_result.setStyleSheet(f"color:{T.DIM.name()};")

    def _on_ship_button(self, op: str):
        res = ship_actions.resolve(op, self._frame, self._available_actions)
        if res.get("ok") and not res.get("noop") and res.get("action"):
            now = time.monotonic()
            state = ship_actions.button_state(op, self._frame)
            if state.get("mode") == "momentary":
                self._flash_until[op] = now + 1.2
            elif res.get("target") is not None:
                self._pending[op] = (res.get("target"), now + 2.5)
            self._result_seq += 1
            self.lb_action_result.setText(i18n.pick(
                f"{res['label']}：正在发送 {res['action']}…",
                f"{res['label']}: sending {res['action']}…"))
            self.lb_action_result.setStyleSheet(f"color:{T.MUTED.name()};")
            self._refresh_ship_buttons()
            self._glow_timer.start(2700)
            self.action.emit(str(res["action"]), 0)
        else:
            self.show_action_result("", i18n.tr(res.get("reason") or ""), False)

    def show_action_result(self, action_name: str, text: str, ok: bool):
        self._result_seq += 1
        seq = self._result_seq
        label = core.ACTION_ZH.get(action_name, action_name)
        msg = f"{i18n.tr(label)}：{text}" if label else text
        self.lb_action_result.setText(msg)
        self.lb_action_result.setStyleSheet(
            f"color:{T.GREEN.name() if ok else T.ORANGE.name()};")
        if not ok:
            # A rejected action must not leave an optimistic lamp lit.
            self._pending.clear()
            self._flash_until.clear()
            self._refresh_ship_buttons()
        QTimer.singleShot(3600, lambda: self._clear_action_result(seq))

    def _clear_action_result(self, seq: int):
        if seq != self._result_seq:
            return
        if not self._visible_ops:
            self.lb_action_result.setText(i18n.tr("尚未选择飞船按钮，请在「飞船按钮」页选择"))
        elif self._available_actions is None:
            self.lb_action_result.setText(i18n.tr("等待官方动作列表"))
        else:
            self.lb_action_result.setText(i18n.tr("需在游戏内开启 Game Telemetry Actions"))
        self.lb_action_result.setStyleSheet(f"color:{T.DIM.name()};")


class _BarPanel(QWidget):
    """右列余量条组：每行 标签 + 分段条 + 百分比。"""

    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self._spec = list(spec)     # [(label, _)]
        self._vals = [(lb, None, DIM) for lb, _ in spec]
        self.setMinimumHeight(30 * len(spec) + 4)

    def set_values(self, vals):
        self._vals = vals
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        n = len(self._vals)
        rh = h / max(1, n)
        f_l, f_v = font(13.0, 500), font(14.5, 600, digit=True)
        # 标签列按当前语言最长的标签自适应（中文 2-4 字，英文可能更长）。
        lw = max(70.0, min(130.0, max((T.text_w(f_l, lb) for lb, _, _ in self._vals),
                                       default=0.0) + 6.0))
        for i, (label, pct, col) in enumerate(self._vals):
            y = i * rh
            cy = y + rh / 2
            draw_text(p, QRectF(0, y, lw - 6, rh), label, f_l, MUTED)
            bx = lw + 4.0
            bw = max(20.0, w - bx - 62.0)
            paint_bar(p, bx, cy - 5, bw, 10, pct, col, segments=10)
            draw_text(p, QRectF(w - 56, y, 56, rh), f"{pct:.0f}%" if pct is not None else "—",
                      f_v, col if pct is not None else DIM, Qt.AlignRight | Qt.AlignVCenter)
        p.end()


class _AlertRow(QWidget):
    """告警灯矩阵：10 个灯位小方块，2 排 × 5 列；正常=绿/暗、轻微=金、严重=红。"""

    NAMES = ["动力", "武器", "推进", "护盾", "冷却", "量子", "雷达", "近距", "受击", "导弹"]
    SHORT = ["PWR", "WPN", "THR", "SHLD", "COOL", "QDRV", "RADR", "PROX", "HIT", "MISL"]
    COLS = 5   # 2 排 × 5 列：单排太宽，用户要求改为两排

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ann = None
        self.setMinimumHeight(96)   # 两排 + 每块下方的名称
        self._blink = False
        from PySide6.QtCore import QTimer
        self._t = QTimer(self)
        self._t.setInterval(420)
        self._t.timeout.connect(self._tick)
        self._t.start()

    def _tick(self):
        if not self._ann:
            return
        flashing = any(v in ("轻微闪烁", "严重闪烁") for v in self._ann.values())
        if flashing:
            self._blink = not self._blink
            self.update()

    def set_ann(self, ann):
        self._ann = dict(ann) if ann else None
        if not ann:
            self._blink = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        n = len(self.NAMES)
        cols = self.COLS
        rows = (n + cols - 1) // cols
        cw = w / cols
        gap, between, label_h = 4.0, 2.0, 16.0
        ch = min(30.0, max(22.0, (h - gap * (rows - 1) - rows * (label_h + between)) / rows))
        used = rows * (ch + between + label_h) + gap * (rows - 1)
        y0 = max(0.0, (h - used) / 2.0)
        for i, name in enumerate(self.NAMES):
            st = (self._ann or {}).get(name)
            row, col = divmod(i, cols)
            x = col * cw + 2
            y = y0 + row * (ch + between + label_h + gap)
            r = QRectF(x, y, cw - 4, ch)
            if st is None:
                bg, bd, fg = QColor("#0D202C"), alpha(LINE, 220), DIM
            elif st == "正常":
                bg, bd, fg = alpha(GREEN, 36), alpha(GREEN, 190), GREEN
            elif st == "关机":
                bg, bd, fg = QColor("#0D202C"), alpha(LINE_HI, 200), DIM
            elif st in ("轻微闪烁", "轻微常亮"):
                bg, bd, fg = alpha(GOLD, 44 if not self._blink or st == "轻微常亮" else 12), GOLD, GOLD
            else:
                on = True if st == "严重常亮" else self._blink
                bg, bd, fg = alpha(RED, 80 if on else 16), RED, RED if on else ORANGE
            p.setBrush(bg)
            p.setPen(QPen(bd, 1.2))
            p.drawRoundedRect(r, 6, 6)
            draw_text(p, QRectF(r.x(), y, r.width(), ch), self.SHORT[i], font(11.5, 700, digit=True), fg, Qt.AlignCenter)
            draw_text(p, QRectF(r.x() - 2, y + ch + between, r.width() + 4, label_h), name,
                      font(10.5), MUTED, Qt.AlignCenter)
        p.end()
from quantum_page import QuantumCharge, ChargeBars  # noqa: E402
