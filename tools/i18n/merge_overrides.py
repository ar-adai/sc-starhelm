# -*- coding: utf-8 -*-
"""增量更新 en.json：保留已有机器翻译，只应用项目术语覆盖与新增词条。

完整重建请用 `build_catalog.py`（需要访问构建期翻译接口）。
本脚本用于网络不可用/只改了文案时，快速把新 UI 字符串与术语覆盖合并进词典。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import build_catalog as bld

ROOT = Path(__file__).resolve().parents[2]


def main():
    dest = ROOT / "assets" / "i18n" / "en.json"
    data = json.loads(dest.read_text(encoding="utf-8"))
    strings = dict(data.get("strings") or {})
    exact, templates = bld.collect()
    apply = {**bld.OVERRIDES, **bld.EXTRA_EXACT}
    added = 0
    for key, val in apply.items():
        if key not in strings:
            added += 1
        strings[key] = val
    # 模板词条（f-string 模式）的术语覆盖：只替换翻译结果，源码正则不变。
    patched = 0
    for p in data.get("patterns") or []:
        src = p.get("src")
        if src in bld.OVERRIDES:
            repl = bld.OVERRIDES[src]
            try:
                n_groups = re.compile(p["regex"]).groups
                idxs = {int(x) for x in re.findall(r"\{(\d+)\}", repl)}
            except Exception:
                continue
            if idxs and max(idxs) < n_groups:
                p["replace"] = repl
                patched += 1
    data["strings"] = dict(sorted(strings.items()))
    data.setdefault("meta", {})["generated_by"] = (
        "tools/i18n/build_catalog.py (build-time machine translation + project overrides); "
        "tools/i18n/merge_overrides.py for incremental terminology updates")
    data["meta"]["note"] = ("Runtime is offline. Base strings were machine translated at build time; "
                            "key UI/alert terms are reviewed by the project and may be overridden.")
    data["ui_language"] = "en"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", dest, "strings", len(strings), "patterns", len(data.get("patterns") or []),
          "new overrides", added, "pattern overrides", patched)
    missing = [k for k in exact if k not in strings]
    print("untranslated exact keys:", len(missing))
    for k in missing[:20]:
        print("  missing", repr(k))


if __name__ == "__main__":
    main()
