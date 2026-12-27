# -*- coding: utf-8 -*-
"""RSI 状态页公开 JSON 的只读客户端（仅标准库，不依赖 Qt）。

数据来自 https://status.robertsspaceindustries.com/ 的公开状态页 JSON
（Cachet 5.5.2 格式），不是 RSI 的正式 API。界面应标注来源与抓取时间，
并链接到官方状态页。

用法::

    from server_status import fetch_status

    data = fetch_status(max_age=60)
    if data["ok"]:
        # data["systems"] / data["issues"] / data["summary_label"] ...
        pass

成功结果的主要字段::

    {
      "ok": True, "error": "", "stale": False,
      "summary": "operational", "summary_label": "正常",
      "summary_kind": "ok", "status_kind": "ok",
      "systems": [{
          "name": "Persistent Universe", "name_zh": "持续宇宙（PU）",
          "status": "operational", "status_label": "正常",
          "status_kind": "ok",
          "permalink": "https://status.robertsspaceindustries.com/affected/persistent-universe/"
      }],
      "issues": [{
          "title": "...", "severity": "maintenance", "severity_label": "维护",
          "status_kind": "warn", "resolved": True,
          "created_at": "...", "permalink": "..."
      }],
      "issues_error": "",
      "fetched_at": 1790000000, "source": "RSI Status",
      "url": "https://status.robertsspaceindustries.com/"
    }

约定：
* ``fetch_status`` 不抛出网络/解析异常；失败且无缓存时返回 ``ok=False``。
* 每个来源站点的最近一次成功结果在模块内缓存 ``max_age`` 秒；``max_age<=0``
  强制刷新。缓存用锁保护，返回给调用方的始终是副本。
* 站点上次成功、本次失败时返回上次数据，带 ``stale=True`` 和本次的简短
  ``error``；``fetched_at`` 仍是原成功抓取时间。
* 主状态成功而事件历史失败时仍返回 ``ok=True``，``issues=[]``，
  ``issues_error`` 说明原因。
* 状态/严重度统一提供 ``status_kind``：``ok`` / ``warn`` / ``bad`` / ``unknown``；
  顶层同时给出 ``summary_kind`` 及其别名 ``status_kind``，便于总览上色。
"""

from __future__ import annotations

import copy
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
from typing import Any

# 公开状态页地址（不是官方 API 文档地址）
STATUS_URL = "https://status.robertsspaceindustries.com/"
STATUS_INDEX_URL = STATUS_URL + "index.json"
STATUS_HISTORY_URL = STATUS_URL + "affected/persistent-universe/index.json"

SOURCE = "RSI Status"
USER_AGENT = "StarHelm/1.2 (public status page reader)"
DEFAULT_TIMEOUT = 8.0
DEFAULT_MAX_AGE = 60.0
MAX_ISSUES = 3

_SYSTEM_NAMES_ZH = {
    "platform": "平台",
    "persistent universe": "持续宇宙（PU）",
    "arena commander": "竞技场指挥官（AC）",
}
_SYSTEM_SLUGS = {
    "platform": "platform",
    "persistent universe": "persistent-universe",
    "arena commander": "arena-commander",
}

# status/severity -> (中文标签, UI 上色键)
_STATUS_INFO = {
    "operational": ("正常", "ok"),
    "degraded_performance": ("性能下降", "warn"),
    "degraded": ("降级", "warn"),
    "under_maintenance": ("维护中", "warn"),
    "maintenance": ("维护", "warn"),
    "partial_outage": ("部分中断", "bad"),
    "major_outage": ("严重中断", "bad"),
}
_KIND_RANK = {"ok": 0, "unknown": 1, "warn": 2, "bad": 3}
_STATUS_RANK = {
    "operational": 0,
    "maintenance": 1,
    "under_maintenance": 1,
    "degraded_performance": 2,
    "degraded": 2,
    "partial_outage": 3,
    "major_outage": 4,
}

# 按状态页根地址分别保存最近一次成功结果：base_url -> (monotonic 时间, 结果)
_CACHE_LOCK = threading.Lock()
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


class _FetchError(Exception):
    """内部错误：只携带可直接展示给用户的简短原因。"""


def status_kind(status: Any) -> str:
    """把状态/严重度映射为 UI 上色键：ok / warn / bad / unknown。"""
    return _status_fields(status)[2]


def clear_cache() -> None:
    """清空模块内所有站点的状态缓存（线程安全）。"""
    with _CACHE_LOCK:
        _CACHE.clear()


def _status_fields(value: Any) -> tuple[str, str, str]:
    """返回 (规范化状态, 中文标签, kind)；未知值原样作为状态和标签返回。"""
    raw = value.strip() if isinstance(value, str) else ""
    key = raw.casefold()
    info = _STATUS_INFO.get(key)
    if info is not None:
        return key, info[0], info[1]
    if raw:
        return raw, raw, "unknown"
    return "", "未知", "unknown"


def _clean_text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().casefold() in {"true", "1", "yes"}
    return bool(value)


def _short_text(value: Any, limit: int = 80) -> str:
    text = " ".join(str(value).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _reason_text(reason: Any) -> str:
    """缩短底层网络异常，保留用户能理解的原因。"""
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return "请求超时"
    if isinstance(reason, ConnectionRefusedError):
        return "连接被拒绝"
    if isinstance(reason, socket.gaierror):
        return "域名解析失败"
    if isinstance(reason, ssl.SSLError):
        return "TLS 握手失败"
    if isinstance(reason, ConnectionResetError):
        return "连接被重置"
    if isinstance(reason, ConnectionAbortedError):
        return "连接被中止"
    text = _short_text(reason, 80) if reason is not None else ""
    return text or "网络不可达"


def _request_json(url: str, timeout: float) -> Any:
    """GET 并解析 JSON；所有网络/解析失败都转成 _FetchError。"""
    if not url.casefold().startswith(("http://", "https://")):
        raise _FetchError("状态页地址无效")

    try:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raise _FetchError(f"HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        raise _FetchError(_reason_text(exc.reason)) from None
    except (TimeoutError, socket.timeout):
        raise _FetchError("请求超时") from None
    except OSError as exc:
        # 含 ssl.SSLError、ConnectionError 等；_reason_text 中再细分。
        raise _FetchError(_reason_text(exc)) from None
    except ValueError:
        raise _FetchError("状态页地址无效") from None
    except Exception as exc:
        raise _FetchError(_short_text(exc, 80) or "请求失败") from None

    try:
        return json.loads(raw.decode("utf-8-sig"))
    except Exception:
        raise _FetchError("返回内容不是有效 JSON") from None


def _normalise_base(url: str | None) -> str:
    """接受站点根地址或 index.json 地址，统一为带尾斜杠的根地址。"""
    base = str(url).strip() if url is not None else STATUS_URL
    if not base:
        base = STATUS_URL
    if base.casefold().endswith("/index.json"):
        base = base[: -len("/index.json")] + "/"
    elif not base.endswith("/"):
        base += "/"
    return base


def _derive_summary(systems: list[dict[str, Any]]) -> tuple[str, str, str]:
    """summaryStatus 缺失时，用最严重的系统状态近似总览。"""
    if not systems:
        return "", "未知", "unknown"
    worst = max(
        systems,
        key=lambda item: (
            _KIND_RANK.get(item["status_kind"], _KIND_RANK["unknown"]),
            _STATUS_RANK.get(item["status"], 0),
        ),
    )
    return worst["status"], worst["status_label"], worst["status_kind"]


def _build_result(index_data: Any, base: str) -> dict[str, Any]:
    """把 index.json 转成稳定的结果结构（不含事件历史）。"""
    if not isinstance(index_data, dict):
        raise _FetchError("返回格式异常")
    raw_systems = index_data.get("systems")
    if not isinstance(raw_systems, list):
        raise _FetchError("返回格式异常：缺少 systems")

    systems: list[dict[str, Any]] = []
    for raw in raw_systems:
        if not isinstance(raw, dict):
            continue
        name = _clean_text(raw.get("name"))
        if not name:
            continue
        status, status_label, kind = _status_fields(raw.get("status"))
        key = name.casefold()
        slug = _SYSTEM_SLUGS.get(key)
        if not slug:
            slug = re.sub(r"[^a-z0-9]+", "-", key).strip("-")
        permalink = f"{base}affected/{slug}/" if slug else base
        systems.append(
            {
                "name": name,
                "name_zh": _SYSTEM_NAMES_ZH.get(key, name),
                "status": status,
                "status_label": status_label,
                "status_kind": kind,
                "permalink": permalink,
            }
        )

    if not systems:
        raise _FetchError("返回格式异常：没有可用的系统状态")

    raw_summary = _clean_text(index_data.get("summaryStatus"))
    if raw_summary:
        summary, summary_label, summary_kind = _status_fields(raw_summary)
    else:
        summary, summary_label, summary_kind = _derive_summary(systems)

    return {
        "ok": True,
        "error": "",
        "stale": False,
        "summary": summary,
        "summary_label": summary_label,
        "summary_kind": summary_kind,
        "status_kind": summary_kind,
        "systems": systems,
        "issues": [],
        "issues_error": "",
        "fetched_at": int(time.time()),
        "source": SOURCE,
        "url": base,
    }


def _parse_issues(history_data: Any, base: str) -> list[dict[str, Any]]:
    """取 persistent-universe 历史中最新的至多 3 条事件。"""
    if not isinstance(history_data, dict):
        raise _FetchError("返回格式异常")
    pages = history_data.get("pages")
    if not isinstance(pages, list):
        raise _FetchError("返回格式异常：缺少 pages")

    issues: list[dict[str, Any]] = []
    for raw in pages:
        if len(issues) >= MAX_ISSUES:
            break
        if not isinstance(raw, dict):
            continue
        title = _clean_text(raw.get("title"))
        if not title:
            continue
        if _clean_text(raw.get("is")).casefold() not in ("", "issue"):
            continue

        severity, severity_label, kind = _status_fields(raw.get("severity"))
        created_at = _clean_text(raw.get("createdAt")) or _clean_text(raw.get("created_at"))
        permalink = (
            _clean_text(raw.get("permalink"))
            or f"{base}affected/persistent-universe/"
        )
        issues.append(
            {
                "title": title,
                "severity": severity,
                "severity_label": severity_label,
                "status_kind": kind,
                "resolved": _as_bool(raw.get("resolved")),
                "created_at": created_at,
                "permalink": permalink,
            }
        )
    return issues


def _fallback(base: str, error: str) -> dict[str, Any]:
    """本次抓取失败：有该站点上次成功结果则带 stale 返回，否则 ok=False。"""
    with _CACHE_LOCK:
        entry = _CACHE.get(base)
        if entry is not None:
            result = copy.deepcopy(entry[1])
            result["stale"] = True
            result["error"] = error
            return result

    return {
        "ok": False,
        "error": error,
        "stale": False,
        "summary": "",
        "summary_label": "未知",
        "summary_kind": "unknown",
        "status_kind": "unknown",
        "systems": [],
        "issues": [],
        "issues_error": "",
        "fetched_at": 0,
        "source": SOURCE,
        "url": base,
    }


def fetch_status(
    timeout: float = DEFAULT_TIMEOUT,
    max_age: float = DEFAULT_MAX_AGE,
    url: str | None = None,
) -> dict[str, Any]:
    """同步读取 RSI 公开状态页；不抛网络异常，可由 UI 放进 QThread 调用。

    参数：
    * ``timeout``：单次 HTTP 请求的超时秒数（主状态、事件历史各一次）。
    * ``max_age``：成功结果可复用多少秒；``<=0`` 强制刷新。
    * ``url``：状态页根地址（也接受 ``.../index.json``），默认官方站点；
      测试时可指向本地模拟站点或不可达地址。

    返回字段见模块文档。多线程调用安全；每个线程拿到独立的 dict 副本。
    """
    base = _normalise_base(url)

    try:
        cache_seconds = float(max_age)
    except (TypeError, ValueError):
        cache_seconds = 0.0
    if cache_seconds > 0:
        with _CACHE_LOCK:
            entry = _CACHE.get(base)
            if entry is not None and (time.monotonic() - entry[0]) < cache_seconds:
                return copy.deepcopy(entry[1])

    try:
        index_data = _request_json(base + "index.json", timeout)
        result = _build_result(index_data, base)
    except _FetchError as exc:
        return _fallback(base, f"状态页抓取失败：{exc}")
    except Exception:
        return _fallback(base, "状态页抓取失败：内部错误")

    try:
        history_data = _request_json(
            base + "affected/persistent-universe/index.json", timeout
        )
        result["issues"] = _parse_issues(history_data, base)
    except _FetchError as exc:
        # 事件历史是附加信息，失败时保留主状态。
        result["issues_error"] = f"事件历史暂时不可用：{exc}"
    except Exception:
        result["issues_error"] = "事件历史暂时不可用：内部错误"

    with _CACHE_LOCK:
        _CACHE[base] = (time.monotonic(), copy.deepcopy(result))
    return copy.deepcopy(result)
