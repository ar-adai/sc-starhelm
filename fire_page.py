# -*- coding: utf-8 -*-
"""火控页：坐进炮塔（操作模式=炮塔 / 岗位=炮手）时仪表跟着换岗。

视觉参考 MERIDIAN 的火控面板：大号岗位标题 + 紧凑武器槽行 + 读数条，
不设侧栏入口，仅由岗位换岗状态机自动显示。
官方遥测的武器字段只有名称/通电/就绪（无弹药计数、无射击模式），
界面如实标注，不显示臆造数值。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

import i18n
import theme as T
from pages import Panel, MetricGrid, _HullBar
from theme import CYAN_B, DIM, GOLD, GREEN, MUTED, ORANGE, RED, TEXT, font


class FireControlPage(QWidget):
    """坐进炮塔/切到火控时的换岗仪表页（无侧栏入口，自动换岗显示）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        # ---- 大标题横幅：岗位状态 + 武器就绪计数 ----
        banner = QHBoxLayout()
        banner.setSpacing(12)
        self.lb_station = QLabel("等待岗位数据")
        self.lb_station.setFont(font(24, 700, spacing=2))
        self.lb_station.setStyleSheet(f"color:{MUTED.name()};")
        banner.addWidget(self.lb_station)
        self.lb_seat = QLabel("")
        self.lb_seat.setFont(font(12))
        self.lb_seat.setStyleSheet(f"color:{MUTED.name()};")
        self.lb_seat.setAlignment(Qt.AlignBottom | Qt.AlignLeft)
        banner.addWidget(self.lb_seat, 1)
        self.lb_ready = QLabel("")
        self.lb_ready.setFont(font(16, 700, digit=True))
        self.lb_ready.setStyleSheet(f"color:{GREEN.name()};")
        self.lb_ready.setAlignment(Qt.AlignRight | Qt.AlignBottom)
        banner.addWidget(self.lb_ready)
        root.addLayout(banner, 0)

        # ---- 顶排：岗位详情 / 武器组 ----
        top = QHBoxLayout()
        top.setSpacing(10)
        self.p_station = Panel("岗位 · Station", "", pad=10, title_h=28)
        self.station_rows = MetricGrid([], cols=2, row_h=23)
        self.p_station.body.addWidget(self.station_rows)
        top.addWidget(self.p_station, 3)

        self.p_group = Panel("当前武器组 · Weapon Group", "", pad=10, title_h=28)
        self.group_rows = MetricGrid([], cols=1, row_h=23)
        self.p_group.body.addWidget(self.group_rows)
        top.addWidget(self.p_group, 2)
        root.addLayout(top, 0)

        # ---- 中排：武器槽（紧凑行）+ 对抗措施/飞行概览 ----
        mid = QHBoxLayout()
        mid.setSpacing(10)
        self.p_weapons = Panel("武器状态 · Weapons", "官方遥测", pad=10, title_h=28)
        self.weapon_rows = MetricGrid([], cols=1, row_h=30)
        self.p_weapons.body.addWidget(self.weapon_rows)
        mid.addWidget(self.p_weapons, 5)

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(10)
        self.p_cm = Panel("对抗措施 · Countermeasures", "", pad=10, title_h=28)
        self.cm_rows = MetricGrid([], cols=1, row_h=23)
        self.p_cm.body.addWidget(self.cm_rows)
        rv.addWidget(self.p_cm)
        self.p_flight = Panel("飞行概览 · Flight", "", pad=10, title_h=28)
        self.flight_rows = MetricGrid([], cols=2, row_h=23)
        self.p_flight.body.addWidget(self.flight_rows)
        rv.addWidget(self.p_flight, 1)
        mid.addWidget(right, 3)
        root.addLayout(mid, 1)

        # ---- 底排：护盾与船体 / 量子跃迁 ----
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.p_shield = Panel("护盾与船体 · Shields & Hull", "", pad=10, title_h=28)
        sh_holder = QWidget()
        sh_col = QVBoxLayout(sh_holder)
        sh_col.setContentsMargins(0, 0, 0, 0)
        sh_col.setSpacing(6)
        self.shield_rows = MetricGrid([], cols=2, row_h=22)
        sh_col.addWidget(self.shield_rows)
        self.hull_bar = _HullBar()
        sh_col.addWidget(self.hull_bar)
        self.p_shield.body.addWidget(sh_holder)
        bottom.addWidget(self.p_shield, 5)

        self.p_qt = Panel("量子跃迁 · Quantum", "", pad=10, title_h=28)
        self.qt_rows = MetricGrid([], cols=2, row_h=22)
        self.p_qt.body.addWidget(self.qt_rows)
        bottom.addWidget(self.p_qt, 4)
        root.addLayout(bottom, 0)

        self.lb_note = QLabel(
            "官方遥测的武器字段只有名称/通电/就绪：弹药计数与射击模式协议未提供，此处不显示臆造数值。")
        self.lb_note.setFont(font(11.5))
        self.lb_note.setStyleSheet(f"color:{T.DIM.name()};")
        root.addWidget(self.lb_note)

    # ------------------------------------------------------------------
    def update_frame(self, d: dict | None):
        d = d or {}
        v = d.get("vehicle") or {}
        a = d.get("actor") or {}
        st = a.get("state") or {}
        w = d.get("weapons") or {}
        ins = ((v.get("flight") or {}).get("instruments")) or {}
        has_v = bool(v)

        # ---- 大标题 ----
        if has_v and a:
            role = st.get("crew_role") or "—"
            om_code = st.get("operator_mode_code")
            in_turret = om_code == 4 or role == "炮手"
            big = "炮塔操控中" if in_turret else (role if role != "—" else "已上船")
            big_col = GOLD if in_turret else (CYAN_B if role == "驾驶员" else MUTED)
            self.lb_station.setText(i18n.tr(big))
            self.lb_station.setStyleSheet(f"color:{big_col.name()};")
            seat = (st.get("seat") or "").replace("\n", " ")
            self.lb_seat.setText(seat)
            self.lb_seat.setToolTip(seat)
        else:
            self.lb_station.setText(i18n.tr("未上船"))
            self.lb_station.setStyleSheet(f"color:{MUTED.name()};")
            self.lb_seat.setText("")

        # ---- 岗位详情 ----
        if has_v and a:
            om = st.get("operator_mode") or "—"
            self.station_rows.set_rows([
                ("岗位", st.get("crew_role") or "—",
                 GOLD if in_turret else (CYAN_B if st.get("crew_role") == "驾驶员" else MUTED)),
                ("操作模式", om, CYAN_B if om not in ("—", "未知") else DIM),
                ("遥测更新", "实时", GREEN),
            ])
        else:
            self.p_station.set_title("岗位 · Station")
            self.station_rows.set_rows([("岗位", "未上船", DIM), ("操作模式", "—", DIM),
                                        ("遥测更新", "—", DIM)])

        # ---- 武器组 ----
        if has_v and w:
            preset = str(w.get("preset_name") or "—").replace("\n", " ")
            self.group_rows.set_rows([
                ("组名称", preset or "—", TEXT),
                ("组序号", str(w.get("preset_index") if w.get("preset_index") is not None else "—"), CYAN_B),
                ("云台锁定", "是" if w.get("gimbals_locked") else "否", TEXT),
                ("交错射击", "是" if w.get("staggered_fire") else "否", TEXT),
            ])
        else:
            self.group_rows.set_rows([("组名称", "未上报", DIM), ("组序号", "—", DIM),
                                      ("云台锁定", "—", DIM), ("交错射击", "—", DIM)])

        # ---- 武器槽（紧凑行）----
        ws = (w.get("weapons") or []) if has_v else []
        if ws:
            wrows = []
            for x in ws:
                nm = (x.get("display") or x.get("name") or "—").replace("\n", " ")
                if x.get("ready"):
                    wrows.append((nm, "就绪", GREEN))
                elif x.get("powered"):
                    wrows.append((nm, "通电", CYAN_B))
                else:
                    wrows.append((nm, "离线", ORANGE))
            self.weapon_rows.set_rows(wrows)
            ready_n = sum(1 for x in ws if x.get("ready"))
            self.p_weapons.set_right(f"{ready_n} / {len(ws)} 就绪")
            self.lb_ready.setText(f"武器就绪 {ready_n} / {len(ws)}")
            self.lb_ready.setStyleSheet(f"color:{GREEN.name() if ready_n else MUTED.name()};")
        else:
            self.weapon_rows.set_rows([("武器", "当前座位未上报武器", DIM)])
            self.p_weapons.set_right("")
            self.lb_ready.setText("")

        # ---- 对抗措施 ----
        cms = (w.get("countermeasures") or []) if has_v else []
        if cms:
            self.cm_rows.set_rows([
                (str(c.get("type") or "干扰"), str(c.get("amount", "—")),
                 GOLD if (c.get("amount") or 0) > 3 else RED) for c in cms
            ])
        else:
            self.cm_rows.set_rows([("对抗措施", "未上报", DIM)])

        # ---- 飞行概览 ----
        if has_v and ins:
            g = ins.get("g_meter") or {}
            boost = (ins.get("boost") or {})
            self.flight_rows.set_rows([
                ("航速", f"{ins.get('speed'):,.0f} m/s" if ins.get("speed") is not None else "—", TEXT),
                ("过载", f"{g.get('current'):.1f} G" if g.get("current") is not None else "—", TEXT),
                ("加力余量", f"{boost.get('reserves'):.0f}%" if boost.get("reserves") is not None else "—", TEXT),
                ("量子燃料", f"{ins.get('quantum_fuel'):.0f}%" if ins.get("quantum_fuel") is not None else "—",
                 GOLD if (ins.get("quantum_fuel") or 0) < 20 else MUTED),
            ])
        else:
            self.flight_rows.set_rows([("航速", "—", DIM), ("过载", "—", DIM),
                                       ("加力余量", "—", DIM), ("量子燃料", "—", DIM)])

        # ---- 护盾与船体 ----
        sh = v.get("shields") or {}
        faces = sh.get("faces") or []
        if has_v and sh.get("faces"):
            names = ("前", "后", "左", "右")
            lvl = sh.get("level") or 0
            srows = [("总护盾", f"{lvl:.0f}%",
                      GREEN if lvl >= 80 else (GOLD if lvl > 0 else RED))]
            srows += [(f"{names[i]}面", f"{faces[i]:.0f}%") for i in range(min(4, len(faces)))]
            self.shield_rows.set_rows(srows)
            self.hull_bar.set_value(v.get("health"))
        else:
            self.shield_rows.set_rows([("总护盾", "—", DIM), ("船体", "—", DIM)])
            self.hull_bar.set_value(None)

        # ---- 量子跃迁 ----
        qt = v.get("quantum_travel") or {}
        if has_v:
            qcode = qt.get("state_code")
            dist = qt.get("distance")
            dist_txt = ("—" if dist is None else
                        (f"{dist:.0f} m" if dist < 1000 else
                         (f"{dist/1e6:,.2f} Gm" if dist / 1000 >= 1e6 else
                          (f"{dist/1000:,.0f} km" if dist / 1000 >= 1e5 else f"{dist/1000:,.1f} km"))))
            self.qt_rows.set_rows([
                ("量子引擎", qt.get("state") or "—",
                 CYAN_B if qcode == 4 else (GOLD if (qt.get("state") == "待机" and (qt.get("calibration") or 0) > 0) else MUTED)),
                ("目的地", qt.get("destination") or "—", TEXT),
                ("剩余距离", dist_txt, TEXT),
                ("预计到达", f"{qt.get('eta'):,.0f} s" if qt.get("eta") is not None else "—", CYAN_B if qt.get("eta") is not None else DIM),
            ])
        else:
            self.qt_rows.set_rows([("量子引擎", "—", DIM), ("目的地", "—", DIM),
                                   ("剩余距离", "—", DIM), ("预计到达", "—", DIM)])
