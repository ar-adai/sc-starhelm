# -*- coding: utf-8 -*-
"""矿头/模块离线参考与碎裂估算（社区模型，仅供参考）。

官方 SDK 5.0 遥测不提供扫描结果/当前矿头/模块，因此本窗口只接受用户手动输入，
当前矿头也必须由用户确认；绝不把推测当成游戏读数。购买点来自 UEX 缓存并标注日期。
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QDoubleSpinBox,
                               QSpinBox, QComboBox, QPushButton, QTextBrowser, QWidget)
from PySide6.QtGui import QColor

import theme as T
import i18n
from theme import font

ASSETS = Path(__file__).resolve().parent / "assets"
_SHIP_DEFAULT = {"rsi_prospector": "Mining_Laser_GRIN_Arbor_S1", "misc_prospector": "Mining_Laser_GRIN_Arbor_S1",
                 "misc_mole": "Mining_Laser_GRIN_Arbor_S2", "drak_golem": "Mining_Laser_DRAK_Golem_S1"}


def load_equipment():
    try:
        return json.loads((ASSETS / "mining_equipment.json").read_text(encoding="utf-8"))
    except Exception:
        return {"items": []}


def _num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


class MiningAssistantDialog(QDialog):
    def __init__(self, parent=None, ship_class="", initial: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("矿头与碎裂建议 · 手动输入 / 社区模型估算")
        self.resize(920, 760)
        self.setStyleSheet(f"QDialog{{background:{T.BG0.name()};}}")
        self.data = load_equipment()
        self.items = self.data.get("items") or []
        self.lasers = [x for x in self.items if x.get("kind") == "laser" and (x.get("size") or 0) >= 1
                       and (x.get("power") or 0) >= 1000]
        self.mods = [x for x in self.items if x.get("kind") in ("module", "gadget")]
        root = QVBoxLayout(self)
        tip_txt = ("官方遥测没有扫描质量/抗性/成分，也没有当前矿头/模块数据；以下数值请按游戏扫描面板手动输入，"
                   "矿头需自己确认。结果按社区碎裂模型估算，不是游戏内保证。")
        if initial:
            def _fv(v, d=0):
                return "—" if v is None else f"{float(v):.{d}f}"
            tip_txt += (f"\n已载入扫描 OCR 读数：质量 {_fv(initial.get('mass'))} · 抗性 "
                        f"{_fv(initial.get('resistance_pct'), 1)}% · 不稳定性 {_fv(initial.get('instability'), 2)} · "
                        f"组成 {_fv(initial.get('composition_scu'), 2)} SCU（来自屏幕 OCR，请核对后再计算）。")
        tip = QLabel(tip_txt)
        tip.setWordWrap(True)
        tip.setFont(font(12.0))
        tip.setStyleSheet("color:#F0C24B;")
        root.addWidget(tip)
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(8)
        lab = "color:#9FBBC9;font-size:13px;"
        css = "background:#0B1E2B;color:#DCEBF2;border:1px solid #1C3A4A;border-radius:6px;padding:4px 8px;"

        self.sp_mass = QDoubleSpinBox()
        self.sp_mass.setRange(0, 1e9)
        self.sp_mass.setDecimals(0)
        self.sp_mass.setValue(8000)
        self.sp_res = QDoubleSpinBox()
        self.sp_res.setRange(-100, 100)
        self.sp_res.setValue(60)
        self.sp_res.setSuffix(" %")
        self.sp_inst = QDoubleSpinBox()
        self.sp_inst.setRange(0, 2000)
        self.sp_inst.setValue(300)
        self.cmb_head = QComboBox()
        for x in self.lasers:
            self.cmb_head.addItem(f"{x.get('name')}  · S{x.get('size')} · 功率 {x.get('power')}", x.get("id"))
        self.cmb_mod = QComboBox()
        self.cmb_mod.addItem("无模块 / 消耗品", "")
        for x in self.mods:
            self.cmb_mod.addItem(f"{x.get('name')}  · {x.get('type') or x.get('kind')}", x.get("id"))
        for w in (self.sp_mass, self.sp_res, self.sp_inst, self.cmb_head, self.cmb_mod):
            w.setStyleSheet(css)
        g.addWidget(QLabel("岩石质量（扫描 Mass）", styleSheet=lab), 0, 0)
        g.addWidget(self.sp_mass, 0, 1)
        g.addWidget(QLabel("岩石抗性（扫描 Resistance）", styleSheet=lab), 0, 2)
        g.addWidget(self.sp_res, 0, 3)
        g.addWidget(QLabel("不稳定性（可选）", styleSheet=lab), 1, 0)
        g.addWidget(self.sp_inst, 1, 1)
        g.addWidget(QLabel("当前矿头（手动确认）", styleSheet=lab), 2, 0)
        g.addWidget(self.cmb_head, 2, 1, 1, 3)
        g.addWidget(QLabel("已装模块 / 消耗品（单个）", styleSheet=lab), 3, 0)
        g.addWidget(self.cmb_mod, 3, 1, 1, 3)
        root.addLayout(g)
        row = QHBoxLayout()
        self.btn_calc = QPushButton("计算并给出换装建议")
        self.btn_calc.setFont(font(13, 600))
        self.btn_calc.setStyleSheet("QPushButton{background:#1B9BB5;border:none;border-radius:8px;color:#04121A;padding:8px 18px;}")
        self.btn_calc.clicked.connect(self._calc)
        row.addWidget(self.btn_calc)
        row.addStretch(1)
        root.addLayout(row)
        self.out = QTextBrowser()
        self.out.setStyleSheet("QTextBrowser{background:#0B1C29;color:#DCEBF2;border:1px solid #1C3A4A;border-radius:8px;padding:8px;font-size:13px;}")
        root.addWidget(self.out, 1)
        # 若船型已知，优先选默认矿头（仍标明手动确认）
        def_head = _SHIP_DEFAULT.get((ship_class or "").lower())
        if def_head:
            i = self.cmb_head.findData(def_head)
            if i < 0:
                i = next((j for j in range(self.cmb_head.count()) if def_head.lower() in (self.cmb_head.itemData(j) or "").lower()), -1)
            if i >= 0:
                self.cmb_head.setCurrentIndex(i)
        self._calc()
        if initial:
            try:
                if initial.get("mass") is not None:
                    self.sp_mass.setValue(float(initial["mass"]))
                if initial.get("resistance_pct") is not None:
                    self.sp_res.setValue(float(initial["resistance_pct"]))
                if initial.get("instability") is not None:
                    self.sp_inst.setValue(float(initial["instability"]))
                self._calc()
            except (TypeError, ValueError):
                pass
        # 构造时直接传入文字的 QLabel/QPushButton 等，在 show 之前登记源文案并翻译。
        i18n.apply_tree(self)

    def _item(self, iid):
        return next((x for x in self.items if x.get("id") == iid), None)

    @staticmethod
    def _calc_power(head, mod, rock_res, mass):
        eff = rock_res / 100.0
        if head:
            eff *= (1.0 + _num(head.get("resistance")) / 100.0)
        if mod:
            eff *= (1.0 + _num(mod.get("resistance")) / 100.0)
        eff = max(0.0, min(0.95, eff))
        required = mass * 0.2 / max(0.05, 1.0 - eff)
        avail = _num((head or {}).get("power"), 0.0) * (_num(mod.get("power_mult"), 1.0) if mod and mod.get("power_mult") else 1.0)
        return eff, required, avail

    @staticmethod
    def _purchases_text(item):
        ps = (item or {}).get("purchases") or []
        if not ps:
            return "UEX 缓存中无购买记录（不代表绝对无处可买）"
        out = []
        for p in ps[:6]:
            loc = " / ".join(x for x in (p.get("system"), p.get("parent"), p.get("location") or p.get("terminal")) if x)
            out.append(f"{loc} — {p.get('price'):,} aUEC（UEX {p.get('updated') or '—'}）")
        if len(ps) > 6:
            out.append(f"… 另有 {len(ps)-6} 个终端")
        return "<br>".join(out)

    def _calc(self):
        mass, rock = float(self.sp_mass.value()), float(self.sp_res.value())
        head = self._item(self.cmb_head.currentData())
        mod = self._item(self.cmb_mod.currentData()) if self.cmb_mod.currentData() else None
        if not head:
            self.out.setHtml("没有可用的矿头参考数据。")
            return
        eff, req, avail = self._calc_power(head, mod, rock, mass)
        ok = avail >= req
        html = [f"<h3 style='color:{'#33D69F' if ok else '#F39800'}'>当前搭配：{'可碎（社区模型估算）' if ok else '功率不足（社区模型估算）'}</h3>",
                f"矿头：<b>{head.get('name')}</b>　模块：{mod.get('name') if mod else '无'}<br>"
                f"有效抗性：{eff*100:.1f}%　所需功率：{req:,.0f}　可用功率：{avail:,.0f}　差额：{avail-req:+,.0f}<br>"
                f"<span style='color:#7C99A8'>模型：required = mass × 0.2 ÷ (1 − 有效抗性)，社区拟合值，不是 CIG 官方保证；实际还受命中、充能、版本影响。</span>"]
        if not ok:
            cands = []
            for h in self.lasers:
                if (h.get("size") or 0) not in (1, 2):
                    continue
                if any(k in (h.get("name") or "").lower() for k in ("mpuv",)):
                    continue
                for m in [None] + self.mods:
                    e, r, a = self._calc_power(h, m, rock, mass)
                    if a >= r:
                        cands.append((a - r, h, m, e, r, a))
            cands.sort(key=lambda z: (-z[0], z[3]))
            html.append("<h4 style='color:#F0C24B'>可碎换装参考（按功率余量排序）</h4>")
            seen = set()
            shown = 0
            for gap, h, m, e, r, a in cands:
                sig = (h.get("name"), m.get("name") if m else "")
                if sig in seen:
                    continue
                seen.add(sig)
                html.append(f"<p><b>{h.get('name')}</b>（S{h.get('size')}，抗性 {_num(h.get('resistance')):+.0f}%，功率 {h.get('power')}）"
                            + (f" + <b>{m.get('name')}</b>（功率×{_num(m.get('power_mult'),1):.2f}，抗性 {_num(m.get('resistance')):+.1f}%）" if m else "（不加模块）")
                            + f" → 有效抗性 {e*100:.1f}%，可用 {a:,.0f} ≥ 所需 {r:,.0f}<br><span style='color:#9FBBC9'>购买：{self._purchases_text(h)}</span></p>")
                shown += 1
                if shown >= 5:
                    break
            if not shown:
                html.append("<p>在已有参考矿头+单个模块组合里未找到可碎搭配；可降低岩石质量、先削弱岩石，或参考更完整的多模块配置。</p>")
        html.append("<h4 style='color:#F0C24B'>当前矿头购买地点（UEX 缓存）</h4>" + self._purchases_text(head))
        if mod:
            html.append("<h4 style='color:#F0C24B'>当前模块购买地点</h4>" + self._purchases_text(mod))
        html.append(f"<p style='color:#4D6B7A'>数据：StarCitizenWiki API + UEX 购买缓存；属性/价格快照 {self.data.get('game_version','')}，"
                    "仅供离线参考，可能随热修变化。</p>")
        self.out.setHtml("".join(html))
