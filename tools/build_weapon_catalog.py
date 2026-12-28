# -*- coding: utf-8 -*-
"""生成舰载武器汉化目录（assets/ship_weapon_catalog.json）。

数据来源：
  * 当前 Live 版本的载具挂载数据（Star Citizen Wiki API，公开只读接口）；
  * 当前 Live 版本的舰载武器物品清单（同一 API 的 items，涵盖可购买/可更换/非默认武器）；
  * 本程序随包携带的官方汉化文本 assets/global.ini。

匹配原则：
  1. 实体类名优先直接查 item_Name<类名> / vehicle_Name<类名>（大小写不敏感）；
  2. 直接查不到时，用载具数据里的官方英文显示名，在 item_Name 词条的
     官方英文行中反查；只有唯一命中、或所有命中中文一致时才采用；
  3. 仍无法唯一对应的少数特例（官方英文行本身有误、或采矿头与实体类名
     不同名）列在 MANUAL_ALIASES 中，每一项都经过人工核对；
  4. 没有官方中文的武器写入 key=null，运行时保留原始英文类名，绝不猜译。

本脚本只在构建/更新离线数据时运行。运行时不联网、不访问游戏文件。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INI = ROOT / "assets" / "global.ini"
OUT = ROOT / "assets" / "ship_weapon_catalog.json"
VEHICLE_CACHE = ROOT / "build" / "_weapon_audit" / "vehicles"
ITEM_CACHE = ROOT / "build" / "_weapon_audit" / "items.json"
API = "https://api.star-citizen.wiki/api/v2/vehicles"
ITEMS_API = "https://api.star-citizen.wiki/api/v2/items"

# 个别武器实体与官方 item_Name 词条不同名；仅列经过以下三方核对的特例：
# 实体类名、载具数据中的官方英文名、global.ini 词条中的中文/英文/短名。
MANUAL_ALIASES = {
    # CF-557 Galdereen Repeater; global.ini 的 S5 英文行误写为 Bulldog，
    # 但中文名与 _short 行 "Galdereen" 一致。
    "KLWE_LaserRepeater_S5_Turret": "item_NameKLWE_LaserRepeater_S5",
    # ARGO ATLS 上安装的标准 CF-117 Bulldog（不是 GEO 的 CF-999 Akuma）。
    "KLWE_LaserRepeater_S1_ATLS": "item_NameKLWE_LaserRepeater_S1",
    # S0 采矿头：实体类名与 item_Name 词条命名不同，官方中文见 S00 词条。
    "Mining_Laser_GRIN_Arbor_S0": "item_NameMining_Head_S00_Arbor_SCItem",
    "Mining_Laser_SHIN_Hofstede_S0": "item_NameMining_Head_S00_Hofstede_SCItem",
    "Mining_Laser_SHIN_Klein_S0": "item_NameMining_Head_S00_Klein_SCItem",
    "Mining_Laser_THCN_Helix_S0": "item_NameMining_Head_S00_Helix_SCItem",
    # CF-557 的 Idris 安装型与 CF-227 的点防御型；官方英文行误写为 Bulldog，
    # 用 API 的官方英文名与物品描述核对后，按同系列标准型号中文名匹配。
    "KLWE_LaserRepeater_S5_Idris_M": "item_NameKLWE_LaserRepeater_S5",
    "KLWE_LaserRepeater_PDC_S2": "item_NameKLWE_LaserRepeater_S2",
}

TAG = re.compile(r"<[^>]+>")
CJK = re.compile(r"[\u3400-\u9fff]")
TRAILING_NUMBER = re.compile(r"_\d+$")
TEST_CLASS = re.compile(r"(?:^|_)(?:Test|TEST|Dummy|Debug)(?:_|$)")
WEAPON_TYPES = {
    "WeaponGun": "gun",
    "WeaponMining": "mining",
    "Missile": "missile",
    "Bomb": "bomb",
}


def norm_en(value: str) -> str:
    s = unicodedata.normalize("NFKC", str(value or ""))
    return re.sub(r"\s+", " ", s).strip().casefold()


def lines_of(value: str) -> list[str]:
    value = str(value or "").replace("\\n", "\n")
    return [TAG.sub("", x).strip() for x in value.split("\n") if TAG.sub("", x).strip()]


def zh_line(value: str) -> str:
    return next((x for x in lines_of(value) if CJK.search(x)), "")


def en_line(value: str) -> str:
    return next((x for x in lines_of(value) if not CJK.search(x)), "")


def load_ini(path: Path) -> dict[str, str]:
    ini: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            if "=" not in raw:
                continue
            key, value = raw.rstrip("\r\n").split("=", 1)
            key = key.split(",", 1)[0].strip()
            if key:
                ini[key] = value
    return ini


def get_json(url: str, tries: int = 3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"Accept": "application/json", "User-Agent": "StarHelm data build"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as exc:  # noqa: BLE001 - retry network errors, then report
            last = exc
            time.sleep(1.5 * (i + 1))
    raise last


def fetch_vehicles(cache: Path) -> list[dict]:
    """下载当前 Live 的全部载具明细并缓存到本地（幂等）。"""
    cache.mkdir(parents=True, exist_ok=True)
    index_path = cache.parent / "vehicles_index.json"
    entries: list[dict] = []
    if index_path.exists():
        entries = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        page = 1
        while True:
            d = get_json(f"{API}?limit=100&page={page}")
            data = d.get("data") or []
            entries += data
            meta = d.get("meta") or {}
            if not data or page >= int(meta.get("last_page") or page):
                break
            page += 1
        index_path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
    order = [e.get("class_name") or e.get("slug") or e.get("uuid") for e in entries]

    def fetch_one(cn: str):
        p = cache / (cn.replace("/", "_") + ".json")
        if p.is_file():
            try:
                return cn, json.loads(p.read_text(encoding="utf-8"))["data"]
            except (ValueError, KeyError):
                pass
        d = get_json(f"{API}/{urllib.parse.quote(cn)}?include=ports")
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        return cn, d["data"]

    fetched: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(fetch_one, cn) for cn in order if cn]
        for i, future in enumerate(as_completed(futures), 1):
            cn, data = future.result()
            fetched[cn] = data
            if i % 40 == 0:
                print(f"fetched {i}/{len(futures)}", flush=True)
    return [fetched[cn] for cn in order if cn in fetched]


def load_vehicles(cache: Path) -> list[dict]:
    if not cache.is_dir():
        raise SystemExit(f"vehicle cache not found: {cache}; run with --fetch first")
    out = []
    for p in sorted(cache.glob("*.json")):
        conf = json.loads(p.read_text(encoding="utf-8"))
        if conf.get("data"):
            out.append(conf["data"])
    return out


def fetch_items(path: Path) -> list[dict]:
    """下载当前 Live 的全部枪炮/采矿/导弹/炸弹物品并缓存。"""
    items: list[dict] = []
    for typ in WEAPON_TYPES:
        page = 1
        while True:
            d = get_json(f"{ITEMS_API}?limit=50&page={page}&filter[type]={typ}")
            data = d.get("data") or []
            items += data
            meta = d.get("meta") or {}
            if not data or page >= int(meta.get("last_page") or page):
                break
            page += 1
        print(f"items {typ}: {sum(1 for x in items if x.get('type') == typ)}", flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return items


def load_items(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def collect_weapons(vehicles: list[dict]):
    """返回 {武器类名: {name, type, ships}} 和 {飞船类名: 武器类名列表}。"""
    weapons: dict[str, dict] = {}
    ships: dict[str, list[str]] = {}

    def walk(ports, ship):
        for p in ports or []:
            it = p.get("equipped_item") or {}
            if it:
                t = it.get("type") or ""
                if t in WEAPON_TYPES:
                    cn = it.get("class_name") or ""
                    if cn:
                        slot = weapons.setdefault(cn, {
                            "name": it.get("name") or "", "type": WEAPON_TYPES[t],
                            "sub": it.get("sub_type") or "", "ships": set(),
                        })
                        if it.get("name"):
                            slot["name"] = it["name"]
                        slot["ships"].add(ship)
                        lst = ships.setdefault(ship, [])
                        if cn not in lst:
                            lst.append(cn)
            walk(p.get("ports"), ship)

    for v in vehicles:
        ship = v.get("class_name") or ""
        if not ship:
            continue
        walk(v.get("ports"), ship)
    return weapons, ships


def merge_items(weapons: dict[str, dict], items: list[dict]) -> None:
    """把完整武器物品清单并入，覆盖可购买/可更换/非默认挂载的武器。

    只补充物品库中类型属于枪炮/采矿/导弹/炸弹、且不是测试占位符的类；
    它们没有默认飞船关联（ships 为空），运行时按武器类目录匹配。
    """
    for it in items:
        cn = it.get("class_name") or ""
        typ = it.get("type") or ""
        if not cn or typ not in WEAPON_TYPES:
            continue
        if TEST_CLASS.search(cn) or "PLACEHOLDER" in str(it.get("name") or "").upper():
            continue
        slot = weapons.setdefault(cn, {
            "name": it.get("name") or "", "type": WEAPON_TYPES[typ],
            "sub": it.get("sub_type") or "", "ships": set(),
        })
        if it.get("name"):
            slot["name"] = it["name"]


def direct_key(cn: str, ini_lower: dict[str, str], ini: dict[str, str]) -> str | None:
    """类名直接查汉化键（大小写不敏感，含 _SCItem 变体）。"""
    for cand in (cn, cn + "_scitem", cn + "_SCItem"):
        for prefix in ("item_Name", "item_Name_", "vehicle_Name", "vehicle_Name_"):
            key = ini_lower.get((prefix + cand).casefold())
            if key and zh_line(ini[key]):
                return key
    return None


def build(vehicles: list[dict], ini: dict[str, str], items: list[dict] | None = None) -> tuple[dict, list[dict]]:
    weapons, ships = collect_weapons(vehicles)
    merge_items(weapons, items or [])
    ini_lower: dict[str, str] = {}
    for key in ini:
        if key.startswith(("item_Name", "vehicle_Name")):
            ini_lower.setdefault(key.casefold(), key)

    # 官方英文行 -> [(中文, 键)]。只索引有中文的完整 item_Name 词条；
    # _short 的英文只是简称，不能当作实体全名参与反查。
    by_en: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for key, value in ini.items():
        if not key.startswith("item_Name"):
            continue
        low = key.casefold()
        if low.endswith(("_short", "_scitem")):
            continue
        zh, en = zh_line(value), en_line(value)
        if zh and en:
            by_en[norm_en(en)].append((zh, key))

    unresolved: list[dict] = []
    for cn, info in sorted(weapons.items()):
        key = direct_key(cn, ini_lower, ini)
        source = "direct" if key else ""
        if not key:
            key = MANUAL_ALIASES.get(cn)
            source = "manual" if key else ""
            if key and not zh_line(ini.get(key, "")):
                key = None
        if not key:
            cands = by_en.get(norm_en(info["name"]), [])
            if len(cands) == 1:
                key, source = cands[0][1], "english-display-name"
            elif cands and len({zh for zh, _ in cands}) == 1:
                key, source = cands[0][1], "english-display-name"
            elif cands:
                unresolved.append({"class": cn, "api_name": info["name"], "reason": "ambiguous",
                                   "candidates": [k for _, k in cands]})
                continue
        if key:
            info["key"] = key
            info["match"] = source
        else:
            info["key"] = None
            info["match"] = ""
            unresolved.append({"class": cn, "api_name": info["name"], "reason": "no-chinese",
                               "candidates": []})

    out_weapons = {}
    for cn, info in sorted(weapons.items()):
        out_weapons[cn] = {
            "key": info["key"],
            "type": info["type"],
            "ships": sorted(info["ships"]),
        }
    out_ships = {ship: sorted(ws) for ship, ws in sorted(ships.items())}
    out = {
        "schema": 1,
        "source": "Star Citizen Wiki API (api.star-citizen.wiki) vehicle ports + weapon items + CIG official global.ini",
        "api": API,
        "game_version": vehicles[0].get("version") if vehicles else "",
        "generated": date.today().isoformat(),
        "weapons": out_weapons,
        "ships": out_ships,
    }
    return out, unresolved


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true",
                    help="refresh vehicle and weapon-item data from the public API")
    ap.add_argument("--vehicles", type=Path, default=VEHICLE_CACHE)
    ap.add_argument("--items", type=Path, default=ITEM_CACHE)
    ap.add_argument("--ini", type=Path, default=INI)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args()

    vehicles = fetch_vehicles(args.vehicles) if args.fetch else load_vehicles(args.vehicles)
    if not vehicles:
        print("no vehicles", file=sys.stderr)
        return 1
    items = fetch_items(args.items) if args.fetch else load_items(args.items)
    if not items:
        print("warning: weapon item cache missing; catalog limited to default vehicle loadouts",
              file=sys.stderr)
    ini = load_ini(args.ini)
    data, unresolved = build(vehicles, ini, items)

    args.out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.report:
        args.report.write_text(json.dumps(unresolved, ensure_ascii=False, indent=1) + "\n",
                               encoding="utf-8")
    total = len(data["weapons"])
    localized = sum(1 for v in data["weapons"].values() if v["key"])
    print(f"vehicles={len(data['ships'])} weapon_classes={total} localized={localized} "
          f"unlocalized={total - localized} ships={len(data['ships'])}")
    print(f"weapon_items={len(items)} mounted_classes={sum(1 for v in data['weapons'].values() if v['ships'])}")
    if unresolved:
        print("unresolved:")
        for row in unresolved:
            print(f"  {row['class']} | {row['reason']} | api_name={row['api_name']!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
