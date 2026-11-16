# -*- mode: python ; coding: utf-8 -*-
import os
import tempfile

# ---------------------------------------------------------------
# 这台机器的系统临时目录（%TEMP%）会让 PyInstaller 启动器报
# "Could not create temporary directory!"，导致 exe 双击毫无反应。
# 这里显式指定一个可用的解压目录：优先 %LOCALAPPDATA%\轻记\meipass，
# 其次用户主目录，最后才回落到系统临时目录。
# ---------------------------------------------------------------
def _pick_tmpdir():
    candidates = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(os.path.join(local, "轻记", "meipass"))
    home = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    if home:
        candidates.append(os.path.join(home, ".qingji_meipass"))
    fallback = tempfile.gettempdir()
    for d in candidates:
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".w")
            with open(probe, "w") as f:
                f.write("x")
            os.remove(probe)
            return d
        except Exception:
            continue
    return fallback


a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=[],
    datas=[],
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
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='轻记',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=_pick_tmpdir(),
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='C:/Users/SCEACE/AppData/Local/Temp/16e6f288-96e7-424a-8b5c-1d7ef7db9257',
    icon=['assets/icon.ico'],
)
