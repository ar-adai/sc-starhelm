# -*- coding: utf-8 -*-
"""星枢页面（一）：飞行仪表盘、飞船综合监控、系统状态。全部为纯 Qt 自绘。"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt, QRectF, QPointF, QSize
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QPolygonF, QFontMetricsF
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                               QSizePolicy, QFrame, QScrollArea)

import theme as T
import i18n
import core
import localization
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
            draw_text(p, QRectF(x, y, colw * 0.46, self._row_h), label, f_l, MUTED)
            draw_text(p, QRectF(x + colw * 0.40, y, colw * 0.58 - 10, self._row_h), str(value),
                      f_v, color, Qt.AlignRight | Qt.AlignVCenter)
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


class ShipPage(QWidget):
    """社区 MFD 风格『飞船综合监控』：左列系统状态 · 中央舰影护盾圈 · 右列航速与余量 · 底部卡片。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(12)

        # ---- 顶部飞行仪表带（v1.2.1：恢复原版飞船页后把飞行仪表加进来）----
        # 航速大表 / 两只小燃油表 / 推力数字 / 过载 G / 航向带。原飞船页的右侧航速条被
        # 指针大表取代；其余系统状态、IFCS、护盾、武备、告警灯、高度、位置全部保留。
        strip = QHBoxLayout()
        strip.setSpacing(10)
        self.g_speed = AnalogGauge("航速", "m/s", 300, 0, 0, major_div=0, accent=CYAN_B)
        self.g_speed.setMinimumWidth(200)
        self.g_hydrogen = AnalogGauge("氢燃料", "", 100, 0, 1, major_div=10, accent=GREEN,
                                      zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                      icon="fuel", dial_scale=0.80)
        self.g_quantum = AnalogGauge("量子燃料", "", 100, 0, 1, major_div=10, accent=PURPLE,
                                     zones=[(0.20, 0.40, ORANGE), (0.0, 0.20, RED)],
                                     icon="quantum", dial_scale=0.80)
        self.g_thrust = ThrustPanel()
        self.g_panel = GForcePanel()
        self.compass = CompassTape()
        for gw in (self.g_speed, self.g_hydrogen, self.g_quantum, self.g_thrust, self.g_panel,
                   self.compass):
            gw.setMinimumHeight(150)
        self._speed_cap = 300.0
        self._speed_class = None
        # 航速 + 氢/量子三只仪表统一放进一个卡片框里（用户要求：航速仪表盘用框框起来）。
        self.gauge_frame = _GaugeFrame()
        gf = QHBoxLayout(self.gauge_frame)
        gf.setContentsMargins(2, 0, 2, 0)
        gf.setSpacing(1)
        gf.addWidget(self.g_speed, 30)
        gf.addWidget(self.g_hydrogen, 18)
        gf.addWidget(self.g_quantum, 18)
        strip.addWidget(self.gauge_frame, 48)
        strip.addWidget(self.g_thrust, 14)
        strip.addWidget(self.g_panel, 14)
        strip.addWidget(self.compass, 24)
        root.addLayout(strip, 0)

        top = QHBoxLayout()
        top.setSpacing(12)

        # 左列：系统状态 + 飞行辅助
        left_w = QWidget()
        left = QVBoxLayout(left_w)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)
        self.p_status = Panel("系统状态", "", pad=14, title_h=34)
        self.status_list = StatusList()
        self.status_list.setMinimumHeight(196)
        self.p_status.body.addWidget(self.status_list, 1)
        left.addWidget(self.p_status, 1)
        self.p_ifcs = Panel("飞行辅助 · IFCS", "", pad=14, title_h=34)
        self.ifcs_rows = MetricGrid([], cols=2, row_h=22)
        self.p_ifcs.body.addWidget(self.ifcs_rows)
        left.addWidget(self.p_ifcs)
        top.addWidget(left_w, 3)

        # 中央
        self.p_center = Panel("舰船识别", "")
        self.ship_name = QLabel("未接入载具")
        self.ship_name.setFont(font(22, 700))
        self.ship_name.setStyleSheet("color:#DCEBF2;")
        self.p_center.body.addWidget(self.ship_name)
        self.ship_sub = QLabel("舰船识别")
        self.ship_sub.setFont(font(12))
        self.ship_sub.setStyleSheet("color:#7C99A8;")
        self.p_center.body.addWidget(self.ship_sub)
        self.arcs = ShieldArcs()
        self.p_center.body.addWidget(self.arcs, 1)
        top.addWidget(self.p_center, 5)

        # 右列
        right_w = QWidget()
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        self.p_bars = Panel("余量", "", pad=14, title_h=34)
        # 氢/量子燃料已在顶部仪表显示，加力余量已在顶部「加力余量」面板显示；
        # 这里只保留未被顶部重复的护盾与船体余量。
        self.bar_rows = [("护盾", CYAN_B), ("船体", GREEN)]
        self._bar_host = _BarPanel(self.bar_rows)
        self.p_bars.body.addWidget(self._bar_host)
        right.addWidget(self.p_bars)

        self.p_wpn = Panel("武备与对抗措施", "", pad=14, title_h=34)
        self.wpn_rows = MetricGrid([], cols=1, row_h=24)
        self.p_wpn.body.addWidget(self.wpn_rows)
        right.addWidget(self.p_wpn)
        top.addWidget(right_w, 4)

        root.addLayout(top, 1)

        # 底部三张卡：告警灯 / 高度 / 位置与司法管辖
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        self.p_alert = Panel("告警灯", "", pad=14, title_h=34)
        self.alert_host = _AlertRow()
        self.p_alert.body.addWidget(self.alert_host)
        bottom.addWidget(self.p_alert, 4)

        self.p_alt = Panel("高度", "", pad=14, title_h=34)
        self.alt_rows = MetricGrid([], cols=1, row_h=28)
        self.p_alt.body.addWidget(self.alt_rows)
        bottom.addWidget(self.p_alt, 3)

        self.p_loc = Panel("位置与司法管辖", "", pad=14, title_h=34)
        self.loc_rows = MetricGrid([], cols=1, row_h=28)
        self.p_loc.body.addWidget(self.loc_rows)
        bottom.addWidget(self.p_loc, 4)
        root.addLayout(bottom, 0)

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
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
            self.g_thrust.accent = GOLD if boost.get("engaged") else CYAN_B
            self.g_thrust.set_value(boost.get("output"), engaged=bool(boost.get("engaged")),
                                    reserves=boost.get("reserves"), critical=bool(boost.get("critical")))
            gm = ins.get("g_meter") or {}
            self.g_panel.set_value(gm.get("current"), gm.get("max"))
            self.compass.set_heading(ins.get("heading"))
        else:
            for g in (self.g_speed, self.g_hydrogen, self.g_quantum, self.g_thrust):
                g.set_value(None)
            self.g_speed.note = ""
            self.g_hydrogen.note = ""
            self.g_quantum.note = ""
            self.g_hydrogen.set_fuel_scu(None, None)
            self.g_quantum.set_fuel_scu(None, None)
            self.g_hydrogen.setToolTip("")
            self.g_quantum.setToolTip("")
            self.g_panel.set_value(None)
            self.compass.set_heading(None)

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

        # 右列：余量与武备（航速仪表已移到顶部仪表带）
        if has_v and ins:
            vals = [
                ("护盾", sh.get("level") if sh else None, T.shield_arc_color(sh.get("level") or 0) if sh else DIM),
                ("船体", v.get("health"), T.level_color(v.get("health"))),
            ]
        else:
            vals = [(lb, None, DIM) for lb, _ in self.bar_rows]
        self._bar_host.set_values(vals)
        # 油箱容量已由顶部仪表下方的 SCU 读数展示，这里不再重复。
        self.p_bars.set_right("", DIM)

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
