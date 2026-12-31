# -*- coding: utf-8 -*-
"""火控页：坐进炮塔（操作模式=炮塔 / 岗位=炮手）时仪表跟着换岗。

显示当前武器组、组内武器就绪/通电状态、对抗措施、护盾与船体、飞行概览。
官方遥测的武器字段只有名称/通电/就绪（无弹药计数、无射击模式），
界面如实标注，不显示臆造数值。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

import i18n
import theme as T
from pages import Panel, MetricGrid, StatusList, _HullBar
from theme import CYAN_B, DIM, GOLD, GREEN, LINE, MUTED, ORANGE, RED, TEXT, alpha, draw_text, font

_EMPTY = ("—", "未上报", DIM)


class FireControlPage(QWidget):
    """坐进炮塔/切到火控时的换岗仪表页（也可从侧栏手动进入）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)

        # ---- 顶排：岗位 / 武器组 ----
        top = QHBoxLayout()
        top.setSpacing(10)
        self.p_station = Panel("岗位 · Station", "", pad=10, title_h=28)
        self.station_rows = MetricGrid([], cols=2, row_h=24)
        self.p_station.body.addWidget(self.station_rows)
        top.addWidget(self.p_station, 3)

        self.p_group = Panel("当前武器组 · Weapon Group", "", pad=10, title_h=28)
        self.group_rows = MetricGrid([], cols=1, row_h=24)
        self.p_group.body.addWidget(self.group_rows)
        top.addWidget(self.p_group, 2)
        root.addLayout(top, 0)

        # ---- 中排：武器列表（主区域）+ 对抗措施 ----
        mid = QHBoxLayout()
        mid.setSpacing(10)
        self.p_weapons = Panel("武器状态 · Weapons", "官方遥测", pad=10, title_h=28)
        self.weapon_list = StatusList()
        self.p_weapons.body.addWidget(self.weapon_list, 1)
        mid.addWidget(self.p_weapons, 5)

        self.p_cm = Panel("对抗措施 · Countermeasures", "", pad=10, title_h=28)
        self.cm_rows = MetricGrid([], cols=1, row_h=24)
        self.p_cm.body.addWidget(self.cm_rows)
        mid.addWidget(self.p_cm, 3)
        root.addLayout(mid, 1)

        # ---- 底排：护盾与船体 / 飞行概览 ----
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.p_shield = Panel("护盾与船体", "", pad=10, title_h=28)
        sh_col = QVBoxLayout()
        sh_col.setSpacing(6)
        self.shield_rows = MetricGrid([], cols=2, row_h=24)
        sh_col.addWidget(self.shield_rows)
        self.hull_bar = _HullBar()
        sh_col.addWidget(self.hull_bar)
        holder = QWidget()
        holder.setLayout(sh_col)
        self.p_shield.body.addWidget(holder)
        bottom.addWidget(self.p_shield, 5)

        self.p_flight = Panel("飞行概览", "", pad=10, title_h=28)
        self.flight_rows = MetricGrid([], cols=2, row_h=24)
        self.p_flight.body.addWidget(self.flight_rows)
        bottom.addWidget(self.p_flight, 4)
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

        # ---- 岗位 ----
        if has_v and a:
            role = st.get("crew_role") or "—"
            om = st.get("operator_mode") or "—"
            seat = (st.get("seat") or "—").replace("\n", " ")
            in_turret = st.get("operator_mode_code") == 4 or role == "炮手"
            self.p_station.set_title("岗位 · Station" + ("（炮塔位）" if in_turret else ""))
            self.station_rows.set_rows([
                ("岗位", role, GOLD if in_turret else (CYAN_B if role == "驾驶员" else MUTED)),
                ("操作模式", om, CYAN_B if om not in ("—", "未知") else DIM),
                ("座位", seat, TEXT),
                ("遥测更新", "是" if a else "无", GREEN if a else DIM),
            ])
        else:
            self.p_station.set_title("岗位 · Station")
            self.station_rows.set_rows([("岗位", "未上船", DIM), ("座位", "—", DIM)])

        # ---- 武器组 ----
        if has_v and w:
            preset = w.get("preset_name") or "—"
            self.group_rows.set_rows([
                ("组名称", str(preset).replace("\n", " ") or "—", TEXT),
                ("组序号", str(w.get("preset_index") if w.get("preset_index") is not None else "—"), CYAN_B),
                ("云台锁定", "是" if w.get("gimbals_locked") else "否", TEXT),
                ("交错射击", "是" if w.get("staggered_fire") else "否", TEXT),
            ])
        else:
            self.group_rows.set_rows([("组名称", "未上报", DIM), ("组序号", "—", DIM),
                                      ("云台锁定", "—", DIM), ("交错射击", "—", DIM)])

        # ---- 武器列表 ----
        ws = (w.get("weapons") or []) if has_v else []
        if ws:
            rows = []
            for x in ws:
                nm = (x.get("display") or x.get("name") or "—").replace("\n", " ")
                if x.get("ready"):
                    rows.append((nm, "就绪", GREEN))
                elif x.get("powered"):
                    rows.append((nm, "通电", CYAN_B))
                else:
                    rows.append((nm, "离线", ORANGE))
            self.weapon_list.set_rows(rows)
            self.p_weapons.set_right(f"{sum(1 for x in ws if x.get('ready'))} / {len(ws)} 就绪")
        else:
            self.weapon_list.set_rows([("武器", "未上报（可能不在驾驶/炮塔位）", DIM)])
            self.p_weapons.set_right("")

        # ---- 对抗措施 ----
        cms = (w.get("countermeasures") or []) if has_v else []
        if cms:
            self.cm_rows.set_rows([
                (str(c.get("type") or "干扰"), str(c.get("amount", "—")),
                 GOLD if (c.get("amount") or 0) > 3 else RED) for c in cms
            ])
        else:
            self.cm_rows.set_rows([("对抗措施", "未上报", DIM)])

        # ---- 护盾与船体 ----
        sh = v.get("shields") or {}
        faces = sh.get("faces") or []
        if has_v and sh.get("faces"):
            names = ("前", "后", "左", "右")
            srows = [("总护盾", f"{sh.get('level', 0):.0f}%",
                      GREEN if (sh.get("level") or 0) >= 80 else (GOLD if (sh.get("level") or 0) > 0 else RED))]
            srows += [(f"{names[i]}面", f"{faces[i]:.0f}%") for i in range(min(4, len(faces)))]
            self.shield_rows.set_rows(srows)
            self.hull_bar.set_value(v.get("health"))
        else:
            self.shield_rows.set_rows([("总护盾", "—", DIM), ("船体", "—", DIM)])
            self.hull_bar.set_value(None)

        # ---- 飞行概览 ----
        if has_v and ins:
            g = ins.get("g_meter") or {}
            qt = v.get("quantum_travel") or {}
            self.flight_rows.set_rows([
                ("航速", f"{ins.get('speed'):,.0f} m/s" if ins.get("speed") is not None else "—", TEXT),
                ("过载", f"{g.get('current'):.1f} G" if g.get("current") is not None else "—", TEXT),
                ("量子燃料", f"{ins.get('quantum_fuel'):.0f}%" if ins.get("quantum_fuel") is not None else "—",
                 GOLD if (ins.get("quantum_fuel") or 0) < 20 else MUTED),
                ("量子引擎", qt.get("state") or "—",
                 CYAN_B if qt.get("state_code") == 4 else (GOLD if qt.get("state_code") == 3 else MUTED)),
            ])
        else:
            self.flight_rows.set_rows([("航速", "—", DIM), ("过载", "—", DIM),
                                       ("量子燃料", "—", DIM), ("量子引擎", "—", DIM)])
