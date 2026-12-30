# -*- coding: utf-8 -*-
"""Client update discovery, verified download and installer launch.

The client talks to the public GitHub Releases API first and, when GitHub is
unreachable, falls back to a small JSON manifest hosted as a release asset
(optionally through a user-configurable mirror prefix).  Every automatic
install requires a SHA-256 digest.  Nothing is executed without an explicit
user confirmation and the downloaded archive is hash-checked before it is
unpacked.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
import urllib.request

GITHUB_REPO = "ar-adai/sc-starhelm"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_RELEASES = f"https://github.com/{GITHUB_REPO}/releases"
GITHUB_MANIFEST = f"https://github.com/{GITHUB_REPO}/releases/latest/download/update-manifest.json"
DEFAULT_MIRRORS = ("https://gh-proxy.com/", "https://ghfast.top/")
USER_AGENT = "StarHelm-Updater/1.0"
MAX_MANIFEST = 512 * 1024
MAX_CHECKSUM = 256 * 1024
MAX_ARCHIVE = 600 * 1024 * 1024
DOWNLOAD_TIMEOUT = 25.0


@dataclass
class UpdateInfo:
    version: str
    tag: str = ""
    name: str = ""
    notes: str = ""
    html_url: str = GITHUB_RELEASES
    published_at: str = ""
    assets: list[dict] = field(default_factory=list)
    checksum_url: str = ""
    checksum_name: str = ""
    source: str = ""
    manifest: bool = False


def normalize_version(text: str) -> str:
    return re.sub(r"^[vV]", "", str(text or "").strip())


def version_key(text: str):
    """Numeric-aware ordering; stable releases sort after same-version prereleases."""
    v = normalize_version(text).strip()
    core, sep, pre = v.partition("-")
    nums = []
    for part in re.split(r"[.+]", core):
        m = re.match(r"\d+", part)
        nums.append(int(m.group(0)) if m else 0)
    while len(nums) < 4:
        nums.append(0)
    return tuple(nums[:6]), 0 if sep else 1 if core else 0, pre


def is_newer(remote: str, current: str) -> bool:
    return version_key(remote) > version_key(current)


def _mirrors(cfg: dict | None) -> list[str]:
    cfg = cfg or {}
    raw = cfg.get("update_mirrors")
    if isinstance(raw, str):
        items = re.split(r"[\s,;]+", raw.strip())
    elif isinstance(raw, (list, tuple)):
        items = [str(x).strip() for x in raw]
    elif raw is None:
        items = list(DEFAULT_MIRRORS)
    else:
        items = list(DEFAULT_MIRRORS)
    out = []
    for item in items:
        if not item or not item.lower().startswith(("http://", "https://")):
            continue
        out.append(item.rstrip("/") + "/")
    return list(dict.fromkeys(out))


def github_release_url(tag: str, filename: str) -> str:
    tag = str(tag or "latest")
    return f"https://github.com/{GITHUB_REPO}/releases/download/{tag}/{filename}"


def _http_get(url: str, timeout: float = 10.0, max_bytes: int = MAX_MANIFEST) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("response too large")
    return data


def _sha_from_digest(value: str | None) -> str:
    text = str(value or "").strip().lower()
    if text.startswith("sha256:"):
        text = text[7:]
    return text if re.fullmatch(r"[0-9a-f]{64}", text) else ""


def parse_checksum_text(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in str(text or "").splitlines():
        m = re.match(
            r"^\s*([0-9a-fA-F]{64})\s+[\* ]?(.+?)(?:\s+\(\d+\s*bytes\))?\s*$", line)
        if m:
            out[Path(m.group(2)).name] = m.group(1).lower()
    return out


def _asset_record(asset: dict) -> dict:
    name = str(asset.get("name") or "")
    return {
        "name": name,
        "url": str(asset.get("browser_download_url") or asset.get("url") or ""),
        "size": int(asset.get("size") or 0),
        "sha256": _sha_from_digest(asset.get("digest")) or str(asset.get("sha256") or "").lower(),
    }


def from_github_release(payload: dict, source: str = "GitHub API") -> UpdateInfo:
    tag = str(payload.get("tag_name") or payload.get("version") or "")
    assets = [_asset_record(a) for a in (payload.get("assets") or []) if isinstance(a, dict)]
    checksum_asset = next(
        (a for a in assets if a["name"].lower().startswith("sha256sums")
         or a["name"].lower().startswith("sha256sum")), None)
    version = normalize_version(tag)
    return UpdateInfo(
        version=version,
        tag=tag or (f"v{version}" if version else ""),
        name=str(payload.get("name") or ""),
        notes=str(payload.get("body") or ""),
        html_url=str(payload.get("html_url") or GITHUB_RELEASES),
        published_at=str(payload.get("published_at") or ""),
        assets=assets,
        checksum_url=(checksum_asset or {}).get("url", ""),
        checksum_name=(checksum_asset or {}).get("name", ""),
        source=source,
        manifest=False,
    )


def from_manifest(payload: dict, source: str, manifest_url: str = "") -> UpdateInfo:
    if not isinstance(payload, dict):
        raise ValueError("manifest must be an object")
    version = normalize_version(payload.get("version") or payload.get("tag")
                                or payload.get("tag_name") or "")
    tag = str(payload.get("tag") or payload.get("tag_name")
              or (f"v{version}" if version else ""))
    if not re.fullmatch(r"\d+(?:\.\d+){1,3}(?:[-+][0-9A-Za-z.-]+)?", version):
        raise ValueError("manifest has no valid version")
    assets = []
    for a in payload.get("assets") or []:
        if not isinstance(a, dict):
            continue
        rec = _asset_record(a)
        url = rec["url"]
        if url and not url.lower().startswith(("http://", "https://")):
            # A mirror URL embeds the original URL in its path (e.g.
            # https://mirror/https://github.com/...).  stdlib urljoin would
            # collapse the embedded "https://" to "https:/", so resolve
            # relative names against the manifest's directory explicitly.
            if manifest_url:
                base = manifest_url.rsplit("/", 1)[0] + "/"
                url = base + url.lstrip("/")
            else:
                url = github_release_url(tag, url)
        rec["url"] = url
        rec["sha256"] = _sha_from_digest(a.get("sha256") or a.get("digest")) or rec["sha256"]
        assets.append(rec)
    checksum_url = str(payload.get("checksum_url") or "")
    if checksum_url and not checksum_url.lower().startswith(("http://", "https://")):
        if manifest_url:
            checksum_url = manifest_url.rsplit("/", 1)[0] + "/" + checksum_url.lstrip("/")
        else:
            checksum_url = github_release_url(tag, checksum_url)
    return UpdateInfo(
        version=version,
        tag=tag,
        name=str(payload.get("name") or ""),
        notes=str(payload.get("notes") or ""),
        html_url=str(payload.get("html_url")
                     or (f"https://github.com/{GITHUB_REPO}/releases/tag/{tag}"
                         if tag else GITHUB_RELEASES)),
        published_at=str(payload.get("published_at") or ""),
        assets=assets,
        checksum_url=checksum_url,
        checksum_name=str(payload.get("checksum_name") or ""),
        source=source,
        manifest=True,
    )


def urls_with_mirrors(url: str, cfg: dict | None) -> list[str]:
    out = [url] if url else []
    if url:
        for prefix in _mirrors(cfg):
            out.append(prefix + url)
    return list(dict.fromkeys(out))


def _read_candidates(urls: list[str], cfg: dict | None, timeout: float = 8.0,
                     max_bytes: int = MAX_MANIFEST) -> tuple[bytes | None, str, list[str]]:
    errors: list[str] = []
    for raw in urls:
        for url in urls_with_mirrors(raw, cfg):
            try:
                data = _http_get(url, timeout=timeout, max_bytes=max_bytes)
                return data, url, errors
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{url}: {type(exc).__name__}: {exc}")
    return None, "", errors


def check_for_update(cfg: dict | None = None, timeout: float = 8.0) -> tuple[UpdateInfo | None, str]:
    """Return (newest release info, error). Never raises for network failures."""
    cfg = cfg or {}
    custom = str(cfg.get("update_manifest_url") or "").strip()
    if custom:
        data, used, errors = _read_candidates([custom], cfg, timeout, MAX_MANIFEST)
        if data is None:
            return None, (errors[-1] if errors else "manifest unavailable")
        try:
            return from_manifest(json.loads(data.decode("utf-8")), used, used), ""
        except Exception as exc:  # noqa: BLE001
            return None, f"invalid custom manifest: {exc}"

    # 1) direct GitHub API
    direct_errors: list[str] = []
    try:
        payload = json.loads(_http_get(GITHUB_API, timeout=timeout,
                                       max_bytes=MAX_MANIFEST).decode("utf-8"))
        info = from_github_release(payload, "GitHub API")
        if info.version:
            return info, ""
        direct_errors.append("GitHub API returned no version")
    except Exception as exc:  # noqa: BLE001
        direct_errors.append(f"GitHub API: {type(exc).__name__}: {exc}")

    # 2) update-manifest.json shipped in each future Release; reachable via mirrors.
    for prefix in _mirrors(cfg):
        url = prefix + GITHUB_MANIFEST
        try:
            payload = json.loads(_http_get(url, timeout=timeout,
                                           max_bytes=MAX_MANIFEST).decode("utf-8"))
            return from_manifest(payload, f"镜像清单 · {prefix}", url), ""
        except Exception as exc:  # noqa: BLE001
            direct_errors.append(f"{url}: {type(exc).__name__}")

    # 3) Some proxies also forward the API endpoint.
    for prefix in _mirrors(cfg):
        url = prefix + GITHUB_API
        try:
            payload = json.loads(_http_get(url, timeout=timeout,
                                           max_bytes=MAX_MANIFEST).decode("utf-8"))
            info = from_github_release(payload, f"镜像 API · {prefix}")
            if info.version:
                return info, ""
        except Exception as exc:  # noqa: BLE001
            direct_errors.append(f"{url}: {type(exc).__name__}")
    return None, "；".join(direct_errors[-3:]) or "无法连接更新服务器"


def installer_asset(info: UpdateInfo | None) -> dict | None:
    if info is None:
        return None
    zips = [a for a in info.assets if str(a.get("name") or "").lower().endswith(".zip")]
    exact = [a for a in zips if f"v{info.version}".lower() in a["name"].lower()
             and "installer" in a["name"].lower()]
    if exact:
        return exact[0]
    inst = [a for a in zips if "installer" in a["name"].lower()]
    return (inst or zips or [None])[0]


def _checksum_urls(info: UpdateInfo, cfg: dict | None) -> list[str]:
    out = []
    if info.checksum_url:
        out.extend(urls_with_mirrors(info.checksum_url, cfg))
    if info.checksum_name:
        out.extend(urls_with_mirrors(github_release_url(info.tag, info.checksum_name), cfg))
    name = f"SHA256SUMS-v{info.version}.txt"
    out.extend(urls_with_mirrors(github_release_url(info.tag, name), cfg))
    return list(dict.fromkeys(out))


def expected_sha256(info: UpdateInfo, asset: dict, cfg: dict | None = None) -> tuple[str, str]:
    """Return (sha256, error). A GitHub API ``digest`` is preferred when present."""
    digest = _sha_from_digest(asset.get("sha256"))
    if digest:
        return digest, ""
    errors = []
    for url in _checksum_urls(info, cfg):
        try:
            data = _http_get(url, timeout=12.0, max_bytes=MAX_CHECKSUM)
            hashes = parse_checksum_text(data.decode("utf-8", errors="replace"))
            got = hashes.get(asset.get("name") or "", "")
            if got:
                return got, ""
            errors.append(f"{url}: archive not listed")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{url}: {type(exc).__name__}")
    return "", ("缺少 SHA-256 校验值，已拒绝自动安装" if not errors
                else "无法取得 SHA-256 校验值，已拒绝自动安装（" + errors[-1] + "）")


def _download_file(url: str, dest: Path, progress: Callable[[int], None] | None,
                   cancel) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=DOWNLOAD_TIMEOUT) as resp, open(dest, "wb") as fh:
        total = 0
        try:
            total = int(resp.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            total = 0
        done = 0
        while True:
            if cancel is not None and cancel.is_set():
                raise RuntimeError("cancelled")
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            done += len(chunk)
            if done > MAX_ARCHIVE:
                raise ValueError("update archive is too large")
            fh.write(chunk)
            if progress:
                progress(min(99, int(done * 100 / total)) if total
                         else min(95, done // (512 * 1024)))
    if done == 0:
        raise ValueError("empty download")


def download_update(info: UpdateInfo, cfg: dict | None, dest_dir: str | Path,
                    progress: Callable[[int], None] | None = None, cancel=None) -> dict:
    """Download the installer archive, verify SHA-256, and return its local path."""
    cfg = cfg or {}
    asset = installer_asset(info)
    if not asset:
        return {"ok": False, "error": "发布中没有可用的安装包（installer win64.zip）"}
    name = Path(asset.get("name") or "StarHelm-installer.zip").name
    dest = Path(dest_dir) / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    sha, err = expected_sha256(info, asset, cfg)
    if err:
        return {"ok": False, "error": err}
    errors: list[str] = []
    for url in urls_with_mirrors(asset.get("url") or "", cfg):
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            if tmp.exists():
                tmp.unlink()
            _download_file(url, tmp, progress, cancel)
            h = hashlib.sha256()
            with open(tmp, "rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
            got = h.hexdigest()
            if got.lower() != sha.lower():
                errors.append(f"{url}: SHA-256 不一致")
                tmp.unlink(missing_ok=True)
                continue
            os.replace(tmp, dest)
            if progress:
                progress(100)
            return {"ok": True, "path": str(dest), "sha256": got, "url": url, "error": ""}
        except RuntimeError as exc:
            tmp.unlink(missing_ok=True)
            if str(exc) == "cancelled":
                return {"ok": False, "error": "已取消下载"}
            errors.append(f"{url}: {exc}")
        except Exception as exc:  # noqa: BLE001
            tmp.unlink(missing_ok=True)
            errors.append(f"{url}: {type(exc).__name__}: {exc}")
    return {"ok": False, "error": "下载失败；" + "；".join(errors[-3:])}


def extract_installer(zip_path: str | Path, dest_dir: str | Path) -> Path:
    """Safely extract and locate the installer exe; rejects path traversal."""
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    root = str(dest.resolve()).lower() + os.sep
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if not str(target).lower().startswith(root) and target != dest.resolve():
                raise ValueError("installer archive contains an unsafe path")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    exes = sorted(dest.rglob("*.exe"))
    if not exes:
        raise ValueError("安装包中没有找到安装向导 exe")
    preferred = [p for p in exes if "安装向导" in p.name or "installer" in p.name.lower()]
    return (preferred or exes)[0]


def launch_installer(exe_path: str | Path) -> None:
    exe = Path(exe_path)
    flags = 0
    if sys.platform == "win32":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True, creationflags=flags)


def manual_download_urls(info: UpdateInfo | None, cfg: dict | None = None) -> list[str]:
    asset = installer_asset(info)
    if not asset:
        return []
    return urls_with_mirrors(asset.get("url") or "", cfg)


def release_page(info: UpdateInfo | None = None) -> str:
    return (info.html_url if info and info.html_url else GITHUB_RELEASES)
