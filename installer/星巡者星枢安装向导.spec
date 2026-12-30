# -*- mode: python ; coding: utf-8 -*-
"""星巡者·星枢 安装向导打包配置（onedir：整文件夹分发，双击向导 exe 即安装）。"""

a = Analysis(
    ['setup.py'],
    pathex=[],
    binaries=[],
    datas=[('payload.zip', '.'), ('uninstaller.ps1', '.'), ('app_icon.ico', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PySide6', 'numpy', 'PIL'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='星巡者·星枢安装向导',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app_icon.ico'],
    version='version_setup.txt',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='星巡者·星枢安装向导',
)
