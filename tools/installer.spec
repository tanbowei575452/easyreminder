# -*- mode: python ; coding: utf-8 -*-
"""安装向导打包配置：把便携版目录压成的 payload.zip 嵌进单个安装 exe。"""
from pathlib import Path

ROOT = Path.cwd()
PAYLOAD = ROOT / "dist" / "payload.zip"
if not PAYLOAD.exists():
    raise RuntimeError("缺少 dist/payload.zip，请先组装便携版")

a = Analysis(
    [str(ROOT / "tools" / "setup_wizard.py")],
    pathex=[str(ROOT / "tools")],
    binaries=[],
    datas=[(str(PAYLOAD), "payload")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="安装轻记",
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
    version=str(ROOT / "tools" / "version_info.txt"),
    icon=str(ROOT / "assets" / "icon.ico"),
)
