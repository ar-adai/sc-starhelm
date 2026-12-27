# -*- coding: utf-8 -*-
"""星枢 OCR 助手（独立进程）：用 RapidOCR 识别截图（可选 ROI）并输出 UTF-8 JSON。

用法（源码运行）::

    python ocr_worker.py --image 截图.png --out 结果.json [--roi x0,y0,x1,y1] [--variants 0|1]

用法（打包后，无控制台窗口）::

    ocr_worker.exe --image 截图.png --out 结果.json [--roi x0,y0,x1,y1] [--variants 0|1]

约定
----
* ``--out`` 为必填。结果以 UTF-8（无 BOM）JSON 原子写入该文件（先写同目录临时文件再替换），
  父进程轮询到文件出现即可读取；stdout/stderr 不承载结果。
* 退出码：``0`` = 成功（``ok: true``），``1`` = 失败（``ok: false``，错误同时写入 ``--out``）。
  图像/ROI/引擎/基础变体失败均属致命错误；可选增强变体单独失败时只记入 ``warnings`` 与
  ``variants[].error``，并把 ``partial`` 置为 true，基础图结果仍会返回（``ok`` 仍为 true）。
* 坐标：所有 ``lines``、``variants[].lines`` 中的框均换算回“原始图片像素坐标”；上采样变体的
  坐标已除以缩放倍数并加回 ROI 原点。``variants[].raw`` 保留 RapidOCR 原始返回（变体图坐标，
  box 为四点多边形，score 为字符串）。
* 合并：把各变体检测框按轴对齐包围盒的重叠关系聚类（IoU >= 0.35，或包含度 >= 0.75 且中心 y
  接近），同一物理位置只输出一行。主结果取“支持该文本的变体数”最多者，其次取最高 score，
  再其次取靠前的变体；同一位置其它读法保留在 ``alternatives`` 中，供字段解析模块择优。
* 本模块不做任何字段解析，只返回 OCR 文本行。
* 依赖：源码运行时优先使用 ``build/_pydeps_ocr``（用 ``sys.path.insert(0, ...)`` 放在最前，
  避免混入全局不兼容的 cv2/numpy）；打包后（``sys.frozen``）直接使用打包内容。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import traceback
import unicodedata
from pathlib import Path

# 尽量早地记时：worker_total 从本模块开始执行算起（不含解释器/onefile 解包启动时间）。
_T0 = time.perf_counter()

WORKER_VERSION = "1.0.0"

# 退出码（明确约定）
EXIT_OK = 0
EXIT_FAIL = 1

# console=False 冻结后 sys.stdout/sys.stderr 可能为 None；占位流需保持引用。
_STD_STREAMS = []

# 变体定义（--variants 1 时全部运行；顺序即并列时的优先顺序）
_VARIANT_DEFS = (
    {
        "name": "base",
        "scale": 1.0,
        "desc": "原始 ROI 裁剪（BGR），RapidOCR 默认配置",
    },
    {
        "name": "up2",
        "scale": 2.0,
        "desc": "2 倍双三次上采样",
    },
    {
        "name": "gray2_clahe",
        "scale": 2.0,
        "desc": "2 倍上采样 → 灰度 → CLAHE(clipLimit=2.0, tile=8x8) → 转回 BGR",
    },
    {
        "name": "gray2_sharp",
        "scale": 2.0,
        "desc": "2 倍上采样 → 灰度 → 非锐化掩模(amount=1.5, sigma=1.0) → 转回 BGR",
    },
)


class WorkerError(Exception):
    """带阶段标记的致命错误。"""

    def __init__(self, stage: str, exc: BaseException):
        super().__init__(f"{stage}: {type(exc).__name__}: {exc}")
        self.stage = stage
        self.original = exc


class _ArgumentParser(argparse.ArgumentParser):
    """让参数错误抛 ValueError 而不是直接退出，便于仍然写出 ok:false 的 JSON。"""

    def error(self, message):  # noqa: D401
        raise ValueError(f"invalid arguments: {message}")


def _ensure_std_streams() -> None:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
        _STD_STREAMS.append(sys.stdout)
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
        _STD_STREAMS.append(sys.stderr)


def _ms(since: float) -> float:
    return round((time.perf_counter() - since) * 1000.0, 1)


def _peek_out(argv) -> str | None:
    """在正式解析参数前尽量找出 --out，使参数错误也能写入错误 JSON。"""
    for i, arg in enumerate(argv):
        if arg == "--out" and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith("--out="):
            return arg.split("=", 1)[1]
    return None


def _parse_args(argv):
    parser = _ArgumentParser(
        prog="ocr_worker",
        description="RapidOCR 独立 OCR 助手：识别图片（可选 ROI），输出 UTF-8 JSON 到 --out。",
    )
    parser.add_argument("--image", required=True, help="输入图片路径（可含中文）")
    parser.add_argument("--out", required=True, help="输出 JSON 文件路径（UTF-8）")
    parser.add_argument(
        "--roi",
        default=None,
        help="可选 ROI：x0,y0,x1,y1（原图像素坐标，超出图片部分会被裁剪）",
    )
    parser.add_argument(
        "--variants",
        type=int,
        choices=(0, 1),
        default=0,
        help="0=仅基础图（默认，较快）；1=基础图 + 2x/CLAHE/锐化 共 4 个变体",
    )
    return parser.parse_args(argv)


def _load_dependencies():
    """导入 RapidOCR 及其依赖；源码运行时强制从 build/_pydeps_ocr 加载。"""
    if not getattr(sys, "frozen", False):
        deps = Path(__file__).resolve().parent / "build" / "_pydeps_ocr"
        if deps.is_dir():
            deps_str = str(deps)
            # 放到 sys.path 最前，确保不加载系统全局的不兼容 cv2/numpy。
            sys.path[:] = [
                p for p in sys.path
                if os.path.normcase(os.path.abspath(p or os.curdir))
                != os.path.normcase(os.path.abspath(deps_str))
            ]
            sys.path.insert(0, deps_str)

    # 打包后依赖已在包内，这里只做普通导入（失败会给出明确错误）。
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    import rapidocr_onnxruntime
    from rapidocr_onnxruntime import RapidOCR

    try:
        import onnxruntime
        ort_version = onnxruntime.__version__
    except Exception:  # pragma: no cover - 诊断信息，不影响主流程
        ort_version = None

    rapidocr_version = None
    try:
        from importlib.metadata import version as _dist_version
        rapidocr_version = _dist_version("rapidocr_onnxruntime")
    except Exception:
        rapidocr_version = getattr(rapidocr_onnxruntime, "__version__", None)

    info = {
        "name": "rapidocr_onnxruntime",
        "rapidocr_version": rapidocr_version,
        "onnxruntime_version": ort_version,
        "cv2_version": getattr(cv2, "__version__", None),
        "numpy_version": getattr(np, "__version__", None),
        "frozen": bool(getattr(sys, "frozen", False)),
    }
    return np, cv2, Image, ImageOps, RapidOCR, info


def _read_image(path: str, np, Image, ImageOps):
    """用 PIL 打开图片并转成 RGB uint8 数组（不使用 cv2.imread，支持中文路径）。"""
    with Image.open(path) as opened:
        opened.load()
        try:
            im = ImageOps.exif_transpose(opened)
        except Exception:
            im = opened
        if im.mode in ("RGBA", "LA", "PA") or (
            im.mode == "P" and "transparency" in im.info
        ):
            # 透明图合成到白底，避免透明区域变黑影响识别。
            rgba = im.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            im = Image.alpha_composite(background, rgba).convert("RGB")
        elif im.mode != "RGB":
            im = im.convert("RGB")
        width, height = im.size
        rgb = np.asarray(im, dtype=np.uint8)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError(f"unexpected image array shape: {rgb.shape}")
    return rgb, int(width), int(height)


def _resolve_roi(roi_arg, width: int, height: int):
    """解析 ROI 并裁剪到图片范围内，返回 (requested, effective)。"""
    if roi_arg is None:
        return None, [0, 0, width, height]

    parts = [p.strip() for p in str(roi_arg).split(",")]
    if len(parts) != 4:
        raise ValueError(f"--roi must be 'x0,y0,x1,y1', got {roi_arg!r}")
    try:
        x0, y0, x1, y1 = (int(p) for p in parts)
    except ValueError as exc:
        raise ValueError(
            f"--roi values must be integers 'x0,y0,x1,y1', got {roi_arg!r}"
        ) from exc
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"--roi requires x1 > x0 and y1 > y0, got {roi_arg!r}")

    ex0, ey0 = max(0, x0), max(0, y0)
    ex1, ey1 = min(width, x1), min(height, y1)
    if ex1 <= ex0 or ey1 <= ey0:
        raise ValueError(
            f"--roi {roi_arg!r} does not intersect image of size {width}x{height}"
        )
    return [x0, y0, x1, y1], [ex0, ey0, ex1, ey1]


def _upscale(crop, cv2, factor: float):
    return cv2.resize(
        crop, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC
    )


def _make_variant_image(name: str, crop, cv2):
    """生成指定变体的图像（返回图像数组）。"""
    if name == "base":
        return crop
    if name == "up2":
        return _upscale(crop, cv2, 2.0)
    if name == "gray2_clahe":
        upscaled = _upscale(crop, cv2, 2.0)
        gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY)
        enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
        return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
    if name == "gray2_sharp":
        upscaled = _upscale(crop, cv2, 2.0)
        gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (0, 0), 1.0)
        sharpened = cv2.addWeighted(gray, 2.5, blurred, -1.5, 0)
        return cv2.cvtColor(sharpened, cv2.COLOR_GRAY2BGR)
    raise ValueError(f"unknown variant: {name}")


def _merge_key(text: str) -> str:
    """用于跨变体比较的文本键：NFKC 归一 + 去空白 + casefold（显示文本保持原样）。"""
    normalized = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", "", normalized).casefold()


def _normalize_detections(raw, scale: float, origin, variant: str, order: int):
    """把 RapidOCR 原始结果换算到原图坐标，返回内部检测列表。"""
    detections = []
    for item in raw or []:
        try:
            box, text, score = item[0], str(item[1]).strip(), float(item[2])
            points = [
                [
                    round(float(p[0]) / scale + origin[0], 2),
                    round(float(p[1]) / scale + origin[1], 2),
                ]
                for p in box
            ]
        except (TypeError, ValueError, IndexError):
            continue
        if not text or len(points) < 3:
            continue
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
        detections.append(
            {
                "text": text,
                "score": round(score, 4),
                "box": points,
                "x": round(x0, 2),
                "y": round(y0, 2),
                "cx": round(sum(xs) / len(xs), 2),
                "cy": round(sum(ys) / len(ys), 2),
                "variant": variant,
                "_order": order,
                "_key": _merge_key(text),
                "_bbox": (x0, y0, x1, y1),
            }
        )
    return detections


def _boxes_linked(a, b) -> bool:
    """判断两个框是否指向同一物理位置（轴对齐包围盒）。"""
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    inter = (ix1 - ix0) * (iy1 - iy0)
    area_a = max(a[2] - a[0], 0.01) * max(a[3] - a[1], 0.01)
    area_b = max(b[2] - b[0], 0.01) * max(b[3] - b[1], 0.01)
    union = area_a + area_b - inter
    iou = inter / union if union > 0 else 0.0
    if iou >= 0.35:
        return True
    containment = inter / min(area_a, area_b)
    if containment < 0.75:
        return False
    cy_a, cy_b = (a[1] + a[3]) / 2.0, (b[1] + b[3]) / 2.0
    min_height = min(a[3] - a[1], b[3] - b[1])
    return abs(cy_a - cy_b) <= 0.5 * max(min_height, 0.01)


def _public_detection(det: dict) -> dict:
    return {
        "text": det["text"],
        "score": det["score"],
        "box": det["box"],
        "x": det["x"],
        "y": det["y"],
        "cx": det["cx"],
        "cy": det["cy"],
        "variant": det["variant"],
    }


def _merge_variant_detections(detections, variant_order):
    """按物理位置聚类并选出每处的主结果；返回 (lines, clusters_count)。"""
    count = len(detections)
    parent = list(range(count))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    for i in range(count):
        for j in range(i + 1, count):
            if _boxes_linked(detections[i]["_bbox"], detections[j]["_bbox"]):
                union(i, j)

    clusters = {}
    for i, det in enumerate(detections):
        clusters.setdefault(find(i), []).append(det)

    lines = []
    for members in clusters.values():
        candidates = {}
        for det in members:
            cand = candidates.setdefault(
                det["_key"], {"text": det["text"], "dets": []}
            )
            cand["dets"].append(det)

        summaries = []
        for cand in candidates.values():
            best = max(
                cand["dets"],
                key=lambda d: (d["score"], -variant_order[d["variant"]]),
            )
            variants = sorted(
                {d["variant"] for d in cand["dets"]},
                key=lambda name: variant_order[name],
            )
            summaries.append(
                {
                    "text": best["text"],
                    "score": best["score"],
                    "support": len(variants),
                    "variants": variants,
                    "best": best,
                    "first_order": min(d["_order"] for d in cand["dets"]),
                }
            )

        # 主结果：变体共识（support）优先 → 最高置信度 → 靠前的变体。
        summaries.sort(
            key=lambda s: (
                -s["support"],
                -s["score"],
                variant_order[s["best"]["variant"]],
                s["first_order"],
            )
        )
        primary = summaries[0]
        best = primary["best"]
        lines.append(
            {
                "text": primary["text"],
                "score": primary["score"],
                "box": best["box"],
                "x": best["x"],
                "y": best["y"],
                "cx": best["cx"],
                "cy": best["cy"],
                "support": primary["support"],
                "variants": primary["variants"],
                "best_variant": best["variant"],
                "alternatives": [
                    {
                        "text": alt["text"],
                        "score": alt["score"],
                        "support": alt["support"],
                        "variants": alt["variants"],
                    }
                    for alt in summaries[1:]
                ],
            }
        )

    # 阅读顺序：按约 6px 的行带分组，再从左到右。
    lines.sort(key=lambda line: (int(line["cy"] // 6.0), line["x"], line["cy"]))
    return lines, len(clusters)


def _write_json(path_str: str, payload: dict) -> None:
    """UTF-8 JSON 原子写入：同目录临时文件写完后 os.replace。"""
    target = Path(path_str)
    if target.parent and not target.parent.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f"{target.name}.tmp-{os.getpid()}")
    try:
        with open(temp, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
    finally:
        if temp.exists():
            try:
                temp.unlink()
            except OSError:
                pass


def _run(args, payload: dict) -> None:
    """执行 OCR 并填充 payload；致命错误抛 WorkerError。"""
    timings = payload["timings_ms"]

    # 1) 依赖导入（强制从 build/_pydeps_ocr 加载）
    started = time.perf_counter()
    try:
        np, cv2, Image, ImageOps, RapidOCR, engine_info = _load_dependencies()
    except Exception as exc:
        raise WorkerError("import", exc) from exc
    timings["import"] = _ms(started)
    payload["engine"] = engine_info

    # 2) 读取图片（PIL）+ 解析 ROI
    started = time.perf_counter()
    try:
        rgb, width, height = _read_image(args.image, np, Image, ImageOps)
        payload["image_size"] = [width, height]
    except Exception as exc:
        raise WorkerError("image_load", exc) from exc

    try:
        roi_requested, roi = _resolve_roi(args.roi, width, height)
    except Exception as exc:
        raise WorkerError("roi", exc) from exc
    payload["roi_requested"] = roi_requested
    payload["roi"] = roi
    payload["roi_origin"] = [roi[0], roi[1]]
    x0, y0, x1, y1 = roi

    try:
        crop = np.ascontiguousarray(rgb[y0:y1, x0:x1, ::-1])  # RGB → BGR
    except Exception as exc:
        raise WorkerError("image_load", exc) from exc
    timings["image_load"] = _ms(started)

    # 3) 初始化引擎（只初始化一次，所有变体复用）
    started = time.perf_counter()
    try:
        engine = RapidOCR()
    except Exception as exc:
        raise WorkerError("engine_init", exc) from exc
    timings["engine_init"] = _ms(started)

    # 4) 逐变体识别
    payload["variants_enabled"] = bool(args.variants)
    variant_defs = (
        list(_VARIANT_DEFS) if args.variants else [dict(_VARIANT_DEFS[0])]
    )
    payload["variant_defs"] = variant_defs
    variant_order = {d["name"]: i for i, d in enumerate(variant_defs)}
    origin = (roi[0], roi[1])

    all_detections = []
    ocr_started = time.perf_counter()
    for order, vdef in enumerate(variant_defs):
        name, scale = vdef["name"], vdef["scale"]
        started = time.perf_counter()
        entry = {
            "name": name,
            "scale": scale,
            "ok": False,
            "elapsed_ms": None,
            "infer_ms": None,
            "count": 0,
            "error": None,
            "rapidocr_elapse_s": None,
            "lines": [],
            "raw": [],
            "raw_text": "",
        }
        try:
            variant_image = _make_variant_image(name, crop, cv2)
            raw, elapse = engine(variant_image)
            raw = raw or []
            entry["infer_ms"] = round((time.perf_counter() - started) * 1000.0, 1)
            entry["elapsed_ms"] = _ms(started)
            try:
                entry["rapidocr_elapse_s"] = [
                    round(float(value), 4) for value in (elapse or [])
                ]
            except (TypeError, ValueError):
                entry["rapidocr_elapse_s"] = None

            detections = _normalize_detections(raw, scale, origin, name, order)
            all_detections.extend(detections)
            entry["ok"] = True
            entry["count"] = len(detections)
            entry["lines"] = [_public_detection(d) for d in detections]
            entry["raw_text"] = "\n".join(d["text"] for d in detections)
            entry["raw"] = raw
        except Exception as exc:
            entry["elapsed_ms"] = _ms(started)
            entry["error"] = f"{type(exc).__name__}: {exc}"
            payload["variants"].append(entry)
            if name == "base":
                raise WorkerError("variant:base", exc) from exc
            # 可选增强变体失败：记录并继续，基础图结果仍可用。
            payload["warnings"].append(f"variant '{name}' failed: {entry['error']}")
            payload["partial"] = True
            continue
        payload["variants"].append(entry)

    timings["ocr"] = _ms(ocr_started)

    # 5) 合并、去重
    merged_started = time.perf_counter()
    try:
        lines, cluster_count = _merge_variant_detections(
            all_detections, variant_order
        )
    except Exception as exc:
        raise WorkerError("merge", exc) from exc
    payload["lines"] = lines
    payload["raw_text"] = "\n".join(line["text"] for line in lines)
    payload["cluster_count"] = cluster_count
    timings["merge"] = _ms(merged_started)


def main(argv=None) -> int:
    _ensure_std_streams()
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)

    payload = {
        "ok": False,
        "error": None,
        "error_type": None,
        "error_stage": None,
        "traceback": None,
        "worker_version": WORKER_VERSION,
        "exit_code": EXIT_FAIL,
        "argv": argv,
        "image": None,
        "out": None,
        "image_size": None,
        "roi_requested": None,
        "roi": None,
        "roi_origin": None,
        "variants_enabled": False,
        "variant_defs": [],
        "partial": False,
        "warnings": [],
        "engine": None,
        "timings_ms": {},
        "cluster_count": 0,
        "lines": [],
        "raw_text": "",
        "variants": [],
    }

    out_hint = _peek_out(argv)

    try:
        args = _parse_args(argv)
        out_hint = args.out
        payload["image"] = args.image
        payload["out"] = args.out
        _run(args, payload)
        payload["ok"] = True
        payload["exit_code"] = EXIT_OK
        payload["timings_ms"]["worker_total"] = _ms(_T0)
        try:
            _write_json(args.out, payload)
        except Exception as exc:
            raise WorkerError("write_out", exc) from exc
        return EXIT_OK
    except Exception as exc:
        stage = exc.stage if isinstance(exc, WorkerError) else "unknown"
        original = exc.original if isinstance(exc, WorkerError) else exc

        payload["ok"] = False
        payload["exit_code"] = EXIT_FAIL
        payload["error_type"] = type(original).__name__
        payload["error_stage"] = stage
        payload["error"] = f"{type(original).__name__}: {original}"
        payload["traceback"] = "".join(
            traceback.format_exception(type(original), original, original.__traceback__)
        )
        payload["timings_ms"]["worker_total"] = _ms(_T0)

        wrote_error = False
        if out_hint:
            try:
                _write_json(out_hint, payload)
                wrote_error = True
            except Exception as write_exc:  # 连错误 JSON 都写不出去时只能退化到 stderr
                try:
                    sys.stderr.write(
                        f"ocr_worker: failed to write error JSON to {out_hint!r}: "
                        f"{type(write_exc).__name__}: {write_exc}\n"
                    )
                    sys.stderr.flush()
                except Exception:
                    pass
        if not wrote_error:
            try:
                sys.stderr.write(
                    f"ocr_worker failed at stage {stage}: {payload['error']}\n"
                )
                sys.stderr.flush()
            except Exception:
                pass
        return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
