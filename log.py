# -*- coding: utf-8 -*-
"""程序日志：滚动文件日志 + 全局异常捕获 + 诊断包导出（便于提交到 GitHub issue）。

日志位置：%LOCALAPPDATA%\\StarHelm\\logs\\starhelm.log（1MB × 5 份滚动备份）。
诊断包包含：全部日志 + 脱敏配置（口令打码）+ 环境信息。
"""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
import threading
import zipfile
from datetime import datetime
from pathlib import Path

LOG_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "StarHelm" / "logs"
_logger = None


def init(version: str = ""):
    """初始化日志与全局异常钩子；重复调用安全。"""
    global _logger
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    lg = logging.getLogger("starhelm")
    if lg.handlers:
        _logger = lg
        return lg
    lg.setLevel(logging.INFO)
    try:
        h = logging.handlers.RotatingFileHandler(
            LOG_DIR / "starhelm.log", maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        lg.addHandler(h)
    except Exception:
        lg.addHandler(logging.NullHandler())

    def hook(et, ev, tb):
        try:
            lg.error("未捕获异常", exc_info=(et, ev, tb))
        except Exception:
            pass
        sys.__excepthook__(et, ev, tb)

    sys.excepthook = hook

    def thook(args):
        try:
            name = args.thread.name if args.thread else "?"
            lg.error("线程异常 %s", name,
                     exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        except Exception:
            pass

    threading.excepthook = thook
    lg.info("=== 启动 v%s pid=%s ===", version, os.getpid())
    _logger = lg
    return lg


def get_logger():
    return _logger or logging.getLogger("starhelm")


def open_dir():
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(LOG_DIR))  # noqa: S606 (仅 Windows 资源管理器)
    except Exception as e:
        get_logger().error("打开日志目录失败: %s", e)


def export_zip(dest=None) -> Path:
    """导出诊断包 zip（日志 + 脱敏配置 + 环境信息），返回文件路径。"""
    import platform
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    dest = Path(dest) if dest else LOG_DIR
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    zp = dest / f"starhelm_diag_{stamp}.zip"
    cfg = {}
    try:
        cfg = json.loads((LOG_DIR.parent / "config.json").read_text(encoding="utf-8"))
    except Exception:
        cfg = {}
    if isinstance(cfg, dict) and cfg.get("passphrase"):
        cfg["passphrase"] = "***"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(LOG_DIR.glob("starhelm.log*")):
            z.write(f, f.name)
        z.writestr("config_redacted.json", json.dumps(cfg, ensure_ascii=False, indent=1))
        z.writestr("environment.txt",
                   f"time={datetime.now().isoformat()}\nplatform={platform.platform()}\n"
                   f"python={sys.version}\nfrozen={getattr(sys, 'frozen', False)}\n")
    get_logger().info("导出诊断包 %s", zp)
    return zp
