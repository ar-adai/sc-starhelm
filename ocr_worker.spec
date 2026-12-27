# -*- mode: python ; coding: utf-8 -*-
"""星枢 OCR 助手（RapidOCR）独立打包配置（默认 onedir，可选 onefile）。

构建命令（在项目根目录执行）::

    python -m PyInstaller --noconfirm --distpath build\\ocr_worker\\dist ^
        --workpath build\\ocr_worker\\work ocr_worker.spec

默认产物（onedir，推荐，已实测可用）::

    build/ocr_worker/dist/ocr_worker/ocr_worker.exe
    build/ocr_worker/dist/ocr_worker/_internal/...

可选 onefile（仅在确认目标机器允许 PyInstaller 启动时解包到 %TEMP% 时使用）::

    $env:OCR_WORKER_ONEFILE = "1"
    python -m PyInstaller --noconfirm --distpath build\\ocr_worker\\dist ^
        --workpath build\\ocr_worker\\work ocr_worker.spec
    # 产物：build/ocr_worker/dist/ocr_worker.exe

为什么默认不是 onefile：在本项目当前构建/运行环境里，onefile 启动时 PyInstaller
bootloader 解包到临时目录被拒绝（实测连 hello-world onefile 也报
"Failed to extract VCRUNTIME140.dll ... Permission denied"），且 windowed 模式会以
隐藏的错误对话框挂住。onedir 不需要启动解包，直接可运行，启动也更快。

console=True：让父进程用 subprocess 捕获 stderr（包括 bootloader 级启动错误）；
GUI 主程序启动时请加 ``creationflags=subprocess.CREATE_NO_WINDOW`` 隐藏控制台窗口。
本 spec 只读取 ``build/_pydeps_ocr`` 中的隔离依赖，不修改主项目与全局 site-packages。
"""
import importlib.metadata as _metadata
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve()
DEPS = (ROOT / "build" / "_pydeps_ocr").resolve()
RAPID_DIR = (DEPS / "rapidocr_onnxruntime").resolve()

if not (DEPS / "numpy").is_dir() or not RAPID_DIR.is_dir():
    raise SystemExit(
        f"[ocr_worker.spec] OCR dependency directory missing: {DEPS}\n"
        "Expected build/_pydeps_ocr with rapidocr_onnxruntime, numpy, cv2, onnxruntime, ..."
    )

# 关键：PyInstaller 的 hook 工具在“构建进程”内通过 sys.path / importlib.metadata 解析
# cv2、numpy、shapely 等包。把隔离依赖目录插到 sys.path 最前，确保 hook 也只看到
# build/_pydeps_ocr 中的版本，绝不混入系统全局的 cv2 4.8 / numpy 2.3 等。
# （PyInstaller 对 Analysis 的 pathex 是 append 到 sys.path 末尾，单靠 pathex 不够。）
for _path in (str(RAPID_DIR), str(DEPS)):
    while _path in sys.path:
        sys.path.remove(_path)
    sys.path.insert(0, _path)

# 构建期自检：确认 importlib.metadata 解析到的是隔离目录里的发行版。
_EXPECTED_DISTS = (
    "numpy",
    "opencv-python",
    "onnxruntime",
    "rapidocr_onnxruntime",
    "shapely",
    "pyclipper",
    "PyYAML",
    "pillow",
    "protobuf",
    "flatbuffers",
    "packaging",
    "six",
)
_build_versions = {}
for _dist in _EXPECTED_DISTS:
    try:
        _build_versions[_dist] = _metadata.version(_dist)
    except _metadata.PackageNotFoundError as _exc:
        raise SystemExit(
            f"[ocr_worker.spec] dependency '{_dist}' is not visible from {DEPS}"
        ) from _exc

print("[ocr_worker.spec] build-time dependency versions (resolved from build/_pydeps_ocr):")
for _name, _version in _build_versions.items():
    print(f"    {_name} == {_version}")

# ---------------------------------------------------------------------------
# rapidocr_onnxruntime：数据（models/*.onnx、config.yaml）、源码、子模块全收集。
# 1.2.3 的 rapid_ocr_api.py 通过 importlib.import_module("ch_ppocr_v3_det") 等
# “顶层名字”动态加载检测/识别/方向分类模块（它会把自身包目录 append 到 sys.path）。
# 因此除 collect_all 外，还显式加入这些顶层别名并把 rapidocr 包目录放进 pathex。
# ---------------------------------------------------------------------------
rapidocr_datas, rapidocr_binaries, rapidocr_hidden = collect_all(
    "rapidocr_onnxruntime"
)

_TOP_LEVEL_RAPIDOCR_MODULES = [
    "ch_ppocr_v2_cls",
    "ch_ppocr_v2_cls.text_cls",
    "ch_ppocr_v2_cls.utils",
    "ch_ppocr_v3_det",
    "ch_ppocr_v3_det.text_detect",
    "ch_ppocr_v3_det.utils",
    "ch_ppocr_v3_rec",
    "ch_ppocr_v3_rec.text_recognize",
    "ch_ppocr_v3_rec.utils",
]

# onnxruntime/cv2/numpy/shapely/PIL/yaml 的 DLL 与数据由 PyInstaller 对应 hook 收集；
# 这里只额外显式列出少数关键 hiddenimports，最终由下方 TOC 自检兜底。
datas = list(rapidocr_datas)
# PyInstaller 在本项目里没有把 hiddenimports 的 six 落入 PURE TOC（modulegraph 报 missing），
# 但 rapidocr 的 ch_ppocr_v3_det.utils 需要 import six。直接把 six.py 作为顶层数据文件
# 放进 onedir 的 _internal/（PyInstaller 会把 _MEIPASS 加入 sys.path，可被 import）。
datas += [("build/_ocr_py/six.py", ".")]
binaries = list(rapidocr_binaries)
hiddenimports = list(
    dict.fromkeys(
        list(rapidocr_hidden)
        + _TOP_LEVEL_RAPIDOCR_MODULES
        + [
            "six",
            "onnxruntime.capi._pybind_state",
            "onnxruntime.capi.onnxruntime_validation",
            "onnxruntime.capi.onnxruntime_inference_collection",
        ]
    )
)

a = Analysis(
    ["ocr_worker.py"],
    pathex=[str(DEPS), str(RAPID_DIR), str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # 与 OCR 无关的 GUI / 科学计算 / 测试依赖（不要把 numpy/PIL/yaml 等排除）
        "tkinter",
        "matplotlib",
        "scipy",
        "pandas",
        "sklearn",
        "torch",
        "tensorflow",
        "PySide6",
        "PyQt5",
        "PyQt6",
        "IPython",
        "notebook",
        "jupyter",
        "pytest",
        "pip",
        "wheel",
        "setuptools",
    ],
    noarchive=False,
)

# ---------------------------------------------------------------------------
# 构建后自检：TOC 中所有受监控包的源码/二进制/数据必须来自 build/_pydeps_ocr，
# 且关键模型、配置、DLL 必须存在。任何不满足都让构建立即失败，避免悄悄混版。
# ---------------------------------------------------------------------------
_MONITORED = {
    "numpy",
    "numpy.libs",
    "cv2",
    "onnxruntime",
    "rapidocr_onnxruntime",
    "shapely",
    "shapely.libs",
    "pyclipper",
    "PIL",
    "yaml",
    "_yaml",
    "six",
    "google",
    "flatbuffers",
    "packaging",
    "ch_ppocr_v2_cls",
    "ch_ppocr_v3_det",
    "ch_ppocr_v3_rec",
}


def _norm_name(value):
    return str(value).replace("\\", "/").lstrip("./")


def _is_under(path_value, base):
    try:
        Path(path_value).resolve().relative_to(Path(base).resolve())
        return True
    except (ValueError, OSError):
        return False


def _mixed_sources(toc, *, pure):
    bad = []
    for entry in toc:
        name, source = entry[0], entry[1]
        if not source:
            continue
        top = str(name).split(".")[0] if pure else _norm_name(name).split("/")[0]
        if top in _MONITORED and not _is_under(source, DEPS):
            bad.append((str(name), str(source)))
    return bad


_verification_errors = []
for _kind, _toc, _pure in (
    ("pure", a.pure, True),
    ("binaries", a.binaries, False),
    ("datas", a.datas, False),
):
    for _name, _source in _mixed_sources(_toc, pure=_pure):
        _verification_errors.append(
            f"{_kind} entry '{_name}' comes from outside {DEPS}: {_source}"
        )

_data_names = {_norm_name(entry[0]) for entry in a.datas}
_pure_names = {str(entry[0]) for entry in a.pure}
_required_data = [
    "rapidocr_onnxruntime/config.yaml",
    "rapidocr_onnxruntime/ch_ppocr_v2_cls/config.yaml",
    "rapidocr_onnxruntime/ch_ppocr_v3_det/config.yaml",
    "rapidocr_onnxruntime/ch_ppocr_v3_rec/config.yaml",
    "rapidocr_onnxruntime/models/ch_PP-OCRv3_det_infer.onnx",
    "rapidocr_onnxruntime/models/ch_PP-OCRv3_rec_infer.onnx",
    "rapidocr_onnxruntime/models/ch_ppocr_mobile_v2.0_cls_infer.onnx",
]
for _required in _required_data:
    if _required not in _data_names:
        _verification_errors.append(f"missing bundled data file: {_required}")

_required_pure = [
    "rapidocr_onnxruntime",
    "rapidocr_onnxruntime.rapid_ocr_api",
    "rapidocr_onnxruntime.utils",
    "ch_ppocr_v2_cls",
    "ch_ppocr_v3_det",
    "ch_ppocr_v3_det.text_detect",
    "ch_ppocr_v3_rec",
    "ch_ppocr_v3_rec.text_recognize",
]
for _required in _required_pure:
    if _required not in _pure_names:
        _verification_errors.append(f"missing bundled module: {_required}")

_binary_basenames = {
    Path(_norm_name(entry[0])).name.lower() for entry in a.binaries
} | {
    Path(str(entry[1])).name.lower()
    for entry in a.binaries
    if entry[1]
}
for _dll in ("onnxruntime.dll", "onnxruntime_providers_shared.dll"):
    if _dll not in _binary_basenames:
        _verification_errors.append(f"missing bundled DLL: {_dll}")
if not any(
    name.startswith("onnxruntime_pybind11_state") and name.endswith(".pyd")
    for name in _binary_basenames
):
    _verification_errors.append("missing bundled onnxruntime pybind extension (.pyd)")
if not any(name.startswith("cv2") and name.endswith(".pyd") for name in _binary_basenames):
    _verification_errors.append("missing bundled cv2 extension (.pyd)")
if not any(
    "_multiarray_umath" in name and name.endswith(".pyd")
    for name in _binary_basenames
):
    _verification_errors.append("missing bundled numpy _multiarray_umath extension (.pyd)")
if not any(name.startswith("_yaml") and name.endswith(".pyd") for name in _binary_basenames):
    _verification_errors.append("missing bundled PyYAML _yaml extension (.pyd)")

if _verification_errors:
    raise SystemExit(
        "[ocr_worker.spec] bundle verification FAILED:\n  - "
        + "\n  - ".join(_verification_errors)
    )

# 体积优化：OCR 不需要视频后端，去掉 cv2 自带的 ffmpeg 插件 DLL（约 41 MB 未压缩）。
# cv2 导入与图像处理不依赖它；删除后已实测 RapidOCR 仍可运行。
_DROP_BINARIES = {"opencv_videoio_ffmpeg510_64.dll"}
_before = len(a.binaries)
a.binaries = [
    entry
    for entry in a.binaries
    if Path(str(entry[0])).name.lower() not in _DROP_BINARIES
    and Path(str(entry[1] or "")).name.lower() not in _DROP_BINARIES
]
print(
    f"[ocr_worker.spec] TOC verified: {len(a.pure)} pure modules, {len(a.datas)} data files, "
    f"{len(a.binaries)} binaries ({_before - len(a.binaries)} dropped)."
)

pyz = PYZ(a.pure)

_ONEFILE = os.environ.get("OCR_WORKER_ONEFILE", "0").strip().lower() in {
    "1",
    "true",
    "yes",
}
print(f"[ocr_worker.spec] layout: {'onefile' if _ONEFILE else 'onedir'}, console=True")

_exe_common = dict(
    name="ocr_worker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    # console=True：父进程可捕获 stderr（含 bootloader 启动错误）。GUI 主程序调用时用
    # subprocess.CREATE_NO_WINDOW 隐藏窗口即可。console=False 会把启动错误变成
    # 阻塞式对话框且无法从管道读取，因此这里选择 console=True。
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if _ONEFILE:
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        **_exe_common,
    )
else:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        **_exe_common,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name="ocr_worker",
    )
