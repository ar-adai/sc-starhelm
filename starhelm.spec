# -*- mode: python ; coding: utf-8 -*-
"""星枢 Windows 桌面端打包配置（PyInstaller onedir，双击 exe 即运行）。"""
from PyInstaller.utils.hooks import collect_all

datas = [
    ("assets/app_icon.png", "assets"),
    ("assets/app_icon.ico", "assets"),
    ("assets/starmap.json", "assets"),
    ("assets/ship_speeds.json", "assets"),
    ("assets/scmdb_mining.json", "assets"),
    ("assets/ore_names_zh.json", "assets"),
    ("assets/ore_blueprints.json", "assets"),
    ("assets/ship_fuel.json", "assets"),
    ("assets/global.ini", "assets"),
    ("assets/ship_weapon_catalog.json", "assets"),
    ("assets/starmap_community.json", "assets"),
    ("assets/mining_equipment.json", "assets"),
    ("assets/vitals_icons", "assets/vitals_icons"),
    ("assets/ship_atlas", "assets/ship_atlas"),
    # 自愿赞助窗口的本地收款码（用户提供；只显示，不联网、不参与支付流程）
    ("assets/sponsor", "assets/sponsor"),
    # 离线界面语言包（i18n.py 运行时只读本地 JSON，不联网）
    ("assets/i18n", "assets/i18n"),
    # OCR 助手（RapidOCR onedir；本机离线识别游戏扫描面板，不联网）
    ("build/ocr_worker/dist/ocr_worker", "ocr/ocr_worker"),
    ("gen", "gen"),
]
proto_datas, proto_binaries, proto_hidden = collect_all("google.protobuf")
datas += proto_datas
binaries = list(proto_binaries)

hiddenimports = [
    "google.protobuf",
    "google.protobuf.descriptor",
    "google.protobuf.descriptor_pb2",
    "google.protobuf.message",
    "grpc._cython.cygrpc",
    "ocr_parser", "scan_reader", "mining_assist", "server_status",
] + proto_hidden

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 主程序自身只用 PySide6；OCR 的 numpy/cv2/onnxruntime/PIL 在独立 ocr_worker 里。
    # 不要把 build/_pydeps_ocr 或全局 site-packages 的 cv2 拉进主程序（后者与 numpy 2.3 ABI 冲突）。
    excludes=["tkinter", "matplotlib", "numpy", "PIL", "scipy", "pandas", "cv2",
              "onnxruntime", "rapidocr_onnxruntime", "shapely", "pyclipper", "yaml",
              "ch_ppocr_v2_cls", "ch_ppocr_v3_det", "ch_ppocr_v3_rec",
              "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
              "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.QtMultimedia", "PySide6.QtSql", "PySide6.QtBluetooth", "PySide6.QtCharts"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="星寻者·星枢",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/app_icon.ico",
    version="assets/windows/starhelm_version.txt",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="星寻者·星枢",
)
