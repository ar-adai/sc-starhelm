# -*- coding: utf-8 -*-
"""游戏扫描面板 OCR 解析（Star Citizen 采矿 HUD，中文客户端）。

纯 Python 模块，面向 PySide6 桌面应用。分为两层：

* :func:`recognize_image` —— 用 RapidOCR (ONNX) 对截图/面板 ROI 做多种预处理，
  再把各变体的文本框合并成"视觉行"，输出 lines / raw_text。
* :func:`parse_scan` —— 只做解析：读取 lines（或 recognize_image 的结果 dict，
  或纯文本 raw_text），结合每个文本框的 x/y 几何与格式先验，解析
  mass / resistance_pct / instability / composition_scu / composition。

设计原则
--------
1. 数字靠跨变体投票 + 位置/格式先验；矿物名称从不猜测，只保留 OCR 原文（或空串）。
2. OCR 结果有歧义且没有多数证据时，字段返回 None，并在 uncertain / notes 里说明。
3. RapidOCR / OpenCV / NumPy 从 ``build/_pydeps_ocr`` 延迟加载（可被环境变量
   ``SC_OCR_DEPS`` 覆盖）。依赖缺失或任何运行期异常时，recognize_image 返回带
   ``error`` 的空结构，不抛异常；parse_scan 永不抛异常。
4. recognize_image 使用模块级懒加载引擎并串行推理（RapidOCR 引擎非线程安全）。

环境变量
--------
SC_OCR_DEPS           覆盖 ``build/_pydeps_ocr`` 所在目录（设为空/不存在目录可测试降级）。
SC_OCR_VARIANTS       当 variants=True 时使用的变体列表，逗号分隔；
                      设为 off/none/raw/0 表示只用原图（等价 variants=False）。
SC_OCR_MAX_SIDE       上采样变体的最长边上限（像素），默认 1600，避免全屏/大 ROI 内存与耗时爆炸。
SC_OCR_TEXT_SCORE     RapidOCR 最低文本得分，默认 0.1。

示例
----
>>> res = recognize_image("shot.png", roi=(1190, 400, 1520, 670))
>>> out = parse_scan(res)            # 或 parse_scan(res["lines"]) / parse_scan(res["raw_text"])
>>> out["mass"], out["instability"], out["composition_scu"]

注意
----
* OpenCV 的 imread 不能读中文路径，这里统一用 PIL 打开后转成 NumPy BGR。
* 在 1920x1080 截图的面板 ROI（330x270）上，7 个默认变体热缓存后约 2-3 秒；进程内首次
  调用约 4.5-5 秒（ONNX 形状/线程冷启动）。全屏识别可用但明显更慢，且小字识别质量差，
  强烈建议传 ROI。可先调用 :func:`warmup`（约 2-3 秒）并保留同一进程复用引擎。
* 名称可靠识别率很低（发光 + 模糊 + 字形相近）。本模块不会用矿物词典/形状去补全名称。
* 组合百分比等字段可能被 OCR 稳定地读错 0.01（见测试报告），high confidence 不等于
  真值保证，UI 应允许人工校正（可选用 :func:`apply_corrections`）。
"""

from __future__ import annotations

import copy
import math
import os
import re
import sys
import threading
import time
import unicodedata
from statistics import median
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "VERSION",
    "VARIANT_NAMES",
    "DEFAULT_VARIANTS",
    "recognize_image",
    "parse_scan",
    "apply_corrections",
    "warmup",
    "is_available",
    "clear_engine_cache",
]

VERSION = "1.0.0"

#: 每个变体的名字（可传给 recognize_image(variants=[...]) 或 SC_OCR_VARIANTS）。
VARIANT_NAMES: Tuple[str, ...] = (
    "raw",
    "up2",
    "gray2_clahe",
    "gray2_clahe_sharp",
    "gray3_tile4_clahe",
    "gray3_clahe_sharp",
    "gray4_clahe",
    "gray3_noclahe",
)
#: variants=True 时默认使用的变体（7 个；"up2" 仍可显式加入，但默认省去以控制冷启动耗时）。
DEFAULT_VARIANTS: Tuple[str, ...] = (
    "raw",
    "gray2_clahe",
    "gray2_clahe_sharp",
    "gray3_tile4_clahe",
    "gray3_clahe_sharp",
    "gray4_clahe",
    "gray3_noclahe",
)

ENV_DEPS = "SC_OCR_DEPS"
ENV_VARIANTS = "SC_OCR_VARIANTS"
ENV_MAX_SIDE = "SC_OCR_MAX_SIDE"
ENV_TEXT_SCORE = "SC_OCR_TEXT_SCORE"

_DEFAULT_MAX_SIDE = 1600.0
_DEFAULT_TEXT_SCORE = 0.1
_BOX_THRESH = 0.3
_UNCLIP_RATIO = 1.8

# ---------------------------------------------------------------------------
# 运行时（RapidOCR / cv2 / numpy / PIL）延迟加载
# ---------------------------------------------------------------------------
_RUNTIME_LOCK = threading.RLock()
_RUNTIME: Optional[Dict[str, Any]] = None
_RUNTIME_ERROR: Optional[str] = None
_ENGINES: Dict[str, Any] = {}
_DEPS_PATHS: List[str] = []


def _project_root() -> str:
    return os.path.dirname(os.path.abspath(__file__))


def _deps_dir() -> str:
    """返回 OCR 依赖目录。显式设置 SC_OCR_DEPS 时只认该目录（便于测试降级）。"""
    env = os.environ.get(ENV_DEPS, "").strip()
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(_project_root(), "build", "_pydeps_ocr")


def _load_runtime() -> Dict[str, Any]:
    """在锁内加载 numpy / cv2 / PIL / RapidOCR；失败抛 RuntimeError（带原始异常文本）。"""
    global _RUNTIME, _RUNTIME_ERROR
    with _RUNTIME_LOCK:
        if _RUNTIME is not None:
            return _RUNTIME
        deps = _deps_dir()
        added: List[str] = []
        if os.path.isdir(deps):
            # 依赖目录放在最前面：优先用其中的 numpy / cv2 / PIL（与内置模型匹配）。
            if deps in sys.path:
                sys.path.remove(deps)
            sys.path.insert(0, deps)
            added.append(deps)
        _DEPS_PATHS[:] = added
        try:
            import numpy as np  # type: ignore
            import cv2  # type: ignore
            from PIL import Image as PILImage  # type: ignore
            from rapidocr_onnxruntime import RapidOCR  # type: ignore
        except Exception as exc:  # ImportError / AttributeError（numpy 版本冲突）等
            _RUNTIME_ERROR = "%s: %s" % (type(exc).__name__, exc)
            raise RuntimeError(
                "OCR 依赖不可用（需要 rapidocr_onnxruntime + onnxruntime + numpy + "
                "opencv + Pillow；请确认 %s 存在且完整）: %s" % (deps, _RUNTIME_ERROR)
            ) from exc
        _RUNTIME = {"np": np, "cv2": cv2, "PILImage": PILImage, "RapidOCR": RapidOCR}
        _RUNTIME_ERROR = None
        return _RUNTIME


def _text_score() -> float:
    raw = os.environ.get(ENV_TEXT_SCORE, "").strip()
    if raw:
        try:
            value = float(raw)
            if 0.0 <= value <= 1.0:
                return value
        except ValueError:
            pass
    return _DEFAULT_TEXT_SCORE


def _max_side() -> float:
    raw = os.environ.get(ENV_MAX_SIDE, "").strip()
    if raw:
        try:
            value = float(raw)
            if value >= 256:
                return value
        except ValueError:
            pass
    return _DEFAULT_MAX_SIDE


def _get_engine(kind: str = "det") -> Any:
    """懒加载并缓存 RapidOCR 引擎。kind='det' 检测+识别；kind='rec' 仅识别。"""
    rt = _load_runtime()
    with _RUNTIME_LOCK:
        engine = _ENGINES.get(kind)
        if engine is None:
            RapidOCR = rt["RapidOCR"]
            if kind == "rec":
                engine = RapidOCR(use_text_det=False, use_angle_cls=False, text_score=0.0)
            else:
                engine = RapidOCR(
                    use_text_det=True, use_angle_cls=False, text_score=_text_score()
                )
            _ENGINES[kind] = engine
        return engine


def is_available() -> Tuple[bool, Optional[str]]:
    """返回 (OCR 运行时是否可加载, 错误文本)。不创建引擎、不抛异常。"""
    try:
        _load_runtime()
        return True, None
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def warmup() -> Tuple[bool, Optional[str]]:
    """预加载 RapidOCR 引擎并跑一次合成小图，触发 ONNX 检测+识别预热。

    建议 UI 在后台线程启动时调用一次（约 0.2-0.6s），可显著降低首次识别延迟。
    """
    try:
        engine = _get_engine("det")
        rt = _load_runtime()
        np, cv2 = rt["np"], rt["cv2"]
        # 典型 330x270 面板 ROI 的 2x/3x/4x 变体尺寸：分别触发检测模型的不同输入形状
        for h, w, scale in ((540, 660, 1.0), (810, 990, 1.5), (1080, 1320, 2.0)):
            canvas = np.zeros((h, w, 3), dtype=np.uint8)
            cv2.putText(canvas, "SCAN 4535 22%", (int(100 * scale), int(240 * scale)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8 * scale, (255, 255, 255), max(1, int(2 * scale)), cv2.LINE_AA)
            cv2.putText(canvas, "140.28 1529 SCU", (int(100 * scale), int(300 * scale)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8 * scale, (255, 255, 255), max(1, int(2 * scale)), cv2.LINE_AA)
            cv2.putText(canvas, "13.39% 528 46.41%", (int(100 * scale), int(460 * scale)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8 * scale, (255, 255, 255), max(1, int(2 * scale)), cv2.LINE_AA)
            with _RUNTIME_LOCK:
                engine(canvas, text_score=_text_score(), box_thresh=_BOX_THRESH, unclip_ratio=_UNCLIP_RATIO)
        return True, None
    except Exception as exc:  # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)


def clear_engine_cache() -> None:
    """丢弃已创建的引擎（测试/重载依赖时用）。"""
    with _RUNTIME_LOCK:
        _ENGINES.clear()


# ---------------------------------------------------------------------------
# 预处理变体
# ---------------------------------------------------------------------------
def _resolve_variants(variants: Any) -> List[str]:
    """把 variants 参数/环境变量解析成变体名列表。未知名字抛 ValueError。"""
    if variants is False or variants is None:
        return ["raw"]
    if variants is True:
        env = os.environ.get(ENV_VARIANTS, "").strip()
        if not env:
            return list(DEFAULT_VARIANTS)
        low = env.lower()
        if low in {"0", "off", "false", "none", "raw", "single", "no"}:
            return ["raw"]
        if low in {"all", "default", "on", "true"}:
            return list(DEFAULT_VARIANTS)
        names = [part.strip().lower() for part in env.split(",") if part.strip()]
    elif isinstance(variants, str):
        names = [variants.strip().lower()]
    else:
        try:
            names = [str(part).strip().lower() for part in variants]
        except TypeError as exc:
            raise ValueError("variants 必须是 bool 或变体名序列") from exc
        names = [name for name in names if name]
    unknown = [name for name in names if name not in VARIANT_NAMES]
    if unknown:
        raise ValueError(
            "未知 OCR 变体: %s；可用: %s" % (", ".join(unknown), ", ".join(VARIANT_NAMES))
        )
    ordered = list(dict.fromkeys(names))
    return ordered or ["raw"]


def _unsharp_gray(cv2: Any, gray: Any, sigma: float = 1.2, amount: float = 1.4) -> Any:
    blur = cv2.GaussianBlur(gray, (0, 0), sigma)
    return cv2.addWeighted(gray, 1.0 + amount, blur, -amount, 0)


def _build_variant(crop_bgr: Any, name: str, rt: Dict[str, Any], max_side: float) -> Any:
    """返回 (预处理后的 BGR 图像, 实际缩放比例)。缩放比例用于把框映射回原图坐标。"""
    np = rt["np"]
    cv2 = rt["cv2"]
    h, w = crop_bgr.shape[:2]
    if name == "raw":
        return crop_bgr, 1.0

    specs = {
        # name: (nominal_scale, mode, clip, tile, sharp)
        "up2": (2.0, "color", 0.0, 0, False),
        "gray2_clahe": (2.0, "gray", 2.5, 8, False),
        "gray2_clahe_sharp": (2.0, "gray", 2.5, 8, True),
        "gray3_tile4_clahe": (3.0, "gray", 2.0, 4, False),
        "gray3_clahe_sharp": (3.0, "gray", 2.5, 8, True),
        "gray4_clahe": (4.0, "gray", 2.5, 8, False),
        "gray3_noclahe": (3.0, "gray_plain", 0.0, 0, False),
    }
    nominal_scale, mode, clip, tile, sharp = specs[name]
    longest = float(max(h, w, 1))
    scale = min(float(nominal_scale), float(max_side) / longest)
    if scale <= 0:
        raise ValueError("图像尺寸无效，无法预处理")
    interp = cv2.INTER_CUBIC
    if abs(scale - 1.0) < 1e-6:
        resized = crop_bgr
        actual_scale = 1.0
    else:
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        # 精确的实际比例（new_w/w 与 new_h/h 可能因取整略有差异，用宽高比计算映射）
        resized = cv2.resize(crop_bgr, (new_w, new_h), interpolation=interp)
        actual_scale = (new_w / float(w) + new_h / float(h)) / 2.0
    if mode == "color":
        return resized, actual_scale
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    if mode != "gray_plain":
        gray = cv2.createCLAHE(clipLimit=float(clip), tileGridSize=(int(tile), int(tile))).apply(gray)
        if sharp:
            gray = _unsharp_gray(cv2, gray)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), actual_scale


# ---------------------------------------------------------------------------
# 文本归一化 / 分词 / 数字解释
# ---------------------------------------------------------------------------
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_CONF_MAP = {
    "O": "0", "o": "0", "D": "0", "Q": "0",
    "l": "1", "I": "1", "i": "1", "|": "1", "!": "1",
    "Z": "2", "z": "2",
    "S": "5", "s": "5", "$": "5",
    "B": "8",
    "g": "9", "q": "9",
}
_NUM_CLASS_CHARS = "0-9OoDIlSZBgszqQ|!$.,"
_EMBED_RE = re.compile("[" + _NUM_CLASS_CHARS + "]+")
_NUM_RE = re.compile(r"^\d+(?:[.,]\d+)*$")
_INTERNAL_DELIMS_RE = re.compile(r"[:：;；|/\\=+_~()\[\]{}<>\"'`]")
_TEXT_TRIM = " \t\r\n\u3000:：;；,，.。!！?？\"'“”‘’()（）[]【】{}<>《》|/\\-—_=+~*•·%"
_TRAILING_PUNCT = ".,;:!?\"'`，。；：！？"
_DIGIT_TRIM_TAIL = set("0123456789")


def _normalize_text(text: Any) -> str:
    if text is None:
        return ""
    s = unicodedata.normalize("NFKC", str(text))
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    s = s.replace("，", ",").replace("。", ".").replace("、", ",")
    s = s.replace("·", ".").replace("•", ".").replace("…", "...")
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", s)
    s = s.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return s


def _clean_text(text: Any) -> str:
    """用于 lines[].text / raw_text 的展示文本：NFKC、去控制字符、压缩空白。"""
    if text is None:
        return ""
    s = _normalize_text(text)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _map_confusables(s: str) -> Tuple[Optional[str], bool]:
    """把数字上下文里的 O/l/S/B/Z/g/q 等映射为数字；含其他字符则返回 (None, False)。"""
    out: List[str] = []
    used = False
    for ch in s:
        if "0" <= ch <= "9":
            out.append(ch)
        elif ch == "." or ch == ",":
            out.append(ch)
        elif ch in _CONF_MAP:
            out.append(_CONF_MAP[ch])
            used = True
        else:
            return None, False
    return "".join(out), used


def _clean_mapped(mapped: Optional[str]) -> Optional[str]:
    if mapped is None:
        return None
    n = mapped.strip()
    if not n:
        return None
    n = n.rstrip(".,")
    while n.startswith(","):
        n = n[1:]
    if n.startswith("."):
        n = "0" + n
    if not n or not _NUM_RE.match(n):
        return None
    if not any("0" <= ch <= "9" for ch in n):
        return None
    return n


def _unit_like(s: str) -> bool:
    """判断 OCR 文本片段是否像 'SCU' 单位（容忍 5cu/Sc0/SU 等误读）。

    必须含至少一个英文字母：避免把 '50' 这类纯数字串成 'SO' 误判为单位。
    """
    raw = s.strip(".,;:!?%")
    if not raw or not re.search(r"[A-Za-z]", raw):
        return False
    u = raw.upper().replace("5", "S").replace("0", "O").replace("$", "S")
    if not (2 <= len(u) <= 3):
        return False
    return bool(re.fullmatch(r"S(?:C|G)?[UOQVW]?", u))


def _split_unit_suffix(core: str) -> Tuple[Optional[str], Optional[str]]:
    """把 '1529ScU' / '15295c0' 拆成 (数字前缀, 单位后缀)；没有则返回 (None, None)。"""
    for k in (3, 2):
        if len(core) > k and _unit_like(core[-k:]):
            prefix = core[:-k]
            mapped, _ = _map_confusables(prefix)
            num = _clean_mapped(mapped)
            if num is not None:
                return num, core[-k:]
    return None, None


def _blank_token(raw: str, kind: str) -> Dict[str, Any]:
    return {
        "raw": raw,
        "kind": kind,        # number | unit | text
        "num": None,
        "pct": False,
        "unit": False,       # number+unit 或 unit-only 均为 True
        "embedded": False,   # 数字是从字母串中抠出来的（H285 / PE9905），不作为字段值
        "adjacent": False,   # 数字紧邻字母/汉字（如 托石528、不每3性）；规范文本选择时降权
        "confusable": False,
        "cjk": False,
        "x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0,
        "score": 0.0, "source": "",
        "_cx": 0.0, "_len": 1,
    }


def _tokenize_observation(
    text: Any, x0: float, width: float, y: float, h: float,
    score: float, source: str,
) -> List[Dict[str, Any]]:
    """把一个 OCR 文本框切成数字/单位/文本 token，并估计每个 token 的 x 中心。

    * 数字上下文映射 O/0、l/1、S/5 等；
    * 识别 SCU 单位（含 '15 29 SCU' / '15295c0' 等 OCR 噪声）；
    * 只把"纯数字+可选单位"的空白块合并（如 '160 28 1' → '160281'）；
      像 '46415 262' 这种 ≥3 位的多段不合并，避免把百分比+品质粘成一个数。
    """
    s = _normalize_text(text)
    L = max(1, len(s))
    raw_chunks = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", s)]
    pieces: List[Tuple[str, int, int]] = []
    i = 0
    while i < len(raw_chunks):
        j = i
        while j < len(raw_chunks) and re.fullmatch(r"\d+", raw_chunks[j][0]):
            j += 1
        run_len = j - i
        has_unit_follow = (
            j < len(raw_chunks)
            and _unit_like(raw_chunks[j][0].strip(".,;:!?"))
        )
        join = False
        if run_len >= 1 and has_unit_follow:
            join = True
        elif run_len >= 2:
            groups = [c[0] for c in raw_chunks[i:j]]
            # '160 28 1' / '15 29' / '140 28' → 可能是一个被空格拆开的数字
            # '46415 262' / '528 262' → 各段都 ≥3 位，视为不同列，不合并
            if not all(len(g) >= 3 for g in groups) and (
                len(groups[-1]) <= 2 or len(groups[-2]) <= 2
            ):
                join = True
        if join:
            end_chunk = j if has_unit_follow and j < len(raw_chunks) else j - 1
            joined = "".join(c[0] for c in raw_chunks[i:end_chunk + 1])
            pieces.append((joined, raw_chunks[i][1], raw_chunks[end_chunk][2]))
            i = end_chunk + 1
            continue
        pieces.append((raw_chunks[i][0], raw_chunks[i][1], raw_chunks[i][2]))
        i += 1

    tokens: List[Dict[str, Any]] = []

    def emit_text(fragment: str, start: int, end: int) -> None:
        core = fragment.strip(_TEXT_TRIM)
        if not core:
            return
        if not any(ch.isalpha() or _CJK_RE.match(ch) for ch in core):
            return
        # 至少包含字母/汉字才保留为文本 token（纯标点丢弃）
        leading = len(fragment) - len(fragment.lstrip(_TEXT_TRIM))
        trailing = len(fragment) - len(fragment.rstrip(_TEXT_TRIM))
        tok = _blank_token(core, "text")
        tok["cjk"] = bool(_CJK_RE.search(core))
        tok["_cx"] = (start + leading + end - trailing) / 2.0
        tok["_len"] = max(1, len(core))
        tokens.append(tok)

    def emit_number(raw: str, num: str, pct: bool, unit: bool, embedded: bool,
                    confusable: bool, start: int, end: int, adjacent: bool = False) -> None:
        tok = _blank_token(raw, "number")
        tok["num"] = num
        tok["pct"] = bool(pct)
        tok["unit"] = bool(unit)
        tok["embedded"] = bool(embedded)
        tok["adjacent"] = bool(adjacent)
        tok["confusable"] = bool(confusable)
        tok["_cx"] = (start + end) / 2.0
        tok["_len"] = max(1, len(raw))
        tokens.append(tok)

    def emit_unit(raw: str, start: int, end: int) -> None:
        tok = _blank_token(raw, "unit")
        tok["unit"] = True
        tok["_cx"] = (start + end) / 2.0
        tok["_len"] = max(1, len(raw))
        tokens.append(tok)

    def emit_part(part: str, start: int, end: int, pct: bool) -> None:
        if not part:
            return
        core = part.rstrip(_TRAILING_PUNCT)
        if not core:
            return
        # 1) 带单位后缀的数字（1529ScU / 15.29SCU / 15295c0）
        num, _unit = _split_unit_suffix(core)
        if num is not None:
            emit_number(part, num, pct, True, False, any(c in _CONF_MAP for c in part),
                        start, start + len(core))
            return
        # 2) 整个片段是数字（可含 O/l/S 等误读）
        mapped, used = _map_confusables(core)
        num = _clean_mapped(mapped)
        if num is not None:
            emit_number(part, num, pct, False, False, used, start, start + len(core))
            return
        # 3) 整个片段是单位
        if _unit_like(core):
            emit_unit(core, start, start + len(core))
            return
        # 4) 字母/汉字里夹着数字（H285 / PE9905 / 13.39%托石528 的第二段）
        cursor = start
        for m in _EMBED_RE.finditer(part):
            run = m.group(0)
            core_run = run.rstrip(".,")
            mapped_run, used_run = _map_confusables(core_run)
            num_run = _clean_mapped(mapped_run)
            if num_run is None:
                continue
            left_ch = part[m.start() - 1] if m.start() > 0 else ""
            right_ch = part[m.end()] if m.end() < len(part) else ""
            embedded = bool(
                (left_ch.isascii() and left_ch.isalpha())
                or (right_ch.isascii() and right_ch.isalpha())
            )
            emit_text(part[cursor - start:m.start()], cursor, start + m.start())
            emit_number(
                run, num_run, False, False, embedded, used_run,
                start + m.start(), start + m.start() + len(core_run),
                adjacent=bool(
                    (left_ch and (left_ch.isalnum() or _CJK_RE.match(left_ch)))
                    or (right_ch and (right_ch.isalnum() or _CJK_RE.match(right_ch)))
                ),
            )
            cursor = start + m.end()
        if cursor < end:
            emit_text(part[cursor - start:], cursor, end)

    for piece, pstart, pend in pieces:
        # 先按内部标点（: / | 等）切分；. 和 , 保留（小数/千分位）
        bounds: List[Tuple[int, int]] = []
        last = 0
        for m in _INTERNAL_DELIMS_RE.finditer(piece):
            if m.start() > last:
                bounds.append((last, m.start()))
            last = m.end()
        if last < len(piece):
            bounds.append((last, len(piece)))
        if not bounds:
            continue
        for a, b in bounds:
            sub = piece[a:b]
            # 去掉两端的逗号/分号等（保留 . 和 % 交给数字解析）
            lead = 0
            while lead < len(sub) and sub[lead] in ",;!?\"'`":
                lead += 1
            trail = len(sub)
            while trail > lead and sub[trail - 1] in ",;!?\"'`":
                trail -= 1
            sub = sub[lead:trail]
            if not sub:
                continue
            ss = pstart + a + lead
            if "%" in sub:
                pos = 0
                parts = sub.split("%")
                for idx, chunk in enumerate(parts):
                    if chunk:
                        emit_part(chunk, ss + pos, ss + pos + len(chunk), idx < len(parts) - 1)
                    pos += len(chunk) + 1
            else:
                emit_part(sub, ss, ss + len(sub), False)

    if not tokens:
        return []
    for tok in tokens:
        tok["y"] = float(y)
        tok["h"] = float(h)
        tok["score"] = float(score)
        tok["source"] = str(source)
        if len(tokens) == 1:
            tok["x"] = float(x0 + width / 2.0)
            tok["w"] = float(width)
        else:
            tok["x"] = float(x0 + width * (tok["_cx"] / L))
            tok["w"] = float(max(1.0, width * tok["_len"] / L))
        tok.pop("_cx", None)
        tok.pop("_len", None)
    return tokens


# ---------------------------------------------------------------------------
# 数字解释（保守：格式先验 + 只在有把握时推断）
# ---------------------------------------------------------------------------
_PROFILES: Dict[str, Dict[str, Any]] = {
    "mass": {"integer": True, "decimals": 0, "min": 0.0, "max": 9_999_999.0},
    "resistance": {"integer": False, "decimals": 0, "min": 0.0, "max": 100.0},
    "instability": {"integer": False, "decimals": 2, "min": 0.0, "max": 9_999_999.0},
    "composition_scu": {"integer": False, "decimals": 2, "min": 0.0, "max": 9_999_999.0},
    "composition_pct": {"integer": False, "decimals": 2, "min": 0.0, "max": 100.0},
    "quality": {"integer": True, "decimals": 0, "min": 0.0, "max": 9_999_999.0},
}

# 第二名/噪声截断时允许丢掉的尾部字符（百分号/箭头常被读成这些）
_NOISE_TAIL = set("1456890")


def _dedupe_candidates(cands: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    best: Dict[float, Dict[str, Any]] = {}
    for cand in cands:
        value = cand["value"]
        prev = best.get(value)
        if prev is None or cand["rank"] < prev["rank"]:
            best[value] = cand
        elif cand["rank"] == prev["rank"]:
            for flag in cand.get("flags", []):
                if flag not in prev["flags"]:
                    prev["flags"].append(flag)
    return list(best.values())


def _num_candidates(numtext: str, profile_name: str) -> List[Dict[str, Any]]:
    """把数字串解释为字段值候选。返回 [{value, kind, rank, flags}]。

    rank: 0=直接可读; 1=轻微规范化（千分位/截掉多余小数位/逗号当小数点）;
          2=格式推断（补小数点/丢尾部噪声/小数位偏少）; 3=弱猜测（缺小数部分）。
    同一数字串可能给出多个候选（如 140281 → 1402.81 与 140.28），由跨变体投票裁决；
    票数相同则返回 None（保守）。
    """
    prof = _PROFILES[profile_name]
    integer_only = bool(prof["integer"])
    k = int(prof["decimals"])
    lo, hi = float(prof["min"]), float(prof["max"])
    out: List[Dict[str, Any]] = []
    s = (numtext or "").strip().strip(".,")
    if not s or not any("0" <= ch <= "9" for ch in s):
        return []

    def add(value: Optional[float], kind: str, rank: int, flags: Optional[List[str]] = None) -> None:
        if value is None:
            return
        if not math.isfinite(value):
            return
        if value < lo - 1e-9 or value > hi + 1e-9:
            return
        value = round(float(value), 6)
        if value == int(value):
            value = float(int(value))
        out.append({"value": value, "kind": kind, "rank": rank, "flags": list(flags or [])})

    def add_fixed_from_string(a: str, b: str, sep: str, flags: List[str]) -> None:
        """处理带小数点的 a.sep b（field 为固定小数位 k 或 resistance k=0）。"""
        if not a or not b:
            return
        if k == 0:
            # resistance：正常是整数百分比；出现小数点时按实际值读（最多保留 2 位，多了截断）
            if len(b) <= 2:
                add(float(a + "." + b), "exact", 0, flags + ["decimal value in percent field"])
            else:
                add(float(a + "." + b[:2]), "truncated_decimals", 1,
                    flags + ["extra decimal digits ignored"])
            return
        if len(b) == k:
            if sep == ",":
                add(float(a + "." + b), "decimal_comma", 1, flags + ["comma treated as decimal point"])
            else:
                add(float(a + "." + b), "exact", 0, flags)
        elif len(b) > k:
            add(float(a + "." + b[:k]), "truncated_decimals", 1,
                flags + ["extra decimal digits ignored (fixed 2-decimal HUD format)"])
        else:
            add(float(a + "." + b), "short_decimal", 2,
                flags + ["fraction has fewer digits than expected; OCR may have dropped a digit"])

    seps = [idx for idx, ch in enumerate(s) if ch in ".,"]
    if not seps:
        d = s
        L = len(d)
        if integer_only:
            add(float(int(d)), "exact", 0)
            return _dedupe_candidates(out)
        if k == 0:
            # 整数百分比；末尾可能粘了被读成数字的 '%'
            value = int(d)
            if value <= hi:
                add(float(value), "exact", 0)
            else:
                for drop in (1, 2):
                    if L - drop < 1:
                        break
                    tail = d[-drop:]
                    # 只在尾部看起来像百分号误读（4/5/6/8/9/0/3）时裁剪一次
                    if drop == 1 and tail[0] in set("4568903"):
                        v2 = int(d[:-1])
                        if lo <= v2 <= hi:
                            add(float(v2), "trimmed_noise", 2,
                                ["trailing percent sign may have been read as digit"])
                    break
            return _dedupe_candidates(out)
        # 固定 2 位小数字段
        if L <= k:
            add(float(int(d)), "integer_guess", 3,
                ["decimal part missing; value may be incomplete"])
            return _dedupe_candidates(out)
        base = int(d[:-k]) + int(d[-k:]) / float(10 ** k)
        if lo <= base <= hi:
            add(base, "inferred_decimal", 2,
                ["decimal point inferred (fixed 2-decimal HUD format)"])
            # 6 位以上的数字，末位 1 常来自数值后的箭头 '◄'；保留为并列候选
            if L >= k + 4 and d.endswith("1"):
                d2 = d[:-1]
                if len(d2) > k:
                    v2 = int(d2[:-k]) + int(d2[-k:]) / float(10 ** k)
                    if lo <= v2 <= hi:
                        add(v2, "trimmed_noise", 2, ["trailing stray digit ignored"])
        else:
            # 主解释越界（如百分比 46415 → 464.15）：丢掉尾部噪声再试
            for drop in (1, 2, 3):
                if L - drop <= k:
                    break
                d2 = d[:-drop]
                v2 = int(d2[:-k]) + int(d2[-k:]) / float(10 ** k)
                if lo <= v2 <= hi:
                    add(v2, "trimmed_noise", 2, ["trailing OCR noise ignored"])
                    break
        return _dedupe_candidates(out)

    if integer_only:
        # 整数（质量/品质）可带千分位：4,535 / 4.535 / 4,535,000
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):
            digits = re.sub(r"[.,]", "", s)
            add(float(int(digits)), "thousands", 1, ["separator interpreted as thousands grouping"])
        return _dedupe_candidates(out)

    if len(seps) >= 2:
        # 标准千分位 + 小数：1,234.5 / 1.234,56
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+\.\d+", s):
            s2 = s.replace(",", "")
            a, b = s2.split(".", 1)
            add_fixed_from_string(a, b, ".", ["thousands separators removed"])
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", s):
            s2 = s.replace(".", "").replace(",", ".")
            a, b = s2.split(".", 1)
            add_fixed_from_string(a, b, ".", ["thousands separators removed; comma treated as decimal point"])
        return _dedupe_candidates(out)

    idx = seps[0]
    sep = s[idx]
    a, b = s[:idx], s[idx + 1:]
    if not a or not b:
        return _dedupe_candidates(out)
    if sep == "," and len(b) == 3 and len(a) <= 3 and k >= 2:
        # 1,529：千分位 1529 与小数 1.529 都讲得通 → 不投票，交给其他变体
        return _dedupe_candidates(out)
    add_fixed_from_string(a, b, sep, [])
    return _dedupe_candidates(out)


def _token_candidates(tok: Dict[str, Any], profile_name: str) -> List[Dict[str, Any]]:
    cands = _num_candidates(tok.get("num") or "", profile_name)
    if tok.get("confusable"):
        for cand in cands:
            flag = "confusable glyphs normalized (O/0, l/1, S/5)"
            if flag not in cand["flags"]:
                cand["flags"].append(flag)
    return cands


# ---------------------------------------------------------------------------
# 投票与置信度
# ---------------------------------------------------------------------------
def _fmt_num(value: Any) -> str:
    if value is None:
        return "None"
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    if not math.isfinite(v):
        return str(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return s


def _vote_candidates(
    by_source: Mapping[str, Sequence[Tuple[Dict[str, Any], float]]]
) -> Dict[float, Dict[str, Any]]:
    """按 source（OCR 变体）去重投票；同一 source 给出多个不同候选时平分票权。"""
    votes: Dict[float, Dict[str, Any]] = {}
    for source, items in by_source.items():
        best: Dict[float, Tuple[Dict[str, Any], float]] = {}
        for cand, sc in items:
            v = float(cand["value"])
            prev = best.get(v)
            if prev is None or (cand["rank"], -sc) < (prev[0]["rank"], -prev[1]):
                best[v] = (cand, float(sc))
        m = len(best)
        if m == 0:
            continue
        weight = 1.0 / m
        for v, (cand, sc) in best.items():
            rec = votes.setdefault(v, {
                "support": 0.0, "score": 0.0, "ranks": [], "kinds": [],
                "flags": [], "sources": [],
            })
            rec["support"] += weight
            rec["score"] += weight * sc
            rec["ranks"].append((weight, int(cand["rank"])))
            rec["kinds"].append(cand["kind"])
            for flag in cand.get("flags", []):
                if flag not in rec["flags"]:
                    rec["flags"].append(flag)
            rec["sources"].append(source)
    return votes


def _decide(votes: Mapping[float, Dict[str, Any]], n_sources_total: int) -> Dict[str, Any]:
    """根据票数得出 (value, confidence)。平票 → None。"""
    if not votes:
        return {
            "value": None, "confidence": None, "support": 0.0, "runner_up": None,
            "runner_support": 0.0, "clean": False, "mean_rank": None, "kinds": [],
            "winner_flags": [], "reason": "no numeric candidate", "votes": {},
        }
    ordered = sorted(votes.items(), key=lambda kv: (-kv[1]["support"], -kv[1]["score"]))
    v1, r1 = ordered[0]
    v2, r2 = (ordered[1] if len(ordered) > 1 else (None, None))
    sup1 = float(r1["support"])
    sup2 = float(r2["support"]) if r2 is not None else 0.0
    if r2 is not None and abs(sup1 - sup2) < 1e-6:
        return {
            "value": None, "confidence": "low", "support": sup1, "runner_up": v2,
            "runner_support": sup2, "clean": False, "mean_rank": None,
            "kinds": sorted(set(r1["kinds"] + r2["kinds"])),
            "winner_flags": sorted(set(r1["flags"] + r2["flags"])),
            "reason": "ambiguous: tied OCR votes (%s vs %s)" % (_fmt_num(v1), _fmt_num(v2)),
            "votes": dict(votes),
        }
    total_w = sum(w for w, _ in r1["ranks"]) or 1.0
    mean_rank = sum(w * rank for w, rank in r1["ranks"]) / total_w
    clean = mean_rank < 1.5
    high_threshold = max(3.0, 0.4 * max(1, n_sources_total))
    if sup1 >= high_threshold and sup1 >= 2.0 * sup2 - 1e-9 and clean:
        confidence = "high"
    elif sup1 >= 2.0 and sup1 > sup2 + 1e-9:
        confidence = "medium"
    elif sup1 >= 1.0 and sup2 < 1e-9 and clean and n_sources_total <= 2:
        confidence = "medium"
    else:
        confidence = "low"
    return {
        "value": v1, "confidence": confidence, "support": sup1,
        "runner_up": v2, "runner_support": sup2, "clean": clean,
        "mean_rank": round(mean_rank, 3), "kinds": sorted(set(r1["kinds"])),
        "winner_flags": sorted(set(r1["flags"])), "reason": None, "votes": dict(votes),
    }


_CONF_ORDER = {"low": 0, "medium": 1, "high": 2}


def _cap_confidence(conf: Optional[str], cap: str) -> Optional[str]:
    if conf is None:
        return None
    return conf if _CONF_ORDER.get(conf, 0) <= _CONF_ORDER[cap] else cap


def _decision_evidence(dec: Mapping[str, Any]) -> Dict[str, Any]:
    votes = dec.get("votes") or {}
    vote_map = {
        _fmt_num(v): round(float(rec["support"]), 3)
        for v, rec in sorted(votes.items(), key=lambda kv: -kv[1]["support"])
    }
    return {
        "value": dec.get("value"),
        "confidence": dec.get("confidence"),
        "support": round(float(dec.get("support") or 0.0), 3),
        "runner_up": dec.get("runner_up"),
        "runner_support": round(float(dec.get("runner_support") or 0.0), 3),
        "votes": vote_map,
        "kinds": list(dec.get("kinds") or []),
        "flags": list(dec.get("winner_flags") or []),
        "reason": dec.get("reason"),
    }


def _annotate_decision(
    name: str, dec: Mapping[str, Any], uncertain: List[str], notes: List[str]
) -> None:
    """把决策结果写进 uncertain / notes（保持 UI 可读）。"""
    value = dec.get("value")
    conf = dec.get("confidence")
    if value is None:
        reason = dec.get("reason") or "not recognized"
        uncertain.append("%s: %s" % (name, reason))
        return
    if conf != "high":
        reason = "votes %s" % _fmt_num(dec.get("support"))
        uncertain.append("%s: %s confidence (%s)" % (name, conf or "unknown", reason))
    runner = dec.get("runner_up")
    if runner is not None and float(dec.get("runner_support") or 0.0) > 0.0:
        notes.append(
            "%s: OCR 变体意见不一致，采用 %s（票 %.1f）而非 %s（票 %.1f）"
            % (name, _fmt_num(value), float(dec.get("support") or 0.0),
               _fmt_num(runner), float(dec.get("runner_support") or 0.0))
        )
    for flag in dec.get("winner_flags") or []:
        notes.append("%s: %s" % (name, flag))


def _by_source_from_tokens(
    tokens: Sequence[Dict[str, Any]], profile_name: str
) -> Dict[str, List[Tuple[Dict[str, Any], float]]]:
    by_source: Dict[str, List[Tuple[Dict[str, Any], float]]] = {}
    for tok in tokens:
        if tok.get("kind") != "number" or tok.get("embedded") or tok.get("unit"):
            continue
        cands = _token_candidates(tok, profile_name)
        if not cands:
            continue
        bucket = by_source.setdefault(tok["source"], [])
        for cand in cands:
            bucket.append((cand, tok.get("score", 0.5)))
    return by_source


# ---------------------------------------------------------------------------
# recognize_image: OCR + 视觉行合并
# ---------------------------------------------------------------------------
def _empty_recognize(label: str, variants_run: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "lines": [], "raw_text": "", "variant": label,
        "variants_run": list(variants_run or []), "error": None,
        "elapsed_ms": 0, "roi": None, "image_size": None,
        "variant_texts": {}, "variant_elapsed_ms": {}, "variant_errors": [],
    }


def _box_to_rect(box: Any) -> Optional[Tuple[float, float, float, float]]:
    """把四点框 / [x,y,w,h] 统一成 (x0, y0, x1, y1)；无法解析返回 None。"""
    try:
        arr = [list(p) for p in box]
    except TypeError:
        return None
    if len(arr) == 4 and all(len(p) == 2 for p in arr):
        xs = [float(p[0]) for p in arr]
        ys = [float(p[1]) for p in arr]
        return min(xs), min(ys), max(xs), max(ys)
    return None


def _obs_rect(obs: Mapping[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    """从 observation/line dict 得到 (x0,y0,x1,y1)。"""
    rect = _box_to_rect(obs.get("box")) if obs.get("box") is not None else None
    if rect is not None:
        return rect
    try:
        x = float(obs["x"])
        y = float(obs["y"])
        w = float(obs.get("w", 0.0) or 0.0)
        h = float(obs.get("h", 0.0) or 0.0)
    except (KeyError, TypeError, ValueError):
        return None
    if w > 0 and h > 0:
        # x,y 约定为框中心
        return x - w / 2.0, y - h / 2.0, x + w / 2.0, y + h / 2.0
    return None


def _obs_x_from_fields(obs: Mapping[str, Any]) -> Optional[float]:
    if "x" in obs:
        try:
            return float(obs["x"])
        except (TypeError, ValueError):
            return None
    return None


def _obs_center_from_fields(obs: Mapping[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    """x,y 中心 + w,h；缺失则 None。"""
    try:
        x = float(obs["x"])
        y = float(obs["y"])
    except (KeyError, TypeError, ValueError):
        return None
    try:
        w = float(obs.get("w", 0.0) or 0.0)
        h = float(obs.get("h", 0.0) or 0.0)
    except (TypeError, ValueError):
        w, h = 0.0, 0.0
    return x, y, w, h


def _make_token_key(tokens: List[Dict[str, Any]]) -> Tuple[Any, ...]:
    """视觉行规范文本的选择键。

    是否含可信数字 > 真实值列个数（上限 2：百分比/品质两列优于缺列的读法）>
    最右值 token 的格式清晰度（带小数点/%/SCU 或 ≤4 位整数；5 位以上纯数字
    常是丢了小数点的读法）> 该 token 得分 > 平均 token 得分。
    标签里的数字（如 '80:'、'不每3性' 中的 3）不算真实值列，避免选到坏读法。
    """
    trusted = [
        t for t in tokens
        if t.get("kind") == "number" and not t.get("embedded") and not t.get("adjacent")
        and t.get("score", 0.0) >= 0.35
    ]
    mean_score = sum(t.get("score", 0.0) for t in tokens) / len(tokens) if tokens else 0.0
    if not trusted:
        return (0, 0, 0, 0, 0.0, round(mean_score, 6))
    value = max(trusted, key=lambda t: t.get("x", 0.0))
    value_score = float(value.get("score", 0.0))
    real = [value]
    for t in trusted:
        if t is value:
            continue
        num = t.get("num") or ""
        digits = sum(1 for ch in num if "0" <= ch <= "9")
        if t.get("pct") or t.get("unit") or _has_sep(num) or digits >= 4:
            real.append(t)
    num = value.get("num") or ""
    digits = sum(1 for ch in num if "0" <= ch <= "9")
    clarity = 0
    if value.get("pct") or value.get("unit"):
        clarity = 2
    elif _has_sep(num):
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num) or (num.count(".") + num.count(",")) == 1:
            clarity = 2
    elif digits <= 4:
        clarity = 1
    # 数字位数（上限 4）：偏好更完整的整数读法（4535 优于 453、528 优于 62），
    # 但带格式标记/千分位的读法仍优先（22% 优于 225）。
    return (1, min(len(real), 2), clarity, min(digits, 4),
            round(value_score, 6), round(mean_score, 6))


def _merge_observations(lines_obs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把各变体的文本框按 y 聚成视觉行，输出 lines 结构（含 observations/readings）。"""
    if not lines_obs:
        return []
    heights = [o["h"] for o in lines_obs if o.get("h", 0) > 0]
    med_h = median(heights) if heights else 10.0
    tol = max(1.5, 0.45 * med_h)
    rows: List[Dict[str, Any]] = []
    for obs in sorted(lines_obs, key=lambda o: (o["y"], o["x"])):
        target = None
        for row in rows:
            if abs(obs["y"] - row["y_sum"] / row["count"]) <= tol:
                target = row
                break
        if target is None:
            target = {"y_sum": 0.0, "count": 0, "obs": []}
            rows.append(target)
        target["y_sum"] += obs["y"]
        target["count"] += 1
        target["obs"].append(obs)

    out_lines: List[Dict[str, Any]] = []
    for row in sorted(rows, key=lambda r: r["y_sum"] / max(1, r["count"])):
        obs_list = sorted(row["obs"], key=lambda o: o["x"])
        # 每个 source（变体）在这行的 token 及拼接文本
        per_source: Dict[str, List[Dict[str, Any]]] = {}
        for obs in obs_list:
            per_source.setdefault(obs["variant"], []).append(obs)
        readings: List[Dict[str, Any]] = []
        best_key: Optional[Tuple[Any, ...]] = None
        best_text = ""
        best_score = 0.0
        for source, src_obs in per_source.items():
            parts: List[str] = []
            toks: List[Dict[str, Any]] = []
            for obs in src_obs:
                parts.append(obs["text"])
                x0 = obs["x"] - obs["w"] / 2.0 if obs.get("w", 0) > 0 else 0.0
                toks.extend(_tokenize_observation(
                    obs["text"], x0, obs.get("w", 0.0) or 0.0,
                    obs["y"], obs.get("h", 0.0) or 0.0, obs.get("score", 0.0), source,
                ))
            joined = " ".join(p for p in parts if p).strip()
            key = _make_token_key(toks)
            mean_score = sum(t.get("score", 0.0) for t in toks) / len(toks) if toks else 0.0
            readings.append({
                "variant": source, "text": joined,
                "score": round(float(mean_score), 4), "_key": key,
            })
            if best_key is None or key > best_key:
                best_key = key
                best_text = joined
                best_score = mean_score
        readings.sort(key=lambda r: r["_key"], reverse=True)
        clean_readings = [
            {"variant": r["variant"], "text": r["text"], "score": r["score"]}
            for r in readings
        ]
        xs0 = [o["x"] - o.get("w", 0.0) / 2.0 for o in obs_list]
        xs1 = [o["x"] + o.get("w", 0.0) / 2.0 for o in obs_list]
        ys0 = [o["y"] - o.get("h", 0.0) / 2.0 for o in obs_list]
        ys1 = [o["y"] + o.get("h", 0.0) / 2.0 for o in obs_list]
        x0, x1, y0, y1 = min(xs0), max(xs1), min(ys0), max(ys1)
        box = [
            [round(x0, 2), round(y0, 2)], [round(x1, 2), round(y0, 2)],
            [round(x1, 2), round(y1, 2)], [round(x0, 2), round(y1, 2)],
        ]
        out_lines.append({
            "text": best_text,
            "score": round(float(best_score), 4),
            "box": box,
            "x": round((x0 + x1) / 2.0, 2),
            "y": round((y0 + y1) / 2.0, 2),
            "w": round(x1 - x0, 2),
            "h": round(y1 - y0, 2),
            "variant": next((r["variant"] for r in readings if r["text"] == best_text), readings[0]["variant"]),
            "support": len(per_source),
            "variants": sorted(per_source.keys()),
            "readings": clean_readings,
            "observations": [
                {
                    "text": o["text"], "score": round(float(o.get("score", 0.0)), 4),
                    "variant": o["variant"],
                    "box": o.get("box"), "x": round(o["x"], 2), "y": round(o["y"], 2),
                    "w": round(o.get("w", 0.0), 2), "h": round(o.get("h", 0.0), 2),
                }
                for o in obs_list
            ],
        })
    return out_lines


def recognize_image(
    path_or_pil: Any,
    roi: Optional[Sequence[float]] = None,
    variants: Any = True,
) -> Dict[str, Any]:
    """对截图/ PIL Image 做 OCR，返回合并后的 lines / raw_text。

    参数
    ----
    path_or_pil : str | os.PathLike | PIL.Image.Image
        图片路径（支持中文路径，内部用 PIL 读取）或已打开的 PIL Image。
    roi : (x0, y0, x1, y1) | None
        原图像素坐标的面板区域；传 ROI 可大幅提速并显著提高小字准确率。
    variants : True | False | 变体名序列
        True 用默认 7 变体（可被 SC_OCR_VARIANTS 覆盖）；False 只用原图 raw；
        也可传 ["raw", "gray2_clahe"] 等子集。

    返回
    ----
    dict::

        {
          "lines": [{
              "text": 该视觉行的规范文本, "score": 平均 token 得分, "box": 四点框,
              "x","y","w","h": 原图像素坐标（x/y 为中心）, "variant": 规范文本来源,
              "support": 贡献变体数, "variants": [...],
              "readings": [{"variant","text","score"}...],     # 各变体的整行读法
              "observations": [{"text","score","variant","box","x","y","w","h"}...],
          }...],
          "raw_text": 每行规范文本以换行连接,
          "variant": "all" | "raw" | "raw,gray2_clahe",
          "variants_run": [...], "error": None 或错误文本, "elapsed_ms": int,
          "roi": [x0,y0,x1,y1] | None, "image_size": [w,h],
          "variant_texts": {变体: 该变体原始文本}, "variant_elapsed_ms": {变体: ms},
          "variant_errors": [...],
        }

    lines 是"视觉行"（同一 y 的 pct/名称/品质等文本框合并），observations 保留
    每个原始文本框；parse_scan 会使用这些原始框做几何解析。依赖缺失时返回
    error 非空、lines=[] 的结构，不抛异常。
    """
    started = time.perf_counter()
    label = "all" if variants is True else ("raw" if variants is False else str(variants))
    result = _empty_recognize(label)
    try:
        rt = _load_runtime()
        np, cv2, PILImage = rt["np"], rt["cv2"], rt["PILImage"]
        variant_names = _resolve_variants(variants)
        result["variants_run"] = list(variant_names)
        result["variant"] = "all" if variants is True else ",".join(variant_names)
        result["variant"] = ",".join(variant_names) if variant_names else "raw"

        # ---- 读图（PIL；不用 cv2.imread，规避中文路径问题） ----
        if isinstance(path_or_pil, (str, bytes, os.PathLike)):
            with PILImage.open(os.fspath(path_or_pil)) as im:
                im.load()
                pil_rgb = im.convert("RGB")
                rgb = np.asarray(pil_rgb)
        elif isinstance(path_or_pil, PILImage.Image):
            rgb = np.asarray(path_or_pil.convert("RGB"))
        else:
            raise TypeError(
                "path_or_pil 必须是图片路径或 PIL.Image.Image，实际为 %s"
                % type(path_or_pil).__name__
            )
        if getattr(rgb, "ndim", 0) != 3 or rgb.shape[2] < 3:
            raise ValueError("图片不是 3 通道 RGB")
        bgr = cv2.cvtColor(np.ascontiguousarray(rgb[:, :, :3]), cv2.COLOR_RGB2BGR)
        img_h, img_w = int(bgr.shape[0]), int(bgr.shape[1])
        result["image_size"] = [img_w, img_h]

        # ---- ROI ----
        x0, y0, x1, y1 = 0, 0, img_w, img_h
        if roi is not None:
            try:
                rv = [float(v) for v in roi]
            except (TypeError, ValueError) as exc:
                raise ValueError("roi 必须是 (x0, y0, x1, y1) 四个数字") from exc
            if len(rv) != 4:
                raise ValueError("roi 必须是 (x0, y0, x1, y1) 四个数字")
            x0 = max(0, min(img_w, int(round(rv[0]))))
            y0 = max(0, min(img_h, int(round(rv[1]))))
            x1 = max(0, min(img_w, int(round(rv[2]))))
            y1 = max(0, min(img_h, int(round(rv[3]))))
            if x1 <= x0 or y1 <= y0:
                raise ValueError("roi 裁剪区域为空（请检查坐标顺序/范围）")
        result["roi"] = [x0, y0, x1, y1] if roi is not None else None
        crop = bgr[y0:y1, x0:x1]
        if crop.size == 0:
            raise ValueError("ROI 裁剪结果为空")

        engine = _get_engine("det")
        max_side = _max_side()
        text_score_floor = _text_score()
        observations: List[Dict[str, Any]] = []
        variant_texts: Dict[str, str] = {}
        variant_elapsed: Dict[str, int] = {}
        variant_errors: List[str] = []
        for name in variant_names:
            t_var = time.perf_counter()
            try:
                v_img, scale = _build_variant(crop, name, rt, max_side)
                with _RUNTIME_LOCK:
                    out, _elapse = engine(
                        v_img, text_score=max(0.0, text_score_floor),
                        box_thresh=_BOX_THRESH, unclip_ratio=_UNCLIP_RATIO,
                    )
                texts: List[str] = []
                if out:
                    for box, raw_text, raw_score in out:
                        text = _clean_text(raw_text)
                        try:
                            score = float(raw_score)
                        except (TypeError, ValueError):
                            score = 0.0
                        if not text or not any(ch.isalnum() or _CJK_RE.match(ch) for ch in text):
                            continue
                        rect = _box_to_rect(box)
                        if rect is None:
                            continue
                        bx0, by0, bx1, by1 = rect
                        # 变体图坐标 → 原图坐标
                        ox0 = x0 + bx0 / scale
                        oy0 = y0 + by0 / scale
                        ox1 = x0 + bx1 / scale
                        oy1 = y0 + by1 / scale
                        ox0, ox1 = max(float(x0), min(float(x1), ox0)), max(float(x0), min(float(x1), ox1))
                        oy0, oy1 = max(float(y0), min(float(y1), oy0)), max(float(y0), min(float(y1), oy1))
                        if ox1 <= ox0 or oy1 <= oy0:
                            continue
                        obs_box = [
                            [round(ox0, 2), round(oy0, 2)], [round(ox1, 2), round(oy0, 2)],
                            [round(ox1, 2), round(oy1, 2)], [round(ox0, 2), round(oy1, 2)],
                        ]
                        observations.append({
                            "text": text, "score": round(score, 4), "variant": name,
                            "box": obs_box,
                            "x": (ox0 + ox1) / 2.0, "y": (oy0 + oy1) / 2.0,
                            "w": ox1 - ox0, "h": oy1 - oy0,
                        })
                        texts.append(text)
                variant_texts[name] = "\n".join(texts)
            except Exception as exc:  # 单个变体失败不影响其他变体
                variant_errors.append("%s: %s: %s" % (name, type(exc).__name__, exc))
            finally:
                variant_elapsed[name] = int(round((time.perf_counter() - t_var) * 1000))

        merged = _merge_observations(observations)
        result["lines"] = merged
        result["raw_text"] = "\n".join(line["text"] for line in merged)
        result["variant_texts"] = variant_texts
        result["variant_elapsed_ms"] = variant_elapsed
        result["variant_errors"] = variant_errors
        if variant_errors and len(variant_errors) >= len(variant_names) and not merged:
            result["error"] = "所有 OCR 变体均失败: " + "; ".join(variant_errors)
    except Exception as exc:  # noqa: BLE001 —— 优雅降级
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
        result["lines"] = []
        result["raw_text"] = ""
    result["elapsed_ms"] = int(round((time.perf_counter() - started) * 1000))
    return result


# ---------------------------------------------------------------------------
# parse_scan: 输入归一化
# ---------------------------------------------------------------------------
def _parse_geometry_or_text(lines_obj: Any) -> Dict[str, Any]:
    """把 dict / lines / raw_text / 原生 RapidOCR 三元组统一成中间结构。"""
    # 返回 {"mode": "geometry"|"text"|"empty", "obs": [...], "rows": [...], "raw_text": str, "error": str|None}
    out: Dict[str, Any] = {"mode": "empty", "obs": [], "rows": [], "raw_text": "", "error": None}
    if lines_obj is None:
        return out
    if isinstance(lines_obj, bytes):
        lines_obj = lines_obj.decode("utf-8", errors="replace")
    if isinstance(lines_obj, str):
        out["raw_text"] = lines_obj
        out["rows"] = [{"text": ln, "score": 0.5, "source": "raw_text"} for ln in lines_obj.splitlines() if _clean_text(ln)]
        out["mode"] = "text" if out["rows"] else "empty"
        return out

    raw_text = ""
    raw_lines: List[Any] = []
    own_result = False
    if isinstance(lines_obj, Mapping):
        raw_text = str(lines_obj.get("raw_text") or "")
        own_result = ("variant_texts" in lines_obj) or ("variants_run" in lines_obj)
        if lines_obj.get("error"):
            out["error"] = str(lines_obj.get("error"))
            out["raw_text"] = raw_text
            return out
        lines = lines_obj.get("lines")
        if lines is None:
            # 允许直接传单行 dict？按空处理
            return out
        raw_lines = list(lines) if not isinstance(lines, (str, bytes)) else [lines]
    elif isinstance(lines_obj, (list, tuple)):
        raw_lines = list(lines_obj)
    else:
        out["error"] = "不支持的输入类型: %s" % type(lines_obj).__name__
        return out

    # 展开 lines → observations（若带 observations，用其中保留的原始文本框）
    line_rows: List[Dict[str, Any]] = []
    obs_list: List[Dict[str, Any]] = []
    raw_line_texts: List[str] = []
    for idx, line in enumerate(raw_lines):
        if line is None:
            continue
        if isinstance(line, str):
            text = _clean_text(line)
            if text:
                raw_line_texts.append(text)
                line_rows.append({"text": text, "score": 0.5, "source": "lines"})
            continue
        if isinstance(line, (list, tuple)) and len(line) == 3:
            # RapidOCR 原生 [box, text, score]
            line = {"box": line[0], "text": line[1], "score": line[2]}
        if not isinstance(line, Mapping):
            continue
        text = _clean_text(line.get("text", ""))
        if text:
            raw_line_texts.append(text)
        variant = line.get("variant", line.get("source"))
        line_score = line.get("score", 0.5)
        try:
            line_score = float(line_score)
        except (TypeError, ValueError):
            line_score = 0.5
        nested = line.get("observations")
        if isinstance(nested, (list, tuple)) and nested:
            for j, ob in enumerate(nested):
                if not isinstance(ob, Mapping):
                    continue
                otext = _clean_text(ob.get("text", ""))
                if not otext:
                    continue
                try:
                    oscore = float(ob.get("score", line_score))
                except (TypeError, ValueError):
                    oscore = line_score
                rec = _normalize_obs(ob, otext, oscore, ob.get("variant", line.get("variant", variant)) or "lines")
                if rec is not None:
                    obs_list.append(rec)
            if not isinstance(line.get("observations"), (list, tuple)) or not line.get("observations"):
                line_rows.append({"text": text, "score": line_score, "source": str(variant or "lines")})
        else:
            if not text:
                continue
            rec = _normalize_obs(line, text, line_score, line.get("variant", line.get("source")) or "lines")
            if rec is not None:
                obs_list.append(rec)
            line_rows.append({"text": text, "score": line_score, "source": str(line.get("variant", line.get("source")) or "lines")})

    if not obs_list and not line_rows:
        out["raw_text"] = raw_text or "\n".join(raw_line_texts)
        return out
    out["raw_text"] = raw_text or "\n".join(raw_line_texts)

    # 判断几何模式：绝大多数 observation 有框，且平均 token 数 ≤1.5（token 级文本框）。
    geom_ok = bool(obs_list) and all(o.get("geom") for o in obs_list)
    if geom_ok:
        token_count = 0
        for o in obs_list:
            x0, y0, x1, y1 = o["geom"]
            token_count += len(_tokenize_observation(
                o["text"], x0, x1 - x0, (y0 + y1) / 2.0, y1 - y0, o["score"], o["source"]
            ))
        avg_tokens = token_count / float(max(1, len(obs_list)))
        if avg_tokens <= 1.55 or own_result:
            out["mode"] = "geometry"
            out["obs"] = obs_list
            return out

    # 文本模式：每个输入行当一条视觉行（保留给定顺序；若有 y 则按 y 排序）
    rows = line_rows
    if rows and all(isinstance(r.get("_y", None), (int, float)) for r in rows):
        rows = sorted(rows, key=lambda r: r["_y"])
    # 没有显式 variant 的行合并为一个 source，避免把同一输入的多行误当多个"变体"
    normalized_rows: List[Dict[str, Any]] = []
    for idx, r in enumerate(rows):
        normalized_rows.append({
            "text": r["text"], "score": float(r.get("score", 0.5)),
            "source": str(r.get("source") or "lines"), "_y": r.get("_y", idx),
        })
    if not normalized_rows and raw_line_texts:
        normalized_rows = [{"text": t, "score": 0.5, "source": "lines", "_y": i} for i, t in enumerate(raw_line_texts)]
    out["rows"] = normalized_rows
    out["mode"] = "text" if normalized_rows else "empty"
    return out


def _normalize_obs(ob: Mapping[str, Any], text: str, score: float, source: Any) -> Optional[Dict[str, Any]]:
    """尝试解析 observation 的几何；x,y,w,h 优先，box 次之。无几何时返回 None。"""
    src = str(source) if source is not None and str(source) != "" else "unknown"
    center = _obs_center_from_fields(ob)
    rect = None
    if center is not None and center[2] > 0 and center[3] > 0:
        cx, cy, w, h = center
        rect = (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)
    else:
        rect = _box_to_rect(ob.get("box")) if ob.get("box") is not None else None
        if rect is None:
            return None
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        cx, cy = (rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0
    if not (w > 0 and h > 0):
        return None
    return {
        "text": text, "score": float(score), "source": src,
        "geom": rect, "cx": cx, "cy": cy, "w": w, "h": h,
    }


# ---------------------------------------------------------------------------
# parse_scan: 行聚类 / 字段角色 / 组合解析
# ---------------------------------------------------------------------------
def _cluster_rows_by_y(tokens: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """把 token 按 y 聚成视觉行（容差 = 0.45 × 中位字高）。"""
    if not tokens:
        return []
    heights = [t["h"] for t in tokens if t.get("h", 0.0) > 0]
    med_h = median(heights) if heights else 10.0
    tol = max(1.5, 0.45 * med_h)
    rows: List[Dict[str, Any]] = []
    for tok in sorted(tokens, key=lambda t: (t["y"], t["x"])):
        target = None
        for row in rows:
            if abs(tok["y"] - row["y_sum"] / row["count"]) <= tol:
                target = row
                break
        if target is None:
            target = {"y_sum": 0.0, "count": 0, "tokens": [], "y": tok["y"]}
            rows.append(target)
        target["y_sum"] += tok["y"]
        target["count"] += 1
        target["tokens"].append(tok)
        target["y"] = target["y_sum"] / target["count"]
    for row in rows:
        row["tokens"].sort(key=lambda t: t["x"])
        hs = [t["h"] for t in row["tokens"] if t.get("h", 0.0) > 0]
        row["h"] = median(hs) if hs else med_h
    rows.sort(key=lambda r: r["y"])
    return rows


def _is_clean_num(tok: Mapping[str, Any]) -> bool:
    return tok.get("kind") == "number" and not tok.get("embedded") and not tok.get("unit")


def _is_num_token(tok: Mapping[str, Any]) -> bool:
    """数字 token（不排除自带 SCU 单位的，如 1529SCU）。"""
    return tok.get("kind") == "number" and not tok.get("embedded")


def _has_sep(num: Optional[str]) -> bool:
    return bool(num) and ("." in num or "," in num)


def _has_decimal_sep(num: Optional[str]) -> bool:
    """是否有小数分隔符；纯千分位（4,535 / 4.535 / 1,234,567）不算。"""
    if not _has_sep(num):
        return False
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num or ""):
        return False
    return True


def _row_med_h(rows: Sequence[Mapping[str, Any]]) -> float:
    hs = [float(r.get("h", 10.0)) for r in rows if r.get("h", 0.0) > 0]
    return median(hs) if hs else 10.0


def _find_anchor_geometry(rows: List[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """找 '组成 … SCU' 锚点行；找不到单位时尝试用下方的 % 行反推。"""
    candidates = []
    for ri, row in enumerate(rows):
        toks = row["tokens"]
        cand_toks: List[Dict[str, Any]] = []
        with_unit = [t for t in toks if _is_num_token(t) and t.get("unit")]
        unit_only = [t for t in toks if t.get("kind") == "unit"]
        if not with_unit and not unit_only:
            continue
        cand_toks.extend(with_unit)
        if unit_only:
            ux = min(t["x"] for t in unit_only)
            for t in toks:
                if _is_clean_num(t) and not t.get("pct") and t["x"] < ux + 1e-6 and t not in cand_toks:
                    cand_toks.append(t)
        if not cand_toks:
            continue
        # 只看该候选锚点附近的横向窗口，避免全屏时把左侧聊天区的百分比算进来
        cx_guess = median(t["x"] for t in cand_toks)
        win_left = cx_guess - 16.0 * row["h"]
        win_right = cx_guess + max(3.2 * row["h"], 20.0)
        comp_below = 0
        for r2 in rows:
            if r2["y"] > row["y"] + 0.5 * max(row["h"], r2["h"]):
                if any(
                    _is_clean_num(t) and t.get("pct") and (win_left <= t["x"] <= win_right)
                    for t in r2["tokens"]
                ):
                    comp_below += 1
        candidates.append({
            "row": row, "index": ri, "tokens": cand_toks, "comp_below": comp_below,
            "support": len(set(t["source"] for t in cand_toks)),
            "score": sum(t.get("score", 0.0) for t in cand_toks),
        })
    if candidates:
        best = max(candidates, key=lambda c: (c["comp_below"], c["support"], c["score"]))
        return best["row"], {
            "tokens": best["tokens"], "inferred": False,
            "note": None, "comp_rows_below": best["comp_below"],
        }

    # 回退：没有 SCU 单位/标签时，用百分比组成行反推锚点行
    pct_rows = [
        r for r in rows
        if any(_is_clean_num(t) and t.get("pct") for t in r["tokens"])
    ]
    if len(pct_rows) >= 2:
        first_y = min(r["y"] for r in pct_rows)
        cand_rows = []
        for r in rows:
            if r["y"] >= first_y - 0.5 * r["h"]:
                continue
            if any(t.get("unit") for t in r["tokens"]):
                continue
            toks = [t for t in r["tokens"] if _is_clean_num(t) and not t.get("pct") and _has_decimal_sep(t.get("num"))]
            if toks:
                cand_rows.append((r, toks))
        if cand_rows:
            r, toks = max(cand_rows, key=lambda x: x[0]["y"])
            return r, {
                "tokens": toks, "inferred": True,
                "note": "SCU 单位/标签未被识别，锚点行由下方百分比组成行反推",
                "comp_rows_below": len(pct_rows),
            }
    return None, None


def _find_anchor_text(rows: List[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[int]]:
    """文本模式找锚点行。返回 (row, info, row_index)。"""
    candidates = []
    for ri, row in enumerate(rows):
        toks = row["tokens"]
        with_unit = [t for t in toks if _is_num_token(t) and t.get("unit")]
        unit_only = [t for t in toks if t.get("kind") == "unit"]
        if not with_unit and not unit_only:
            continue
        cand = None
        if with_unit:
            cand = max(with_unit, key=lambda t: t["x"])
        elif unit_only:
            ux = min(t["x"] for t in unit_only)
            left = [t for t in toks if _is_clean_num(t) and not t.get("pct") and t["x"] < ux + 1e-6]
            if left:
                cand = max(left, key=lambda t: t["x"])
        if cand is None:
            continue
        comp_below = 0
        for r2 in rows:
            if r2["y"] > row["y"] + 0.5 * max(row["h"], r2["h"]):
                if any(_is_clean_num(t) and t.get("pct") for t in r2["tokens"]):
                    comp_below += 1
        candidates.append({
            "row": row, "index": ri, "tokens": [cand], "comp_below": comp_below,
            "support": 1, "score": cand.get("score", 0.0),
        })
    if candidates:
        best = max(candidates, key=lambda c: (c["comp_below"], c["score"]))
        return best["row"], {"tokens": best["tokens"], "inferred": False, "note": None,
                             "comp_rows_below": best["comp_below"]}, best["index"]

    pct_rows = [r for r in rows if any(_is_clean_num(t) and t.get("pct") for t in r["tokens"])]
    if len(pct_rows) >= 2:
        first_y = min(r["y"] for r in pct_rows)
        cand_rows = []
        for ri, r in enumerate(rows):
            if r["y"] >= first_y - 0.5 * r["h"]:
                continue
            if any(t.get("unit") for t in r["tokens"]):
                continue
            nums = [t for t in r["tokens"] if _is_clean_num(t) and not t.get("pct")]
            if nums:
                cand = max(nums, key=lambda t: t["x"])
                has_sep = 1 if _has_decimal_sep(cand.get("num")) else 0
                cand_rows.append((r, ri, cand, has_sep))
        if cand_rows:
            # 优先带小数点的最近行（SCU 总是两位小数），否则最近的数字行
            with_sep = [c for c in cand_rows if c[3]]
            pool = with_sep or cand_rows
            r, ri, cand, _ = max(pool, key=lambda x: x[0]["y"])
            return r, {"tokens": [cand], "inferred": True,
                       "note": "SCU 单位/标签未被识别，锚点行由下方百分比组成行反推",
                       "comp_rows_below": len(pct_rows)}, ri
    return None, None, None


def _assign_above_anchor(
    num_rows: List[Dict[str, Any]],
    anchor_y: float,
    anchor_h: float,
    value_of_row: Any,
) -> Tuple[Dict[str, Optional[Dict[str, Any]]], Dict[str, str]]:
    """按格式信号 + 行顺序，把锚点上方的数字行分配到 mass/resistance/instability。

    value_of_row(row) → 该行的值 token 列表。
    返回 ({role: row}, {role: "format"|"positional"})。
    """
    # 只保留在锚点上方的行（调用方已过滤）
    rows_sorted = sorted(num_rows, key=lambda r: r["y"])
    row_tokens = {id(r): value_of_row(r) for r in rows_sorted}
    row_pct = {id(r): any(t.get("pct") for t in row_tokens[id(r)]) for r in rows_sorted}
    row_sep = {
        id(r): any((not t.get("pct")) and _has_decimal_sep(t.get("num")) for t in row_tokens[id(r)])
        for r in rows_sorted
    }
    res_row = None
    inst_row = None
    mass_row = None
    how: Dict[str, str] = {}

    # 1) 抗性：带 % 的行（取最靠近锚点的一个）
    pct_rows = [r for r in rows_sorted if row_pct[id(r)]]
    if pct_rows:
        res_row = max(pct_rows, key=lambda r: r["y"])
        how["resistance_pct"] = "format"
    # 2) 不稳定性：带小数点的非 % 行
    sep_rows = [r for r in rows_sorted if row_sep[id(r)]]
    if res_row is not None:
        cand = [r for r in sep_rows if r["y"] > res_row["y"]]
        if cand:
            inst_row = min(cand, key=lambda r: r["y"])
            how["instability"] = "format"
    elif sep_rows:
        inst_row = max(sep_rows, key=lambda r: r["y"])
        how["instability"] = "format"
    # 3) 位置回退 1：有不稳定性行、缺抗性行 → 不稳定性上方最近的整数行（紧邻的才是抗性）
    if res_row is None and inst_row is not None:
        cand = [
            r for r in rows_sorted
            if r["y"] < inst_row["y"] and not row_pct[id(r)] and not row_sep[id(r)]
        ]
        if cand:
            res_row = max(cand, key=lambda r: r["y"])
            how["resistance_pct"] = "positional"
    # 4) 质量：抗性上方最近的整数行
    if mass_row is None and res_row is not None:
        cand = [
            r for r in rows_sorted
            if r["y"] < res_row["y"] and r is not inst_row
            and not row_pct[id(r)] and not row_sep[id(r)]
        ]
        if cand:
            mass_row = max(cand, key=lambda r: r["y"])
            how["mass"] = "format" if pct_rows else "positional"
    # 5) 位置回退 2：有抗性行、缺不稳定性行 → 抗性下方最近的数字行
    if inst_row is None and res_row is not None:
        cand = [r for r in rows_sorted if r["y"] > res_row["y"] and not row_pct[id(r)]]
        if cand:
            inst_row = max(cand, key=lambda r: r["y"])
            how["instability"] = "positional"
    # 6) 全无格式信号：仅当上方有 ≥3 个数字行时，取离锚点最近的 3 行按顺序推断
    if res_row is None and inst_row is None and len(rows_sorted) >= 3:
        nearest_three = rows_sorted[-3:]
        mass_row = nearest_three[0]
        res_row = nearest_three[1]
        inst_row = nearest_three[2]
        how.update({"mass": "positional", "resistance_pct": "positional", "instability": "positional"})
    # 兜底：抗性/不稳定性均未识别但上方恰有 2 个整数行 → 无法区分质量与抗性，保持 None
    return {"mass": mass_row, "resistance_pct": res_row, "instability": inst_row}, how


def _names_from_tokens(tokens: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """把一行里的 CJK 文本 token 按 source 拼成名称候选。"""
    per_source: Dict[str, List[Dict[str, Any]]] = {}
    for tok in tokens:
        if tok.get("kind") == "text" and tok.get("cjk"):
            per_source.setdefault(tok["source"], []).append(tok)
    result: Dict[str, Dict[str, Any]] = {}
    for source, toks in per_source.items():
        toks_sorted = sorted(toks, key=lambda t: t["x"])
        name = "".join(t.get("raw", "") for t in toks_sorted).strip()
        if not name:
            continue
        result[source] = {
            "text": name,
            "score": sum(t.get("score", 0.0) for t in toks_sorted) / len(toks_sorted),
        }
    return result


def _decide_name(
    by_source: Mapping[str, Mapping[str, Any]], n_sources_total: int
) -> Tuple[str, Optional[str], Dict[str, Any]]:
    """名称只在 source 间按精确文本投票；不猜、不补全。"""
    groups: Dict[str, Dict[str, Any]] = {}
    for source, info in by_source.items():
        text = info["text"]
        rec = groups.setdefault(text, {"support": 0.0, "score": 0.0, "sources": []})
        rec["support"] += 1.0
        rec["score"] += float(info.get("score", 0.0))
        rec["sources"].append(source)
    if not groups:
        return "", None, {"value": "", "confidence": None, "reason": "no CJK name token recognized",
                          "votes": {}, "source": []}
    ordered = sorted(groups.items(), key=lambda kv: (-kv[1]["support"], -kv[1]["score"], -len(kv[0])))
    name, r1 = ordered[0]
    runner_name, r2 = (ordered[1] if len(ordered) > 1 else (None, None))
    sup1 = float(r1["support"])
    sup2 = float(r2["support"]) if r2 is not None else 0.0
    high_threshold = max(3.0, 0.5 * max(1, n_sources_total))
    cjk_len = len(_CJK_RE.findall(name))
    if sup1 >= high_threshold and sup1 > sup2 and cjk_len >= 2:
        conf = "high"
    elif sup1 >= 2.0 and sup1 > sup2:
        conf = "medium"
    else:
        conf = "low"
    evidence = {
        "value": name, "confidence": conf, "support": sup1,
        "runner_up": runner_name, "runner_support": sup2,
        "votes": {k: int(round(v["support"])) for k, v in sorted(groups.items(), key=lambda kv: -kv[1]["support"])},
        "sources": list(r1["sources"]),
    }
    return name, conf, evidence


def _build_composition_entry(
    pct_tokens: Sequence[Dict[str, Any]],
    quality_tokens: Sequence[Dict[str, Any]],
    name_by_source: Mapping[str, Mapping[str, Any]],
    n_sources_total: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pct_dec = _decide(_vote_candidates(_by_source_from_tokens(pct_tokens, "composition_pct")), n_sources_total)
    qual_dec = _decide(_vote_candidates(_by_source_from_tokens(quality_tokens, "quality")), n_sources_total)
    name, name_conf, name_ev = _decide_name(name_by_source, n_sources_total)
    pct = float(pct_dec["value"]) if pct_dec["value"] is not None else None
    quality = int(round(qual_dec["value"])) if qual_dec["value"] is not None else None
    entry = {
        "pct": pct,
        "name": name,
        "quality": quality,
        "pct_confidence": pct_dec["confidence"],
        "name_confidence": name_conf,
        "quality_confidence": qual_dec["confidence"],
    }
    evidence = {"pct": pct_dec, "quality": qual_dec, "name": name_ev}
    return entry, evidence


def _finalize_result(
    *,
    decisions: Mapping[str, Dict[str, Any]],
    composition: List[Dict[str, Any]],
    comp_evidence: List[Dict[str, Any]],
    raw_text: str,
    notes: List[str],
    uncertain: List[str],
    anchor_evidence: Dict[str, Any],
    mode: str,
) -> Dict[str, Any]:
    # 字段决策的 uncertain/notes
    for name in ("mass", "resistance_pct", "instability", "composition_scu"):
        _annotate_decision(name, decisions[name], uncertain, notes)
    for i, entry in enumerate(composition):
        pct_name = "composition[%d].pct" % i
        _annotate_decision(pct_name, comp_evidence[i]["pct"], uncertain, notes)
        q_name = "composition[%d].quality" % i
        _annotate_decision(q_name, comp_evidence[i]["quality"], uncertain, notes)
        name = entry["name"]
        name_conf = entry.get("name_confidence")
        if not name:
            uncertain.append("composition[%d].name: not recognized (empty; mineral name not guessed)" % i)
        elif name_conf != "high":
            uncertain.append(
                "composition[%d].name: %s confidence OCR text %r kept as-is (mineral name not guessed)"
                % (i, name_conf or "low", name)
            )

    def out_num(key: str) -> Any:
        value = decisions[key].get("value")
        if value is None:
            return None
        if key == "mass":
            return int(round(float(value)))
        return float(value)

    result: Dict[str, Any] = {
        "mass": out_num("mass"),
        "resistance_pct": out_num("resistance_pct"),
        "instability": out_num("instability"),
        "composition_scu": out_num("composition_scu"),
        "composition": composition,
        "raw_text": raw_text,
        "confidence": {
            "mass": decisions["mass"].get("confidence"),
            "resistance_pct": decisions["resistance_pct"].get("confidence"),
            "instability": decisions["instability"].get("confidence"),
            "composition_scu": decisions["composition_scu"].get("confidence"),
            "composition_pct": [e.get("pct_confidence") for e in composition],
            "composition_name": [e.get("name_confidence") for e in composition],
            "composition_quality": [e.get("quality_confidence") for e in composition],
        },
        "uncertain": uncertain,
        "notes": notes,
        "evidence": {
            "mode": mode,
            "anchor": anchor_evidence,
            "mass": _decision_evidence(decisions["mass"]),
            "resistance_pct": _decision_evidence(decisions["resistance_pct"]),
            "instability": _decision_evidence(decisions["instability"]),
            "composition_scu": _decision_evidence(decisions["composition_scu"]),
            "composition": [
                {
                    "pct": _decision_evidence(ev["pct"]),
                    "quality": _decision_evidence(ev["quality"]),
                    "name": ev["name"],
                }
                for ev in comp_evidence
            ],
        },
    }
    return result


def _empty_parse(raw_text: str = "", error: Optional[str] = None, mode: Optional[str] = None) -> Dict[str, Any]:
    notes = ["no OCR lines or text were provided"] if not (raw_text and raw_text.strip()) else []
    if error:
        notes.insert(0, error)
    uncertain = []
    if not error:
        uncertain = ["mass: not recognized", "resistance_pct: not recognized",
                     "instability: not recognized", "composition_scu: not recognized"]
    return {
        "mass": None, "resistance_pct": None, "instability": None, "composition_scu": None,
        "composition": [],
        "raw_text": raw_text or "",
        "confidence": {
            "mass": None, "resistance_pct": None, "instability": None, "composition_scu": None,
            "composition_pct": [], "composition_name": [], "composition_quality": [],
        },
        "uncertain": uncertain, "notes": notes,
        "evidence": {"mode": mode, "anchor": None},
    }


def _make_empty_decisions() -> Dict[str, Dict[str, Any]]:
    return {
        key: {"value": None, "confidence": None, "support": 0.0, "runner_up": None,
              "runner_support": 0.0, "clean": False, "mean_rank": None, "kinds": [],
              "winner_flags": [], "reason": "field not parsed", "votes": {}}
        for key in ("mass", "resistance_pct", "instability", "composition_scu")
    }


def _parse_geometry(obs_list: List[Dict[str, Any]], raw_text: str) -> Dict[str, Any]:
    notes: List[str] = []
    uncertain: List[str] = []
    decisions = _make_empty_decisions()
    empty_anchor: Dict[str, Any] = {"mode": "boxes", "found": False}
    n_sources = len(set(o["source"] for o in obs_list))

    # token 化
    tokens: List[Dict[str, Any]] = []
    for o in obs_list:
        x0, y0, x1, y1 = o["geom"]
        tokens.extend(_tokenize_observation(
            o["text"], x0, x1 - x0, (y0 + y1) / 2.0, y1 - y0, o["score"], o["source"]
        ))
    if not tokens:
        return _finalize_result(
            decisions=decisions, composition=[], comp_evidence=[], raw_text=raw_text,
            notes=["OCR text contained no tokenizable characters"], uncertain=uncertain,
            anchor_evidence=empty_anchor, mode="boxes",
        )
    rows = _cluster_rows_by_y(tokens)
    med_h = _row_med_h(rows)
    anchor_row, anchor = _find_anchor_geometry(rows)
    if anchor_row is None or anchor is None:
        notes.append("未找到 SCU 锚点行（组成/SCU 单位未被识别，且下方不足两行百分比组成），所有字段保持 None")
        for key in decisions:
            decisions[key]["reason"] = "SCU anchor row not found"
        return _finalize_result(
            decisions=decisions, composition=[], comp_evidence=[], raw_text=raw_text,
            notes=notes, uncertain=uncertain, anchor_evidence=empty_anchor, mode="boxes",
        )
    anchor_tokens = anchor["tokens"]
    cx_val = median(t["x"] for t in anchor_tokens)
    med_h_anchor = median([t["h"] for t in anchor_tokens if t["h"] > 0] or [med_h])
    med_w_anchor = median([t["w"] for t in anchor_tokens if t["w"] > 0] or [med_h_anchor * 2.0])
    tol_col = max(3.2 * med_h_anchor, 0.55 * med_w_anchor, 20.0)
    # 面板横向窗口：左侧到百分比/标签列（约十几倍字高），右侧到值列容差
    window_left = cx_val - 16.0 * med_h_anchor
    window_right = cx_val + tol_col
    if anchor.get("inferred"):
        notes.append(anchor.get("note") or "SCU 锚点行为推断得到")
        uncertain.append("composition_scu: anchor row inferred (SCU label/unit not recognized)")

    # 锚点行的 token 必须来自同一视觉行：取与锚点行 y 接近的 token（anchor["tokens"] 本身已限定）
    scu_by_source: Dict[str, List[Tuple[Dict[str, Any], float]]] = {}
    for tok in anchor_tokens:
        for cand in _token_candidates(tok, "composition_scu"):
            scu_by_source.setdefault(tok["source"], []).append((cand, tok.get("score", 0.5)))
    decisions["composition_scu"] = _decide(_vote_candidates(scu_by_source), n_sources)
    if anchor.get("inferred"):
        decisions["composition_scu"]["confidence"] = _cap_confidence(decisions["composition_scu"]["confidence"], "low")

    # ---- 锚点上方：质量 / 抗性 / 不稳定性 ----
    above_rows = [r for r in rows if r["y"] < anchor_row["y"] - 0.55 * max(anchor_row["h"], r["h"])]

    def value_tokens(row: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            t for t in row["tokens"]
            if _is_clean_num(t) and not t.get("unit") and abs(t["x"] - cx_val) <= tol_col
        ]

    num_rows = [r for r in above_rows if value_tokens(r)]
    role_rows, how = _assign_above_anchor(num_rows, anchor_row["y"], anchor_row["h"], value_tokens)
    value_toks_by_row = {id(r): value_tokens(r) for r in num_rows}
    profiles = {"mass": "mass", "resistance_pct": "resistance", "instability": "instability"}
    for role in ("mass", "resistance_pct", "instability"):
        row = role_rows.get(role)
        if row is None:
            decisions[role] = {
                "value": None, "confidence": None, "support": 0.0, "runner_up": None,
                "runner_support": 0.0, "clean": False, "mean_rank": None, "kinds": [],
                "winner_flags": [], "reason": "row for field not found", "votes": {},
            }
            continue
        row_toks = value_toks_by_row.get(id(row), [])
        if role == "mass":
            use = [t for t in row_toks if not t.get("pct")]
        elif role == "instability":
            use = [t for t in row_toks if not t.get("pct")]
        else:
            use = list(row_toks)
        dec = _decide(_vote_candidates(_by_source_from_tokens(use, profiles[role])), n_sources)
        dec["row_y"] = row["y"]
        dec["how"] = how.get(role, "format")
        decisions[role] = dec
        if how.get(role) == "positional":
            notes.append("%s: 缺少格式信号，按行位置关系推断（请复核）" % role)
        if role == "resistance_pct" and not any(t.get("pct") for t in row_toks):
            notes.append("resistance_pct: 未识别到 '%%' 符号，按百分比格式与行位置解析")
            dec["confidence"] = _cap_confidence(dec.get("confidence"), "medium")
        if role == "instability" and not any((not t.get("pct")) and _has_decimal_sep(t.get("num")) for t in row_toks):
            notes.append("instability: 未识别到小数点，按两位小数格式推断")

    if anchor.get("inferred"):
        for role in ("mass", "resistance_pct", "instability"):
            decisions[role]["confidence"] = _cap_confidence(decisions[role].get("confidence"), "medium")

    anchor_evidence = {
        "mode": "boxes", "found": True, "y": round(anchor_row["y"], 2),
        "inferred": bool(anchor.get("inferred")),
        "value_column_x": round(cx_val, 2), "column_tolerance_px": round(tol_col, 2),
        "window_left_px": round(window_left, 2),
        "scu_tokens": len(anchor_tokens), "comp_rows_below": anchor.get("comp_rows_below"),
        "note": anchor.get("note"),
    }

    # ---- 锚点下方：组成百分比 / 矿物名 / 品质 ----
    below_rows = [r for r in rows if r["y"] > anchor_row["y"] + 0.55 * max(anchor_row["h"], r["h"])]
    below_tokens = [t for r in below_rows for t in r["tokens"]]
    left_nums = [
        t for t in below_tokens
        if _is_clean_num(t) and not t.get("unit")
        and window_left <= t["x"] < cx_val - tol_col
    ]
    cx_pct: Optional[float] = None
    if left_nums:
        pct_flagged = [t for t in left_nums if t.get("pct")]
        cx_pct = median(t["x"] for t in (pct_flagged or left_nums))
    tol_pct = max(3.2 * med_h, 0.4 * abs(cx_val - cx_pct)) if cx_pct is not None else tol_col

    composition: List[Dict[str, Any]] = []
    comp_ev: List[Dict[str, Any]] = []
    for row in below_rows:
        pct_toks: List[Dict[str, Any]] = []
        qual_toks: List[Dict[str, Any]] = []
        name_toks: List[Dict[str, Any]] = []
        for t in row["tokens"]:
            if not (window_left <= t["x"] <= window_right):
                continue
            if _is_clean_num(t) and not t.get("unit"):
                if cx_pct is not None:
                    dp = abs(t["x"] - cx_pct)
                    dq = abs(t["x"] - cx_val)
                    if t.get("pct"):
                        # 带 % 的 token 强烈指示百分比列（允许一定横向漂移）
                        if dp <= max(tol_pct * 2.0, tol_col, 20.0):
                            pct_toks.append(t)
                        continue
                    if dp <= tol_pct and dp < dq:
                        pct_toks.append(t)
                    elif dq <= tol_col and dq <= dp:
                        qual_toks.append(t)
                else:
                    if t.get("pct"):
                        pct_toks.append(t)
                    elif abs(t["x"] - cx_val) <= tol_col:
                        qual_toks.append(t)
            elif t.get("kind") == "text" and t.get("cjk"):
                if cx_pct is not None:
                    if t["x"] > cx_pct + 0.5 * tol_pct and t["x"] < cx_val + tol_col:
                        name_toks.append(t)
                elif t["x"] < cx_val - 0.3 * tol_col:
                    name_toks.append(t)
        # 组成条目必须有百分比列 token；只有名称/品质的行视为进度条或其它 HUD 文本，忽略
        if not pct_toks:
            continue
        entry, ev = _build_composition_entry(
            pct_toks, qual_toks, _names_from_tokens(name_toks), n_sources
        )
        composition.append(entry)
        comp_ev.append(ev)

    if not composition:
        notes.append("锚点下方未找到可解析的组成行（百分比/名称/品质）")
    else:
        notes.append("矿物名称未做任何猜测/补全：composition[].name 仅为 OCR 原文（或空串），请人工确认")
    if anchor.get("inferred"):
        for ev in comp_ev:
            for key in ("pct", "quality"):
                ev[key]["confidence"] = _cap_confidence(ev[key].get("confidence"), "medium")
            entry = composition[comp_ev.index(ev)]
            entry["pct_confidence"] = _cap_confidence(entry.get("pct_confidence"), "medium")
            entry["quality_confidence"] = _cap_confidence(entry.get("quality_confidence"), "medium")

    return _finalize_result(
        decisions=decisions, composition=composition, comp_evidence=comp_ev,
        raw_text=raw_text, notes=notes, uncertain=uncertain,
        anchor_evidence=anchor_evidence, mode="boxes",
    )


def _parse_text(rows: List[Dict[str, Any]], raw_text: str) -> Dict[str, Any]:
    """文本模式：每个输入行当作一条视觉行，按行内 token 顺序与行序解析。"""
    notes: List[str] = []
    uncertain: List[str] = []
    decisions = _make_empty_decisions()
    empty_anchor: Dict[str, Any] = {"mode": "text", "found": False}
    n_sources = len(set(r["source"] for r in rows))
    token_rows: List[Dict[str, Any]] = []
    for i, r in enumerate(rows):
        text = _clean_text(r.get("text", ""))
        if not text:
            continue
        y = float(r.get("_y", i)) * 100.0
        synthetic_w = max(10.0, len(text) * 10.0)
        toks = _tokenize_observation(text, 0.0, synthetic_w, y, 10.0, float(r.get("score", 0.5)), str(r.get("source") or "lines"))
        if toks:
            token_rows.append({"y": y, "h": 10.0, "tokens": sorted(toks, key=lambda t: t["x"])})
    if not token_rows:
        return _finalize_result(
            decisions=decisions, composition=[], comp_evidence=[], raw_text=raw_text,
            notes=["OCR text contained no tokenizable characters"], uncertain=uncertain,
            anchor_evidence=empty_anchor, mode="text",
        )
    anchor_row, anchor, anchor_idx = _find_anchor_text(token_rows)
    if anchor_row is None or anchor is None or anchor_idx is None:
        notes.append("未找到 SCU 锚点行（组成/SCU 单位未被识别，且下方不足两行百分比组成），所有字段保持 None")
        for key in decisions:
            decisions[key]["reason"] = "SCU anchor row not found"
        return _finalize_result(
            decisions=decisions, composition=[], comp_evidence=[], raw_text=raw_text,
            notes=notes, uncertain=uncertain, anchor_evidence=empty_anchor, mode="text",
        )
    if anchor.get("inferred"):
        notes.append(anchor.get("note") or "SCU 锚点行为推断得到")
        uncertain.append("composition_scu: anchor row inferred (SCU label/unit not recognized)")

    anchor_tok = anchor["tokens"][0]
    scu_cands = []
    for cand in _token_candidates(anchor_tok, "composition_scu"):
        scu_cands.append((cand, anchor_tok.get("score", 0.5)))
    decisions["composition_scu"] = _decide(_vote_candidates({anchor_tok["source"]: scu_cands}), n_sources)
    if anchor.get("inferred"):
        decisions["composition_scu"]["confidence"] = _cap_confidence(decisions["composition_scu"]["confidence"], "low")

    above_rows = token_rows[:anchor_idx]

    def primary_value(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        cand = [
            t for t in row["tokens"]
            if _is_clean_num(t) and not t.get("unit")
        ]
        return max(cand, key=lambda t: t["x"]) if cand else None

    num_rows: List[Dict[str, Any]] = []
    primary_by_row: Dict[int, Dict[str, Any]] = {}
    for row in above_rows:
        p = primary_value(row)
        if p is not None:
            num_rows.append(row)
            primary_by_row[id(row)] = p
    role_rows, how = _assign_above_anchor(
        num_rows, anchor_row["y"], anchor_row["h"], lambda r: [primary_by_row[id(r)]]
    )
    profiles = {"mass": "mass", "resistance_pct": "resistance", "instability": "instability"}
    for role in ("mass", "resistance_pct", "instability"):
        row = role_rows.get(role)
        if row is None:
            decisions[role] = {
                "value": None, "confidence": None, "support": 0.0, "runner_up": None,
                "runner_support": 0.0, "clean": False, "mean_rank": None, "kinds": [],
                "winner_flags": [], "reason": "row for field not found", "votes": {},
            }
            continue
        tok = primary_by_row[id(row)]
        by_source = {tok["source"]: [(c, tok.get("score", 0.5)) for c in _token_candidates(tok, profiles[role])]}
        dec = _decide(_vote_candidates(by_source), n_sources)
        dec["row_y"] = row["y"]
        dec["how"] = how.get(role, "format")
        decisions[role] = dec
        if how.get(role) == "positional":
            notes.append("%s: 缺少格式信号，按行位置关系推断（请复核）" % role)
        if role == "resistance_pct" and not tok.get("pct"):
            notes.append("resistance_pct: 未识别到 '%' 符号，按百分比格式与行位置解析")
            dec["confidence"] = _cap_confidence(dec.get("confidence"), "medium")
        if role == "instability" and not _has_decimal_sep(tok.get("num")):
            notes.append("instability: 未识别到小数点，按两位小数格式推断")
    if anchor.get("inferred"):
        for role in ("mass", "resistance_pct", "instability"):
            decisions[role]["confidence"] = _cap_confidence(decisions[role].get("confidence"), "medium")

    # ---- 组成行（文本模式：按行内 token 顺序判断列） ----
    composition: List[Dict[str, Any]] = []
    comp_ev: List[Dict[str, Any]] = []
    for row in token_rows[anchor_idx + 1:]:
        nums = [t for t in row["tokens"] if _is_clean_num(t) and not t.get("unit")]
        nums.sort(key=lambda t: t["x"])
        name_toks = [t for t in row["tokens"] if t.get("kind") == "text" and t.get("cjk")]
        pct_toks: List[Dict[str, Any]] = []
        qual_toks: List[Dict[str, Any]] = []
        if len(nums) >= 2:
            flagged = [t for t in nums if t.get("pct")]
            pct_tok = flagged[0] if flagged else nums[0]
            if pct_tok is not nums[0] and nums[0] is not pct_tok and not flagged:
                pct_tok = nums[0]
            pct_toks.append(pct_tok)
            cand_q = nums[-1]
            if cand_q is not pct_tok and not cand_q.get("pct"):
                # 品质必须在百分比 token 右侧
                if cand_q["x"] > pct_tok["x"] + 1e-6:
                    qual_toks.append(cand_q)
            # 若带 % 的 token 不是第一个而第一个数字无 %：第一个数字视为百分比（形如 "13.39 528%" 极罕见）
            if flagged and flagged[0] is not nums[0] and not flagged[0].get("pct"):
                pct_toks = [nums[0]]
        elif len(nums) == 1:
            tok = nums[0]
            if tok.get("pct"):
                pct_toks.append(tok)
            elif _has_sep(tok.get("num")):
                pct_toks.append(tok)
            elif tok.get("num") and len(tok["num"]) >= 4:
                # 形如 13399 / 46415：更像丢了小数点的百分比，而不是品质
                pct_toks.append(tok)
            else:
                qual_toks.append(tok)
        if not pct_toks and not (name_toks and qual_toks):
            continue
        entry, ev = _build_composition_entry(
            pct_toks, qual_toks, _names_from_tokens(name_toks), n_sources
        )
        composition.append(entry)
        comp_ev.append(ev)

    if not composition:
        notes.append("锚点下方未找到可解析的组成行（百分比/名称/品质）")
    else:
        notes.append("矿物名称未做任何猜测/补全：composition[].name 仅为 OCR 原文（或空串），请人工确认")
    if anchor.get("inferred"):
        for i, ev in enumerate(comp_ev):
            for key in ("pct", "quality"):
                ev[key]["confidence"] = _cap_confidence(ev[key].get("confidence"), "medium")
            composition[i]["pct_confidence"] = _cap_confidence(composition[i].get("pct_confidence"), "medium")
            composition[i]["quality_confidence"] = _cap_confidence(composition[i].get("quality_confidence"), "medium")

    anchor_evidence = {
        "mode": "text", "found": True, "inferred": bool(anchor.get("inferred")),
        "row_index": anchor_idx, "scu_token": anchor_tok.get("raw"),
        "comp_rows_below": anchor.get("comp_rows_below"), "note": anchor.get("note"),
    }
    return _finalize_result(
        decisions=decisions, composition=composition, comp_evidence=comp_ev,
        raw_text=raw_text, notes=notes, uncertain=uncertain,
        anchor_evidence=anchor_evidence, mode="text",
    )


def parse_scan(lines: Any) -> Dict[str, Any]:
    """从 OCR 行/文本解析扫描面板字段。

    参数
    ----
    lines : recognize_image 的返回 dict | list[dict] | list[str] | str
        * 推荐：recognize_image(...) 的返回值（自带每个文本框的几何与变体信息）。
        * list[dict]：至少 {"text", "y"}；有 box 或 x/y/w/h 时启用几何模式，
          否则按"每行一条视觉行"的文本模式解析。
        * str：多行文本；每行按视觉行处理（行序即布局），单 source。

    返回
    ----
    dict::

        {
          "mass": int | None,
          "resistance_pct": float | None,
          "instability": float | None,
          "composition_scu": float | None,
          "composition": [{"pct", "name", "quality",
                           "pct_confidence", "name_confidence", "quality_confidence"}...],
          "raw_text": str,
          "confidence": {"mass","resistance_pct","instability","composition_scu": ...,
                         "composition_pct": [...], "composition_name": [...],
                         "composition_quality": [...]},
          "uncertain": [说明字符串...],
          "notes": [说明字符串...],
          "evidence": {"mode","anchor","mass",...},   # 投票详情，便于调试/UI 展示
        }

    解析策略要点
    ------------
    * 以含 SCU 单位的行（锚点）为界：上方最近的行依次是质量/抗性/不稳定性，
      下方是组成行。% 标记、小数点、整数格式与行序共同决定角色。
    * 数字容忍 O/0、l/1、S/5、逗号作小数点、丢小数点（如 1529 SCU → 15.29）、
      丢 %（如 225 → 22）、OCR 尾随噪声（140.281 → 140.28，13399 → 13.39）。
    * 当解释越界或格式先验不足产生多个并列值且投票平票时，字段返回 None，
      原因写入 uncertain；不会凭空编造数值。矿物名称只保留 OCR 原文/空串。
    * 永不抛异常；无法解析时返回字段为 None 的空结构并带 notes。
    """
    try:
        info = _parse_geometry_or_text(lines)
        raw_text = info.get("raw_text") or ""
        if info.get("error"):
            return _empty_parse(raw_text, error=str(info["error"]), mode=info.get("mode"))
        mode = info.get("mode")
        if mode == "geometry":
            result = _parse_geometry(info["obs"], raw_text)
        elif mode == "text":
            result = _parse_text(info["rows"], raw_text)
        else:
            return _empty_parse(raw_text, mode=mode)
        return result
    except Exception as exc:  # noqa: BLE001
        raw = ""
        try:
            if isinstance(lines, str):
                raw = lines
            elif isinstance(lines, Mapping):
                raw = str(lines.get("raw_text") or "")
        except Exception:  # noqa: BLE001
            raw = ""
        return _empty_parse(raw, error="parse_scan failed: %s: %s" % (type(exc).__name__, exc))


def apply_corrections(result: Mapping[str, Any], corrections: Mapping[str, Any]) -> Dict[str, Any]:
    """可选辅助：返回应用了人工校正的新结果 dict（不修改传入对象）。

    corrections 支持的键：
      mass, resistance_pct, instability, composition_scu（数值或 None）；
      composition（完整替换列表，每项 {"pct","name","quality"}）。
    校正后的字段/条目的 confidence 标为 "manual"，并在 manual_corrections 里记录。
    """
    out = copy.deepcopy(dict(result))
    applied: Dict[str, Any] = {}
    numeric_keys = ("mass", "resistance_pct", "instability", "composition_scu")
    for key in numeric_keys:
        if key in corrections:
            value = corrections[key]
            if value is not None:
                try:
                    value = float(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError("%s 必须是数字或 None" % key) from exc
                if key == "mass":
                    value = int(round(value))
            out[key] = value
            applied[key] = value
            if isinstance(out.get("confidence"), dict):
                out["confidence"][key] = "manual" if value is not None else None
    if "composition" in corrections:
        new_comp: List[Dict[str, Any]] = []
        for item in corrections["composition"] or []:
            if not isinstance(item, Mapping):
                raise ValueError("composition 的每项必须是 dict")
            pct = item.get("pct")
            quality = item.get("quality")
            new_comp.append({
                "pct": None if pct is None else float(pct),
                "name": str(item.get("name") or ""),
                "quality": None if quality is None else int(round(float(quality))),
                "pct_confidence": "manual" if pct is not None else None,
                "name_confidence": "manual" if item.get("name") else None,
                "quality_confidence": "manual" if quality is not None else None,
            })
        out["composition"] = new_comp
        applied["composition"] = copy.deepcopy(new_comp)
        if isinstance(out.get("confidence"), dict):
            out["confidence"]["composition_pct"] = [e["pct_confidence"] for e in new_comp]
            out["confidence"]["composition_name"] = [e["name_confidence"] for e in new_comp]
            out["confidence"]["composition_quality"] = [e["quality_confidence"] for e in new_comp]
    if applied:
        out.setdefault("manual_corrections", {}).update(applied)
    return out
