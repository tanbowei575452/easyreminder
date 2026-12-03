# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

# 桌面整理（desk_mode）与桌宠兜底（pet_app）用的是 tkinter，
# 主程序本身是 Flet / Flutter，源码里没有 import tkinter，
# PyInstaller 只顺着 hiddenimports 分析也能漏掉 Tcl/Tk 运行时，
# 打包版一启动 --desk 就 ModuleNotFoundError: No module named 'tkinter'。
# 这里显式把 tkinter 全量声明，并让标准 hook 带上 tcl86t/tk86t 与 tcl 库目录。
_TK_MODULES = sorted(set(
    ['tkinter', 'tkinter.constants', 'tkinter.ttk', 'tkinter.font',
     'tkinter.filedialog', 'tkinter.messagebox', 'tkinter.simpledialog',
     'tkinter.scrolledtext'] + collect_submodules('tkinter')
))

a = Analysis(
    ['src/main.py'],
    pathex=['src', 'hooks'],
    binaries=[],
    datas=[('assets', 'assets')],
    hiddenimports=[
        'flet', 'flet_core', 'flet_runtime',
        'nailong_pet', 'pet_app', 'splash', 'bubble', 'killfeed', 'netctl',
        'desk_mode', 'fluent_theme',
    ] + _TK_MODULES,
    hookspath=['hooks'],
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
    [],
    exclude_binaries=True,
    name='轻记',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='tools/version_info.txt',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='轻记',
)
