# -*- coding: utf-8 -*-
"""官方汉化：只读解析随程序打包的游戏 global.ini（用户提供的中文汉化文件）。

用途：
  * 遥测里的武器实例名（如 MXOX_NeutronRepeater_S3_1014459094381）→ item_Name 中文
  * 蓝图索引里的英文类别 / 制造商 → 官方中文（从物品描述首行「制造商：中文 (English)」反查）
  * 英文/中英双语展示名 → 第一行官方中文
不联网，不改游戏文件；缺失的译名原样返回，绝不猜造。
"""
from __future__ import annotations

import re
from pathlib import Path

import i18n

_ROOT = Path(__file__).resolve().parent
_INI_PATHS = [_ROOT / "assets" / "global.ini"]
_CJK = re.compile(r"[\u3400-\u9fff]")
_TAG = re.compile(r"<[^>]+>")
_INSTANCE = re.compile(r"_\d{8,}$")
# global.ini 里部分品牌没有稳定出现在「制造商：中文 (English)」格式的 Desc 首行，
# 由 loc-research 在官方物品描述中逐条核对的补全（仅补有官方中文的；ACOM / J-Span 官方也无译文）。
_MAKER_OVERRIDE = {
    "cc's conversions": "CC改造", "caldera": "火山臼公司", "clark defense systems": "卡拉克防御系统",
    "doomsday": "末日护甲", "gnp": "新范式集团", "gyson inc.": "吉森公司",
    "hardin tactical": "哈丁战术", "kilgore and poole": "基尔戈和普尔", "lbco": "雷击公司",
    "musashi industrial and starflight concern": "武藏工业与星航株式会社",
    "musashi industrial & starflight concern": "武藏工业与星航株式会社",
    "ph associated science and development": "联合科学与开发公司",
    "quirinus tech": "奎里努斯科技", "syang fabrication": "丝扬制造", "tehachapi": "特哈查比",
    "unknown": "未知", "volt": "鉴星激光科技", "virgil": "维吉尔有限公司",
}

# 只有简中、global.ini 中没有英文行的官方专名（星系/司法管辖区/地点）。
# 英文名取自官方英文本地化术语；用于中文游戏语言下的界面英文显示。
_EN_NAME_FALLBACK = {
    "尼克斯星系": "Nyx System", "尼克斯": "Nyx",
    "斯坦顿星系": "Stanton System", "斯坦顿": "Stanton",
    "派罗星系": "Pyro System", "派罗": "Pyro",
    "弧光星": "ArcCorp",
    "自治": "Autonomous", "十字军工业": "Crusader Industries",
    "赫斯顿动力": "Hurston Dynamics", "弧光集团": "ArcCorp",
    "微科公司": "microTech", "人民联盟": "People's Alliance",
    "克莱舍尔更生设施": "Klescher Rehabilitation", "无政府": "Ungoverned",
    "停战区": "Armistice Zone",
}


def _clean(value: str, lang: str | None = None) -> str:
    """去游戏标记、转义换行；按界面语言优先返回中文行或英文行。"""
    if not value:
        return ""
    val = str(value).replace("\\n", "\n")
    lines = []
    for line in val.split("\n"):
        line = _TAG.sub("", line).strip()
        if line:
            lines.append(line)
    lang = lang or i18n.get_language()
    if lang == "en":
        for line in lines:
            if not _CJK.search(line):
                return line
    else:
        for line in lines:
            if _CJK.search(line):
                return line
    return lines[0] if lines else ""


class Localizer:
    def __init__(self):
        self._ini: dict[str, str] | None = None
        self._maker: dict[str, str] | None = None
        self._maker_rev: dict[str, str] | None = None
        self._en_names: dict[str, str] | None = None
        self.path: Path | None = None

    def _load(self):
        if self._ini is not None:
            return
        self._ini = {}
        self.path = None
        for p in _INI_PATHS:
            try:
                if not p.is_file():
                    continue
                # utf-8-sig 自动去 BOM；个别行用 errors=replace 防坏字节
                with p.open("r", encoding="utf-8-sig", errors="replace") as f:
                    for raw in f:
                        if "=" not in raw:
                            continue
                        key, val = raw.rstrip("\r\n").split("=", 1)
                        # 有些键带发音后缀 ,P
                        key = key.split(",", 1)[0].strip()
                        if key:
                            self._ini[key] = val
                self.path = p
                break
            except OSError:
                continue

    def raw(self, key: str) -> str:
        self._load()
        return (self._ini or {}).get(key, "")

    def english_name(self, zh: str) -> str:
        """官方简中名称 → global.ini 中同词条的官方英文行；查不到则原样返回。

        用于星图地点、星系列表、产地等只有中文名的离线数据补英文（不猜译）。
        """
        s = str(zh or "").strip()
        if not s or not _CJK.search(s):
            return s
        special = _EN_NAME_FALLBACK.get(s)
        if special:
            return special
        self._load()
        if self._en_names is None:
            rev: dict[str, str] = {}
            for val in (self._ini or {}).values():
                if "\\n" not in val:
                    continue
                lines = [x.strip() for x in val.replace("\\n", "\n").split("\n") if x.strip()]
                if len(lines) < 2:
                    continue
                zh_line = _TAG.sub("", lines[0]).strip()
                if not zh_line or not _CJK.search(zh_line):
                    continue
                for line in lines[1:]:
                    cand = _TAG.sub("", line).strip()
                    if cand and not _CJK.search(cand):
                        rev.setdefault(zh_line, cand)
                        break
            self._en_names = rev
        return self._en_names.get(s, s)

    # -- 名称 --------------------------------------------------------------
    def display_name(self, raw: str, fallback: str = "—") -> str:
        """协议里的本地化名（可能中英两行）→ 按界面语言选中文或英文行。"""
        s = str(raw or "").strip()
        if not s:
            return fallback
        lines = [x.strip() for x in s.split("\n") if x.strip()]
        if i18n.get_language() == "en":
            for line in lines:
                if not _CJK.search(line):
                    return line
        else:
            for line in lines:
                if _CJK.search(line):
                    return line
        return lines[0] if lines else fallback

    def weapon_name(self, raw: str) -> str:
        """武器实例名 → 官方中文 item_Name；无译名返回清理后的原名。"""
        self._load()
        s = str(raw or "").strip()
        if not s:
            return "—"
        lang = i18n.get_language()
        if _CJK.search(s):
            return _clean(s, lang)
        base = _INSTANCE.sub("", s)
        # 武器名可能带多个实例后缀/空格；依次尝试
        cands = [base]
        m = re.match(r"^(MOX)_(.+)$", base)  # 个别 UI 写作 MOX_，官方键是 MXOX_
        if m:
            cands.append("MXOX_" + m.group(2))
        for b in cands:
            for key in ("item_Name" + b, "item_Name" + b + "_short",
                        "vehicle_Name" + b, "vehicle_Name" + b + "_short"):
                v = self.raw(key)
                if v:
                    return _clean(v, lang)
        return base or s

    # -- 制造商 ------------------------------------------------------------
    def _build_makers(self):
        if self._maker is not None:
            return
        self._load()
        made: dict[str, str] = {}
        rev: dict[str, str] = {}
        pat = re.compile(r"制造商[：:]\s*(.+?)\s*[（(]([^()（）]+)[)）]")
        for key, val in (self._ini or {}).items():
            if not (key.startswith("item_Desc") or key.startswith("Item_Desc")
                    or key.startswith("vehicle_Desc") or key.startswith("Item_desc")):
                continue
            head = val.split("\\n", 1)[0]
            m = pat.search(head)
            if m:
                zh = _TAG.sub("", m.group(1)).strip()
                en = m.group(2).strip()
                if zh and en:
                    made.setdefault(en.lower(), zh)
                    rev.setdefault(zh, en)
        self._maker = made
        self._maker_rev = rev

    def manufacturer(self, name: str) -> str:
        s = str(name or "").strip()
        if not s or s == "—":
            return "—"
        if i18n.get_language() == "en":
            cleaned = _clean(s, "en")
            if not _CJK.search(cleaned):
                return cleaned
            # 协议/旧样本可能只给了中文厂商名：用官方物品描述里收录的中英对照反查英文。
            self._build_makers()
            hit = (self._maker_rev or {}).get(cleaned)
            if hit:
                return hit
            for en_name, zh_name in _MAKER_OVERRIDE.items():
                if zh_name == cleaned:
                    return en_name.title()
            return cleaned
        if _CJK.search(s):
            return s
        self._build_makers()
        return (self._maker or {}).get(s.lower(), _MAKER_OVERRIDE.get(s.lower(), s))

    def category(self, name: str) -> str:
        s = str(name or "").strip()
        if not s or s == "—":
            return "—"
        # 人工核对过的官方术语映射（来自 global.ini 物品类型）
        cat_map = {
            "Ship weapon": "舰船武器", "Personal weapon": "单兵武器", "Power plant": "电源",
            "Cooler": "冷却器", "Radar": "雷达", "Shield": "护盾", "Quantum drive": "量子引擎",
            "Ammo": "弹药", "Attachment": "配件", "Mining laser": "采矿激光",
            "Tractor beam": "牵引光束", "Refuelling": "加油", "Salvage": "打捞",
            "Mission item": "任务物品", "Mining module": "采矿模块", "Utility": "通用设备",
            "Ore pod": "矿石舱", "Armour": "护甲",
        }
        if i18n.get_language() == "en":
            cleaned = _clean(s, "en")
            if not _CJK.search(cleaned):
                return cleaned
            rev = {v: k for k, v in cat_map.items()}
            return rev.get(cleaned, cleaned)
        if _CJK.search(s):
            return s
        # 官方物品描述里「物品类型：/类型：」也可反查；先找一个例子的类型再缓存
        if not hasattr(self, "_cats"):
            self._load()
            cats: dict[str, str] = {}
            pat = re.compile(r"(?:物品类型|商品类型|类型|种类)[：:]\s*([^\n\\]+)")
            for key, val in (self._ini or {}).items():
                if not (key.startswith("item_Desc") or key.startswith("Item_Desc")
                        or key.startswith("Item_desc")):
                    continue
                m = pat.search(val[:260])
                if m:
                    zh = _TAG.sub("", m.group(1)).strip()
                    if zh:
                        cats.setdefault(zh, zh)
            self._cats = cats
        return cat_map.get(s, s)


LOC = Localizer()


def weapon_name(raw: str) -> str:
    return LOC.weapon_name(raw)


def display_name(raw: str, fallback: str = "—") -> str:
    return LOC.display_name(raw, fallback)


def manufacturer(raw: str) -> str:
    return LOC.manufacturer(raw)


def english_name(zh: str) -> str:
    return LOC.english_name(zh)


if __name__ == "__main__":
    for x in ("MXOX_NeutronRepeater_S3_1014459094381", "MOX_NeutronRepeater_S3"):
        print(x, "->", weapon_name(x))
    for x in ("Behring", "Esperia", "Apocalypse Arms", "Lightning Power Ltd.",
              "Sakura Sun", "ArcCorp", "Tarsus", "Roberts Space Industries",
              "Juno Starwerk", "Wei-Tek"):
        print(x, "->", manufacturer(x))
