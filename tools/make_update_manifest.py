# -*- coding: utf-8 -*-
"""Build the static update-manifest.json shipped with a GitHub Release.

This file is intentionally dependency-free so it can run in the release
pipeline without the GUI environment.  Asset URLs are relative file names and
the client expands them to GitHub release URLs (and mirrors when needed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

REPO = "ar-adai/sc-starhelm"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_checksums(path: Path) -> list[tuple[str, str]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(
            r"^\s*([0-9a-fA-F]{64})\s+[\* ]?(.+?)(?:\s+\(\d+\s*bytes\))?\s*$", line)
        if m:
            out.append((Path(m.group(2)).name, m.group(1).lower()))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 update-manifest.json（发布附件）")
    ap.add_argument("--tag", required=True, help="例如 v1.8.2")
    ap.add_argument("--checksum", required=True, help="发布目录里的 SHA256SUMS-<version>.txt")
    ap.add_argument("--notes", default="", help="Release notes 文本文件（Markdown 会被原样放入 notes）")
    ap.add_argument("--name", default="", help="发布标题，可省略")
    ap.add_argument("--out", required=True, help="输出 JSON 路径")
    ap.add_argument("--file-dir", default="", help="归档所在目录，默认使用 checksum 所在目录")
    args = ap.parse_args()

    tag = args.tag.strip()
    version = re.sub(r"^[vV]", "", tag)
    checksum_path = Path(args.checksum)
    directory = Path(args.file_dir) if args.file_dir else checksum_path.parent
    checksums = parse_checksums(checksum_path)
    assets = []
    for name, digest in checksums:
        path = directory / name
        actual = sha256_file(path) if path.is_file() else ""
        if actual and actual.lower() != digest:
            raise SystemExit(f"SHA-256 mismatch in checksum file for {name}")
        assets.append({"name": name, "url": name, "sha256": digest,
                       "size": path.stat().st_size if path.is_file() else 0})
    if not any(a["name"].lower().endswith(".zip") and "installer" in a["name"].lower()
               for a in assets):
        raise SystemExit("checksum 文件中没有 installer-win64.zip 归档")
    notes = Path(args.notes).read_text(encoding="utf-8") if args.notes else ""
    manifest = {
        "schema": 1,
        "version": version,
        "tag": tag,
        "name": args.name or f"StarHelm {tag}",
        "published_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "html_url": f"https://github.com/{REPO}/releases/tag/{tag}",
        "notes": notes,
        "checksum_name": checksum_path.name,
        "checksum_url": checksum_path.name,
        "assets": assets,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out} ({len(assets)} assets, version {version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
