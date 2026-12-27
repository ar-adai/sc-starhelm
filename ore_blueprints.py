"""矿石 → 可制作蓝图 离线索引（数据源：scmdb live 5.0.0 官方蓝图库 + 官方简中 global.ini）。

扫描结果里的矿石名（英文或官方简中）可直接查到它能参与制作的全部蓝图，
供桌面端第 04 屏「矿石蓝图对照」实时联动，只读、零网络依赖。
"""
from __future__ import annotations

import argparse
import json
import os

DEFAULT_INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "ore_blueprints.json")


def display_quantity(quantity: float | None, unit: str) -> str:
    """按游戏实机显示规则格式化材料用量：1 SCU = 100 CSCU，<1 SCU 显示 CSCU。"""
    if quantity is None:
        return "—"
    if unit == "SCU" and quantity < 1:
        return f"{round(quantity * 100)} CSCU"
    if unit == "pcs":
        return f"{int(quantity) if float(quantity).is_integer() else quantity} 件"
    return f"{quantity} {unit}"


class OreBlueprintIndex:
    def __init__(self, path: str = DEFAULT_INDEX):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.source: str = data["source"]
        self.blueprint_count: int = data["blueprint_count"]
        self.by_ore: dict[str, list[dict]] = data["by_ore"]
        for rows in self.by_ore.values():
            for r in rows:
                r["display_name"] = r.get("zh") or r["name"]
                r["display_size"] = r.get("size") or "—"
                r["display_amount"] = display_quantity(r.get("quantity"), r.get("unit", "SCU"))
        self.zh_to_ore: dict[str, str] = {}
        self.en_to_zh: dict[str, str] = {}
        canon = {k.lower(): k for k in self.by_ore}
        for en, zh in data["ore_names_zh"].items():
            key = canon.get(en.lower())
            if key:
                self.en_to_zh[key.lower()] = zh
                self.zh_to_ore[zh] = key

    def ores(self) -> list[str]:
        return sorted(self.by_ore)

    def ore_zh(self, ore: str) -> str:
        return self.en_to_zh.get(ore.lower(), ore)

    def resolve(self, ore: str) -> str | None:
        if ore in self.by_ore:
            return ore
        if ore in self.zh_to_ore:
            return self.zh_to_ore[ore]
        low = ore.lower()
        for k in self.by_ore:
            if k.lower() == low:
                return k
        return None

    def blueprints_for_ore(self, ore: str, limit: int | None = None) -> list[dict]:
        key = self.resolve(ore)
        if key is None:
            return []
        rows = self.by_ore[key]
        return rows[:limit] if limit else list(rows)

    def summary(self, ore: str) -> dict:
        key = self.resolve(ore)
        if key is None:
            return {"ore": ore, "found": False, "count": 0, "blueprints": []}
        rows = self.by_ore[key]
        return {
            "ore": key,
            "zh": self.ore_zh(key),
            "found": True,
            "count": len(rows),
            "blueprints": rows,
        }


def main() -> None:
    ap = argparse.ArgumentParser(description="查询某种矿石可制作的全部蓝图")
    ap.add_argument("ore", help="矿石名，支持英文或官方简中（如 Iron / 铁 / Laranite / 砬兰石）")
    ap.add_argument("--limit", type=int, default=6, help="显示条数，0 表示全部")
    ap.add_argument("--list-ores", action="store_true", help="列出全部矿石")
    args = ap.parse_args()

    idx = OreBlueprintIndex()
    print(f"数据源: {idx.source} | 蓝图总数: {idx.blueprint_count}")
    if args.list_ores:
        print("矿石:", ", ".join(f"{idx.ore_zh(o)}/{o}" for o in idx.ores()))
        return
    s = idx.summary(args.ore)
    if not s["found"]:
        print(f"未找到矿石: {args.ore}")
        return
    print(f"{s['zh']} ({s['ore']}) → {s['count']} 项蓝图")
    for b in idx.blueprints_for_ore(args.ore, args.limit or None):
        print(f"  [{b['display_size']}] {b['display_name']} | {b['category']} | {b['manufacturer']} | {b['display_amount']}")


if __name__ == "__main__":
    main()
