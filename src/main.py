# -*- coding: utf-8 -*-
"""
轻记 · 事项提醒（Python + Flet 0.24.1）
运行：python main.py
"""
# 先做子进程分发（--pet / --bubble / --desk），再导入 flet：
# flet 包很重，放前面会让桌宠子进程白等十几秒，甚至看起来像"没反应"。
import os
import sys
import tempfile
import traceback
from pathlib import Path
from datetime import datetime


def _app_dir():
    """exe 所在目录（打包后）/ 项目根目录（源码运行）。

    便携版把 assets 与数据目录放在 exe 同级，主程序、桌宠、浮窗三个进程
    都读同一个固定路径，避免 onefile 各自解压到不同 _MEIPASS 导致素材找不到。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    try:
        return Path(__file__).resolve().parent.parent
    except Exception:
        return Path(os.path.abspath("."))


def _dispatch_log_path():
    return Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "轻记-dispatch-error.log"


def _log_dispatch_error(where, exc):
    """窗口模式下看不到 traceback，落盘到 %LOCALAPPDATA% 方便排查。"""
    try:
        p = _dispatch_log_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] {where}\n")
            f.write(''.join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except Exception:
        pass


_MAIN_MUTEX = None


def _ensure_single_main():
    """主界面单实例：已开着时把旧窗口叫到前台，不重复开第二个。"""
    global _MAIN_MUTEX
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateMutexW.argtypes = [wintypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k.CreateMutexW.restype = wintypes.HANDLE
        h = k.CreateMutexW(None, False, "Local\\QingJiMainSingleInstance")
        if k.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            if h:
                k.CloseHandle(h)
            try:
                u = ctypes.windll.user32
                hwnd = u.FindWindowW(None, "轻记")
                if hwnd:
                    u.ShowWindow(hwnd, 9)  # SW_RESTORE
                    u.SetForegroundWindow(hwnd)
            except Exception:
                pass
            sys.exit(0)
        _MAIN_MUTEX = h  # 句柄必须持有到进程退出，否则互斥体提前释放
    except Exception:
        pass


def _dispatch_subprocess():
    """单 exe 多入口：主界面 / 桌宠 / 提醒浮窗共用同一个可执行文件。

    打包后主程序会用 [exe, "--pet"] 和 [exe, "--bubble", payload] 拉起子进程；
    这里在加载整套 Flet 业务代码之前就分流，子进程启动更快、互不干扰。
    """
    args = sys.argv[1:]
    try:
        with open(_dispatch_log_path(), "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] dispatch args={args} "
                    f"exe={sys.executable} frozen={getattr(sys, 'frozen', False)}\n")
    except Exception:
        pass
    if not args:
        return
    if args[0] == "--pet":
        try:
            # nailong_pet 为实际使用的桌宠（已支持爱莉希雅 GIF 动画）。
            # pet_app 是旧备用实现，仅作兜底。
            try:
                import nailong_pet
                nailong_pet.main()
            except ImportError as ie:
                _log_dispatch_error("import nailong_pet failed, fallback pet_app", ie)
                import pet_app
                pet_app.main()
        except Exception as ex:
            _log_dispatch_error("--pet crashed", ex)
            traceback.print_exc()
        sys.exit(0)
    if args[0] == "--bubble":
        try:
            import bubble
            sys.exit(bubble.run_bubble(args[1] if len(args) > 1 else "{}"))
        except Exception as ex:
            _log_dispatch_error("--bubble crashed", ex)
            traceback.print_exc()
            sys.exit(1)
    if args[0] == "--killfeed":
        # 完成反馈：独立透明小窗，2 秒后自行退出，不占主界面也不惊动桌宠
        try:
            import killfeed
            sys.exit(killfeed.run_killfeed(args[1] if len(args) > 1 else "{}"))
        except Exception as ex:
            _log_dispatch_error("--killfeed crashed", ex)
            sys.exit(0)
    if args[0] == "--killfeed-daemon":
        # 完成反馈常驻进程：预热窗口与音效，主程序写文件即可瞬时触发
        try:
            import killfeed
            sys.exit(killfeed.run_daemon())
        except Exception as ex:
            _log_dispatch_error("--killfeed-daemon crashed", ex)
            sys.exit(0)
    if args[0] == "--splash":
        # 开屏动画：独立透明覆盖层，动画结束后自行退出
        try:
            import splash
            sys.exit(splash.run_splash(args[1] if len(args) > 1 else "{}"))
        except Exception as ex:
            _log_dispatch_error("--splash crashed", ex)
            sys.exit(0)
    if args[0] == "--guard":
        # 应用管控宽限窗：5 秒倒计时，可取消；未取消才结束目标进程
        try:
            import app_guard
            sys.exit(app_guard.run_guard(args[1] if len(args) > 1 else "{}"))
        except Exception as ex:
            _log_dispatch_error("--guard crashed", ex)
            sys.exit(0)
    if args[0] == "--desk":
        # 桌面整理模式：DeskBox 启发的桌面格子/自动整理，独立进程运行
        try:
            import desk_mode
            sys.exit(desk_mode.main())
        except ModuleNotFoundError as ex:
            # 打包版最容易踩的坑：tkinter / Tcl-Tk 没被 PyInstaller 收进来。
            # 与其静默退出让用户以为「点了没反应」，不如弹一个能看懂的原生提示。
            _log_dispatch_error("--desk missing module (tkinter?)", ex)
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    None,
                    "桌面整理需要 tkinter 运行时，但当前安装包缺少它。\n\n"
                    "请重新运行打包（已修复 spec 里的 tkinter 声明），\n"
                    "或直接用源码启动：python src/desk_mode.py",
                    "轻记 · 桌面整理", 0x10)
            except Exception:
                pass
            sys.exit(0)
        except Exception as ex:
            _log_dispatch_error("--desk crashed", ex)
            traceback.print_exc()
            sys.exit(0)


_dispatch_subprocess()
_ensure_single_main()

import flet as ft
try:
    # flet.app 实际由 flet_runtime 包导出（from flet_runtime import *），
    # PyInstaller 静态分析识别不到，必须显式引入，否则打包后启动报
    # "module 'flet' has no attribute 'app'"
    import flet_runtime  # noqa: F401
except Exception:
    pass

import io
import json
import logging
import time
import random
import asyncio
import contextlib
import re
from datetime import timedelta

try:
    import netctl  # 专注完成后自动断网 / 恢复（Windows）
except Exception:
    netctl = None
if getattr(sys, "frozen", False):
    _meipass = getattr(sys, "_MEIPASS", "")
    _flet_candidates = [
        _app_dir() / "runtime" / "flet",
        Path(_meipass) / "flet" / "bin" / "flet" if _meipass else None,
    ]
    for _cand in _flet_candidates:
        if _cand and (_cand / "flet.exe").exists():
            os.environ["FLET_VIEW_PATH"] = str(_cand)
            break


# ============================================================
# 启动日志：窗口版 exe 没有控制台，崩溃时必须留下痕迹。
# 必须先于任何业务 import 初始化，且依赖的模块（Path/tempfile）都要在上面导入。
# ============================================================


def _init_crash_log():
    try:
        # 打包后 __file__ 指向 _MEIPASS 内的虚拟路径，不可写；统一锚定 exe 目录
        target = _app_dir() / "启动日志.txt"
        logging.basicConfig(
            filename=str(target),
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(message)s",
            encoding="utf-8",
        )
        sys.excepthook = _excepthook
        return target
    except Exception:
        return None


def _excepthook(exc_type, exc_value, exc_tb):
    try:
        logging.error("未捕获异常:\n%s", "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
    except Exception:
        pass
    # 仍然交给默认处理器（有控制台时会打印）
    sys.__excepthook__(exc_type, exc_value, exc_tb)


_CRASH_LOG = _init_crash_log()

# ============================================================
# 设计规范（默认黑白 · 简洁大方）
# ============================================================
UI = {
    # —— 默认黑白灰：主色只做关键操作（选中/加号/进度/重要按钮）——
    "bg":           "#FFFFFF",   # 底色（渐变之外的兜底色）
    "bg2":          "#F4F4F4",   # 渐变中段（极浅灰）
    "primary":      "#2B2B2B",   # 主色：近黑，干净利落
    "primary_soft": "#EFEFEF",   # 主色浅底（选中胶囊/加号底）= 浅灰
    "primary_deep": "#1A1A1A",   # 主色深阶（文字/描边）
    # —— 辅助色：低饱和莫兰迪色系，只做状态/分类（四象限语义色保留）——
    "blue":         "#7B8B9E",   # 柔和蓝灰
    "green":        "#7E9A88",   # 柔和绿灰
    "purple":       "#8E88A6",   # 柔和紫灰
    "teal":         "#7C9C9A",   # 柔和青灰
    "amber":        "#C1A075",   # 柔和琥珀（提醒/课程）
    "rose":         "#C793A1",   # 柔和玫瑰（纪念日）
    "danger":       "#C8615C",   # 逾期/警示（唯一暖红状态色）
    "danger_soft":  "#F8EEEC",   # 逾期浅底
    # —— 中性文字与分隔 ——
    "text":         "#222222",   # 文字（中性黑）
    "text_sub":     "#767676",
    "text_faint":   "#A8A8A8",
    "divider":      "#ECECEC",
    "card":         "#FFFFFF",
    # —— 统一阴影色（软，不脏）——
    "shadow":       "#1A1A1A",
}


# ============================================================
# 吉祥物素材目录（外置 assets 优先，其次 exe 内置副本）
# ============================================================
def _assets_dir():
    # 外置优先：便携/安装版都带 assets 文件夹
    ext = _app_dir() / "assets"
    if ext.exists():
        return ext
    # 兜底：只有 exe、没带外置素材时，用打包进 exe 的副本
    base = getattr(sys, "_MEIPASS", None)
    if base:
        p = Path(base) / "assets"
        if p.exists():
            return p
    try:
        return Path(__file__).resolve().parent.parent / "assets"
    except Exception:
        return Path(os.path.abspath(".")) / "assets"


MASCOT_DIR = _assets_dir() / "mascot"
CUSTOM_MASCOT_DIR = None      # 运行时确定：DATA_DIR / "mascots"
CUSTOM_FONT_DIR = None        # 运行时确定：DATA_DIR / "fonts"


def mascot_path(name="normal"):
    """返回吉祥物图片路径（内置优先，其次用户上传的）；找不到就 None。

    只支持两套内置方案：
    1. assets/mascot/<name>.png（奶龙静态图）
    2. assets/mascot/elysian/<name>.png / <文件名>.gif（爱莉希雅）
    """
    if not name:
        return None
    try:
        # 先找普通 PNG/JPG
        for ext in (".png", ".jpg", ".jpeg"):
            p = MASCOT_DIR / f"{name}{ext}"
            if p.exists():
                return str(p)
        # 爱莉希雅：主界面优先用 ASCII 命名的静态首帧（Flet 渲染稳定），
        # 桌宠独立进程仍用 elysian 子目录里的 GIF 逐帧播放。
        if name in ELYSIAN_FILE_MAP:
            static = MASCOT_DIR / "elysian" / f"{name}.png"
            if static.exists():
                return str(static)
            real_name = ELYSIAN_FILE_MAP[name]
            for ext in (".gif", ".png", ".jpg"):
                p = MASCOT_DIR / "elysian" / f"{real_name}{ext}"
                if p.exists():
                    return str(p)
    except Exception:
        pass
    return None


# 桌宠方案：只保留爱莉希雅与奶龙；默认不显示，由用户主动选择
NAILONG_KEYS = ["normal", "happy", "heart", "box", "sleep", "run",
                "pat", "sad", "angry", "cry"]
ELYSIAN_KEYS = [
    "ely_01", "ely_02", "ely_03", "ely_04", "ely_05", "ely_06",
    "ely_07", "ely_08", "ely_09", "ely_10", "ely_11", "ely_12",
    "ely_13", "ely_14", "ely_15", "ely_16", "ely_17",
]
MASCOT_NAMES = ELYSIAN_KEYS + NAILONG_KEYS
NAILONG_LABELS = {
    "normal": "平常", "happy": "开心", "heart": "比心", "box": "探头",
    "sleep": "打盹", "run": "冲冲", "pat": "拍拍", "sad": "委屈",
    "angry": "生气", "cry": "哭哭",
}
MASCOT_LABELS = dict(NAILONG_LABELS)
MASCOT_LABELS.update({
    "ely_01": "挥手问候", "ely_02": "眨眼比耶", "ely_03": "飞吻送心",
    "ely_04": "捧晶花",   "ely_05": "小弓瞄准", "ely_06": "吹花小号",
    "ely_07": "开心鼓掌", "ely_08": "托腮得意", "ely_09": "嘘小秘密",
    "ely_10": "歪头疑惑", "ely_11": "捧心许愿", "ely_12": "举手机自拍",
    "ely_13": "鼓脸小脾气", "ely_14": "害羞捂脸", "ely_15": "抱花小憩",
    "ely_16": "委屈泪汪汪", "ely_17": "轻舞欢呼",
})
ELYSIAN_PREFIXES = tuple(f"ely_{i:02d}" for i in range(1, 18))

# 当前形象为爱莉希雅时，互动反馈的奶龙表情 → 对应爱莉希雅表情
# 避免摸头/逾期/开心等反应闪回奶龙图片
ELY_REACT_MAP = {
    "heart": "ely_03", "love": "ely_03", "pat": "ely_14",
    "happy": "ely_07", "surprise": "ely_10", "normal": "ely_01",
    "sleep": "ely_15", "yawn": "ely_15", "spin": "ely_17",
    "jump": "ely_17", "sad": "ely_16", "angry": "ely_13",
    "cry": "ely_16",
}

# 奶龙方案：互动反馈用原生表情（没有对应素材时复用最接近的）
NAILONG_REACT_MAP = {
    "heart": "heart", "love": "heart", "pat": "pat",
    "happy": "happy", "surprise": "happy", "normal": "normal",
    "sleep": "sleep", "yawn": "sleep", "spin": "run",
    "jump": "run", "sad": "sad", "angry": "angry",
    "cry": "cry",
}

# 爱莉希雅素材文件名映射：ely_XX → 实际文件名（不含扩展名）
ELYSIAN_FILE_MAP = {
    "ely_01": "01_挥手问候",
    "ely_02": "02_眨眼比耶",
    "ely_03": "03_飞吻送心",
    "ely_04": "04_捧晶花",
    "ely_05": "05_小弓瞄准",
    "ely_06": "06_吹花形小号",
    "ely_07": "07_开心鼓掌",
    "ely_08": "08_托腮得意",
    "ely_09": "09_嘘小秘密",
    "ely_10": "10_歪头疑惑",
    "ely_11": "11_捧心许愿",
    "ely_12": "12_举手机自拍",
    "ely_13": "13_鼓脸小脾气",
    "ely_14": "14_害羞捂脸",
    "ely_15": "15_抱花小憩",
    "ely_16": "16_委屈泪汪汪",
    "ely_17": "17_轻舞欢呼",
}


def _elysian_file_name(mascot):
    """将 ely_XX 转换为实际文件名（不含扩展名）。"""
    return ELYSIAN_FILE_MAP.get(mascot)


def flet_src(path):
    """Flet 桌面客户端直接吃本地绝对路径，不要转成 /xxx 资源 URL。

    当前 app 入口没有配置 assets_dir，'/mascot/...' 这类路径在桌面客户端
    会被当成无效资源渲染成空白。主界面桌宠此前消失就是转换导致的。
    """
    return path


_MASCOT_B64 = {}


def mascot_b64(path):
    """把静态图编码成 base64，Flet 用 src_base64 加载时不依赖任何路径规则。"""
    if not path:
        return None
    key = str(path)
    if key not in _MASCOT_B64:
        try:
            import base64
            _MASCOT_B64[key] = base64.b64encode(
                Path(path).read_bytes()).decode("ascii")
        except Exception:
            _MASCOT_B64[key] = ""
    return _MASCOT_B64[key] or None


# 快捷皮肤：三套新方案，用户可另外单独选爱莉希雅或奶龙桌宠
SKINS = {
    "paper_ink":  {"name": "宣纸清单", "theme": "paper_ink",  "font": "system", "mascot": ""},
    "cloud_desk": {"name": "云朵工作台", "theme": "cloud_desk", "font": "system", "mascot": ""},
    "cream_note": {"name": "奶油手账", "theme": "cream_note", "font": "system", "mascot": ""},
}

# 完整主题 = 配色 + 字体 + 提示浮窗 + 完成弹窗；不再自动指定桌宠
THEME_BUNDLES = {
    "paper_ink": {
        "name": "A 宣纸清单", "desc": "暖纸白 · 苔绿焦点", "theme": "paper_ink",
        "mascot": "", "font": "system",
        "popup_accent": "#5B7566", "popup_title": "任务完成",
        "bubble_accent": "#5B7566",
    },
    "cloud_desk": {
        "name": "B 云朵工作台", "desc": "云朵白 · 系统蓝", "theme": "cloud_desk",
        "mascot": "", "font": "system",
        "popup_accent": "#2563A6", "popup_title": "任务完成",
        "bubble_accent": "#2563A6",
    },
    "cream_note": {
        "name": "C 奶油手账", "desc": "奶油白 · 低饱和粉", "theme": "cream_note",
        "mascot": "", "font": "system",
        "popup_accent": "#C46B6B", "popup_title": "任务完成",
        "bubble_accent": "#C46B6B",
    },
}

# 完成弹窗样式：由主题/自定义主题写入，空值表示跟随当前主题主色
POPUP_CFG = {"accent": "", "title": "", "bg": "", "sound": True}

CUSTOM_FONT = "QingjiCustom"


def _is_hex(s):
    s = str(s or "").strip().lstrip("#")
    return len(s) in (3, 6) and all(c in "0123456789abcdefABCDEF" for c in s)


def _norm_hex(s):
    s = str(s or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return ("#" + s.upper()) if _is_hex(s) else ""


def _mix_white(hex_color, k):
    """把颜色往白色混：k=0.88 表示 88% 白。"""
    try:
        c = _norm_hex(hex_color).lstrip("#")
        r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
        r = int(r + (255 - r) * k)
        g = int(g + (255 - g) * k)
        b = int(b + (255 - b) * k)
        return "#%02X%02X%02X" % (r, g, b)
    except Exception:
        return "#F7FAF8"


# ============================================================
# 系统级提醒的几样“电脑权限”：任务栏闪动 / 系统通知 / 提示音 / 开机自启
# ============================================================
AUMID = "Qingji.Reminder"


def _app_hwnd():
    """找到自己的窗口句柄（无边框窗口标题就是「轻记」）。"""
    try:
        import ctypes
        return ctypes.windll.user32.FindWindowW(None, "轻记")
    except Exception:
        return 0


def flash_taskbar():
    """任务栏图标闪几下——不抢焦点也能让人注意到。"""
    try:
        import ctypes
        import ctypes.wintypes as wt

        class FLASHWINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.UINT), ("hwnd", wt.HWND), ("dwFlags", wt.DWORD),
                        ("uCount", wt.UINT), ("dwTimeout", wt.DWORD)]

        hwnd = _app_hwnd()
        if not hwnd:
            return
        # FLASHW_ALL | FLASHW_TIMERNOFG
        info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x00000003 | 0x0000000C, 6, 0)
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        pass


def play_chime(times=2):
    """提示音：短促两声，比系统默认音更容易被注意到。"""
    def _run():
        try:
            import winsound
            for _ in range(max(1, times)):
                winsound.Beep(988, 110)
                winsound.Beep(1319, 140)
                time.sleep(0.08)
        except Exception:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass

    try:
        import threading
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass


AUMID_REGISTERED = {"done": False}


def _register_aumid():
    """给系统通知注册一个「轻记」的应用身份，通知才会显示成轻记而不是 PowerShell。"""
    key = r"Software\Classes\AppUserModelId" + "\\" + AUMID
    icon = str(_assets_dir() / "icon.png")
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "轻记")
            if os.path.exists(icon):
                winreg.SetValueEx(k, "IconUri", 0, winreg.REG_SZ, icon)
        return True
    except Exception:
        pass
    # 有些环境里 winreg 写 HKCU\Software\Classes 会被拒，退回 reg.exe
    try:
        import subprocess
        base = "HKCU\\" + key
        subprocess.run(["reg", "add", base, "/v", "DisplayName", "/t", "REG_SZ",
                        "/d", "轻记", "/f"], capture_output=True, timeout=8,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if os.path.exists(icon):
            subprocess.run(["reg", "add", base, "/v", "IconUri", "/t", "REG_SZ",
                            "/d", icon, "/f"], capture_output=True, timeout=8,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception as e:
        print(f"注册通知身份失败: {e}")
        return False


def _ps_quote(s):
    return str(s).replace("'", "''")


def _xml_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


TOAST_PS = """param([string]$t, [string]$b, [string]$a)
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] | Out-Null
$xml = '<toast><visual><binding template="ToastText02"><text id="1">' + $t + '</text><text id="2">' + $b + '</text></binding></visual><audio silent="true"/></toast>'
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xml)
$toast = [Windows.UI.Notifications.ToastNotification]::new($doc)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($a).Show($toast)
"""


def system_toast(title, body):
    """弹一条 Windows 通知（后台跑一段固定 PowerShell，不装任何依赖）。"""
    def _run():
        try:
            if not AUMID_REGISTERED["done"]:
                # 首次弹通知前注册 AppUserModelId，否则通知会显示成 PowerShell
                AUMID_REGISTERED["done"] = True
                try:
                    _register_aumid()
                except Exception:
                    pass
            import subprocess
            path = Path(DATA_DIR) / "qingji_toast.ps1"
            try:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                if not path.exists() or path.read_text(encoding="utf-8-sig") != TOAST_PS:
                    path.write_text(TOAST_PS, encoding="utf-8-sig")
            except Exception:
                path = Path(os.path.abspath("qingji_toast.ps1"))
                path.write_text(TOAST_PS, encoding="utf-8-sig")
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                 "Bypass", "-File", str(path),
                 "-t", _xml_escape(title), "-b", _xml_escape(body), "-a", AUMID],
                capture_output=True, timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as e:
            print(f"系统通知失败: {e}")

    try:
        import threading
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass


# ============================================================
# 屏幕右下角的置顶小浮窗：起一个独立小进程去画（tkinter 在子线程里不出窗口）
# ============================================================
def bubble_out_path():
    """浮窗把点击结果写在这里（DATA_DIR 定义在后面，所以用函数取）。"""
    return DATA_DIR / "bubble_out.txt"


# 浮窗样式（皮肤里的「浮窗」页签会改这里）
BUBBLE_CFG = {"pos": "br", "size": "m", "mascot_size": "l", "keep": 60,
              "accent": "", "bg": "",
              "keys": {"done": "a", "snooze": "d", "dismiss": "k"}}


def show_bubble(title, when, mascot=None, item_id="", accent=None):
    """拉起 bubble.py 弹浮窗；用户点选后结果写进 bubble_out.txt。"""
    try:
        import json as _json
        import subprocess
        payload = _json.dumps({
            "title": title,
            "when": when,
            "id": item_id,
            "out": str(bubble_out_path()),
            "mascot": mascot or "",
            "accent": accent or BUBBLE_CFG.get("accent") or "#34B892",
            "bg": BUBBLE_CFG.get("bg") or "",
            "pos": BUBBLE_CFG.get("pos", "br"),
            "size": BUBBLE_CFG.get("size", "m"),
            "mascot_size": BUBBLE_CFG.get("mascot_size", "l"),
            "keep": int(BUBBLE_CFG.get("keep", 60)),
            "keys": BUBBLE_CFG.get("keys", {}),
        }, ensure_ascii=False)

        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--bubble", payload]
        else:
            exe = sys.executable
            pyw = Path(exe).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else Path(exe))
            script = str(Path(__file__).resolve().parent / "bubble.py")
            cmd = [runner, script, payload]

        subprocess.Popen(cmd, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception as e:
        print(f"浮窗启动失败: {e}")
        # 必须写一个 dismiss，否则 bubble_state 直到超时前都以为浮窗还开着，
        # 后续提醒会被误判为重复而全部吞掉。
        try:
            bubble_out_path().write_text(f"dismiss|{item_id or ''}", encoding="utf-8")
        except Exception:
            pass
        return False


def _killfeed_queue_dir():
    try:
        d = _app_dir() / ".qingji_data" / "killfeed_queue"
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        return None


def _splash_ready():
    """主界面首帧已构建：告诉开屏动画可以淡出让位。"""
    try:
        p = _app_dir() / ".qingji_data" / "splash_ready"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("1", encoding="utf-8")
    except Exception:
        pass


def _start_splash():
    """启动开屏动画覆盖层（主窗口可先把 visible 关掉，动画结束再显示）。"""
    try:
        import subprocess
        w, h = 620, 360
        try:
            base = {"s": (560, 330), "m": (620, 360), "l": (720, 420)}
            w, h = base.get(AppState().ui_size, (620, 360))
        except Exception:
            pass
        payload = json.dumps({"w": w, "h": h}, ensure_ascii=False)
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--splash", payload]
        else:
            exe = sys.executable
            pyw = Path(exe).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else exe)
            script = str(Path(__file__).resolve().parent / "splash.py")
            cmd = [runner, script, payload]
        subprocess.Popen(cmd, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception:
        return False


def _start_killfeed_daemon():
    """启动一次常驻反馈进程：窗口/字体/音效提前备好，消除双击后的等待。"""
    try:
        import subprocess
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--killfeed-daemon"]
        else:
            exe = sys.executable
            pyw = Path(exe).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else exe)
            script = str(Path(__file__).resolve().parent / "killfeed.py")
            cmd = [runner, script, "--daemon"]
        subprocess.Popen(cmd, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception as e:
        print(f"击杀反馈预热失败: {e}")
        return False


def show_killfeed(title, accent="#2B2B2B", sound=True):
    """触发「击杀反馈」：优先写文件给常驻进程（约 25ms 响应），
    常驻进程不在则回退到单发进程。反馈窗独立于主界面与桌宠、鼠标穿透。
    """
    import json as _json
    payload = _json.dumps({
        "title": str(title or "完成"),
        "head": POPUP_CFG.get("title") or "",
        "accent": POPUP_CFG.get("accent") or accent or "#2B2B2B",
        "bg": POPUP_CFG.get("bg") or "",
        "sound": bool(sound),
    }, ensure_ascii=False)
    d = _killfeed_queue_dir()
    if d is not None:
        try:
            import uuid
            tmp = d / f".q_{uuid.uuid4().hex}.tmp"
            tmp.write_text(payload, encoding="utf-8")
            tmp.replace(d / f"q_{time.time_ns()}.json")
            return True
        except Exception:
            pass
    # 兜底：老办法重新拉一个进程
    try:
        import subprocess
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--killfeed", payload]
        else:
            exe = sys.executable
            pyw = Path(exe).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else exe)
            script = str(Path(__file__).resolve().parent / "killfeed.py")
            cmd = [runner, script, payload]
        subprocess.Popen(cmd, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception as e:
        print(f"击杀反馈启动失败: {e}")
        return False


def read_bubble_result():
    """读掉浮窗写回的结果，返回 (action, item_id) 或 (None, None)。"""
    try:
        p = bubble_out_path()
        if not p.exists():
            return None, None
        txt = p.read_text(encoding="utf-8").strip()
        try:
            p.unlink()
        except Exception:
            pass
        if not txt or "|" not in txt:
            return None, None
        action, _, item_id = txt.partition("|")
        return action.strip(), item_id.strip()
    except Exception:
        return None, None


AUTO_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTO_NAME = "轻记"


def _autostart_cmd():
    """开机自启要执行的命令：打包后直接是 exe，源码运行则用 pythonw。"""
    try:
        exe = sys.executable
        if getattr(sys, "frozen", False):
            return f'"{exe}"'
        pyw = Path(exe).with_name("pythonw.exe")
        runner = pyw if pyw.exists() else Path(exe)
        script = Path(__file__).resolve()
        return f'"{runner}" "{script}"'
    except Exception:
        return ""


def is_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTO_KEY) as k:
            v, _ = winreg.QueryValueEx(k, AUTO_NAME)
        return bool(v)
    except Exception:
        return False

def set_autostart(on):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTO_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                cmd = _autostart_cmd()
                if not cmd:
                    return False
                winreg.SetValueEx(k, AUTO_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, AUTO_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception as e:
        print(f"自启设置失败: {e}")
        return False


TOAST_KEY = r"Software\Microsoft\Windows\CurrentVersion\PushNotifications"


def system_toast_allowed():
    """系统层面到底允不允许弹通知（这台机器默认是关的）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TOAST_KEY) as k:
            v, _ = winreg.QueryValueEx(k, "ToastEnabled")
        return int(v) != 0
    except Exception:
        return True


def set_system_toast(on):
    """打开/关闭 Windows 通知开关（只动当前用户的这一个值）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TOAST_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "ToastEnabled", 0, winreg.REG_DWORD, 1 if on else 0)
        return True
    except Exception:
        try:
            import subprocess
            subprocess.run(["reg", "add", "HKCU\\" + TOAST_KEY, "/v", "ToastEnabled",
                            "/t", "REG_DWORD", "/d", "1" if on else "0", "/f"],
                           capture_output=True, timeout=8,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return True
        except Exception as e:
            print(f"系统通知开关设置失败: {e}")
            return False


THEMES = {
    "paper_ink": {
        "name": "A 宣纸清单", "primary": "#5B7566", "primary2": "#8FA798",
        "bg": "#F7F6F2", "accent": "#5B7566", "accent_soft": "#E7EDE8",
        "deep": "#315340", "text": "#252521", "text_sub": "#75736B",
        "text_faint": "#8C8A82", "divider": "#E4E1D7", "card": "#FFFFFF",
    },
    "cloud_desk": {
        "name": "B 云朵工作台", "primary": "#2563A6", "primary2": "#85B7EB",
        "bg": "#F5F7FA", "accent": "#2563A6", "accent_soft": "#E7F0FA",
        "deep": "#185FA5", "text": "#1F2937", "text_sub": "#6B7280",
        "text_faint": "#9AA3AF", "divider": "#D8DFE8", "card": "#FFFFFF",
    },
    "cream_note": {
        "name": "C 奶油手账", "primary": "#C46B6B", "primary2": "#D9A666",
        "bg": "#FFF9F0", "accent": "#C46B6B", "accent_soft": "#F8E8E2",
        "deep": "#9A554F", "text": "#3B2F28", "text_sub": "#8A7B6F",
        "text_faint": "#A89A8C", "divider": "#ECE0D2", "card": "#FFFFFF",
    },
}

TYPES = {
    # 低饱和莫兰迪色系：保留色相区分，统一明度/饱和度，不再各唱各的
    "todo":        {"name": "待办",     "color": "#6E9DD1", "bg": "#EAF1FA"},
    "habit":       {"name": "日常习惯", "color": "#4FB98A", "bg": "#E8F5EF"},
    "limit":       {"name": "约束",     "color": "#9884C7", "bg": "#F1EDFA"},
    "course":      {"name": "课程",     "color": "#4AAFA6", "bg": "#E7F4F2"},
    "contest":     {"name": "比赛事项", "color": "#D59A5C", "bg": "#FAF1E6"},
    "anniversary": {"name": "纪念日",   "color": "#D9869F", "bg": "#FBEDF1"},
}

# ============================================================
# 约束类事项：每个月不许超过 N 次（例如「每月最多喝 1 次奶茶」），
# 也可以设成 0 次 = 完全不碰。周期支持 天 / 周 / 月。
# ============================================================
LIMIT_PERIODS = {
    "day":   {"name": "每天", "days": 1},
    "week":  {"name": "每周", "days": 7},
    "month": {"name": "每月", "days": 30},
}

LIMIT_QUICK = [0, 1, 2, 3, 5]  # 「每次/每月最多几次」的快捷选项


def _parse_date(d):
    try:
        t = time.strptime(d, "%Y-%m-%d")
        return t
    except Exception:
        return time.localtime()


def period_key(date_str=None, period="month"):
    """把某天归到它所属的周期里，返回 (周期标识, 周期中文名, 周期起止)。

    天：2026-11-16
    周：按周一开始，2026-W46
    月：2026-11
    """
    t = _parse_date(date_str) if date_str else time.localtime()
    y, m, d = t.tm_year, t.tm_mon, t.tm_mday
    if period == "day":
        key = f"{y}-{m:02d}-{d:02d}"
        return key, f"{y}年{m}月{d}日", (key, key)
    if period == "week":
        # 归到本周周一
        wd = time.localtime(time.mktime((y, m, d, 0, 0, 0, 0, 0, -1))).tm_wday  # 0=周一
        monday = time.localtime(time.mktime((y, m, d, 0, 0, 0, 0, 0, -1)) - wd * 86400)
        sunday = time.localtime(time.mktime((monday.tm_year, monday.tm_mon, monday.tm_mday,
                                             0, 0, 0, 0, 0, -1)) + 6 * 86400)
        ks = f"{monday.tm_year}-{monday.tm_mon:02d}-{monday.tm_mday:02d}"
        ke = f"{sunday.tm_year}-{sunday.tm_mon:02d}-{sunday.tm_mday:02d}"
        iso_week = time.strftime("%V", monday)
        return ks, f"{monday.tm_mon}/{monday.tm_mday}–{sunday.tm_mon}/{sunday.tm_mday}", (ks, ke)
    # month
    key = f"{y}-{m:02d}"
    return key, f"{y}年{m}月", (key + "-01", key + "-31")


def limit_usage(item, date_str=None):
    """返回 (本期已用次数, 周期标识, 周期中文名, 本期限额)。"""
    period = item.get("limitPeriod", "month")
    limit = int(item.get("limitCount", 1) or 0)
    key, label, _ = period_key(date_str, period)
    # usages: {"2026-11": [时间戳, ...], ...}
    usages = item.get("limitUsages", {})
    if isinstance(usages, dict):
        used = len(usages.get(key, []) or [])
    else:
        used = 0
    return used, key, label, limit


def limit_left(item, date_str=None):
    used, key, label, limit = limit_usage(item, date_str)
    return max(0, limit - used), used, key, label, limit


def period_progress(item, date_str=None):
    """本期已经过去了多少（0~1），用来给「还剩多少天」找个参照。"""
    period = item.get("limitPeriod", "month")
    t = time.localtime()
    if period == "day":
        return 1.0
    if period == "week":
        wd = t.tm_wday  # 0=周一
        return min(1.0, (wd + t.tm_hour / 24.0) / 7.0)
    # 本月
    import calendar
    days = calendar.monthrange(t.tm_year, t.tm_mon)[1]
    return min(1.0, ((t.tm_mday - 1) + t.tm_hour / 24.0) / days)


HABIT_CATS = {
    "food":  {"name": "饮食", "color": "#D59A5C", "bg": "#FAF1E6"},
    "game":  {"name": "游戏", "color": "#9884C7", "bg": "#F1EDFA"},
    "study": {"name": "学习", "color": "#6E9DD1", "bg": "#EAF1FA"},
    "sport": {"name": "运动", "color": "#4FB98A", "bg": "#E8F5EF"},
}

# 四象限（重要 × 紧急）：key = (important, urgent)
# 布局顺序：左上=重要且紧急，右上=重要不紧急，左下=不重要但紧急，右下=不重要不紧急
# 四色降饱和：q1 暖红（唯一强调状态色）、q2 主色、q3 琥珀、q4 中性灰
QUADRANTS = {
    "q1": {"name": "重要且紧急",   "color": "#D86A63", "bg": "#FBEDEA", "important": True,  "urgent": True},
    "q2": {"name": "重要不紧急",   "color": "#34B892", "bg": "#E4F5EE", "important": True,  "urgent": False},
    "q3": {"name": "不重要但紧急", "color": "#D59A5C", "bg": "#FAF1E6", "important": False, "urgent": True},
    "q4": {"name": "不重要不紧急", "color": "#93A2AB", "bg": "#F1F4F6", "important": False, "urgent": False},
}
QUADRANT_ORDER = ["q1", "q2", "q3", "q4"]  # 2x2 网格：左→右、上→下


def quadrant_of(item):
    """由 important/urgent 字段反推象限；旧数据没有这两个字段时默认 q2（重要不紧急）"""
    imp = item.get("important", True)
    urg = item.get("urgent", False)
    for k in QUADRANT_ORDER:
        q = QUADRANTS[k]
        if q["important"] == bool(imp) and q["urgent"] == bool(urg):
            return k
    return "q2"

TAG_COLORS = ["#D59A5C", "#D9869F", "#6E9DD1", "#4FB98A", "#9884C7",
              "#DE9BB0", "#D9A666", "#7BA6CE", "#C5A55E", "#C97F86"]

BUTTON_COLORS = ["#34B892", "#4FB98A", "#6E9DD1", "#7BA6CE", "#9884C7",
                 "#D9869F", "#D59A5C", "#C97F86", "#4AAFA6", "#8B9AA3",
                 "#C08A4E", "#569E7A"]

DEFAULT_BTN_COLORS = {
    "done":    "#34B892",
    "edit":    "#6E9DD1",
    "del":     "#C97F86",
    "pin":     "#D59A5C",
    "checkin": "#4FB98A",
}

FONT_PRESETS = {
    "system": {"name": "系统默认",   "family": None},
    "yahei":  {"name": "微软雅黑",   "family": "Microsoft YaHei"},
    "simhei": {"name": "黑体",       "family": "SimHei"},
    "simsun": {"name": "宋体",       "family": "SimSun"},
    "kaiti":  {"name": "楷体",       "family": "KaiTi"},
    "arial":  {"name": "Arial",      "family": "Arial"},
    "comic":  {"name": "Comic Sans", "family": "Comic Sans MS"},
}

UNITS = {"year": "年", "month": "个月", "day": "天", "hour": "小时"}
WDAY = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"]
WSHORT = ["", "一", "二", "三", "四", "五", "六", "日"]
TRASH_LIMIT = 5
TRASH_TTL_DAYS = 30   # 回收站自动清理：超过 30 天的项启动时清除


def purge_expired_trash(items):
    """按 deletedAt 清掉过期项，返回被清除的数量。兼容没有 deletedAt 的老数据。"""
    if not items:
        return 0
    cutoff = int(time.time() * 1000) - TRASH_TTL_DAYS * 86400 * 1000
    kept = []
    removed = 0
    for x in items:
        ts = x.get("deletedAt") if isinstance(x, dict) else None
        try:
            ts = int(ts)
        except Exception:
            ts = None
        if ts is not None and ts < cutoff:
            removed += 1
        else:
            kept.append(x)
    items[:] = kept
    return removed


def _probe_writable(d: Path) -> bool:
    """真正写一次再删掉，确认这个目录在安卓/沙盒里可用"""
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write_probe"
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        probe.unlink()
        return True
    except Exception:
        return False


def _pick_data_dir() -> Path:
    """
    数据目录候选（按可靠性排序）：
    1. FLET_APP_STORAGE_DATA —— Flet 安卓/iOS 运行时给出的「应用私有目录」，
       无需任何存储权限，卸载前一直都在，是手机上唯一 100% 可靠的位置；
    2. FLET_APP_STORAGE_CACHE —— 同上的缓存目录，兜底；
    3. 用户主目录 ~/.qingji —— 桌面版沿用旧路径，老数据无缝迁移；
    4. 当前工作目录 / 临时目录 —— 最后的兜底，保证不会因为路径不可写而崩。
    """
    candidates = []
    # Flet 在安卓/iOS 上给的私有目录是最可靠的位置，必须优先于 CWD 便携目录，
    # 否则手机端会写进不可持久化的当前目录，卸载/清缓存就丢数据。
    for env_name in ("FLET_APP_STORAGE_DATA", "FLET_APP_STORAGE_CACHE"):
        v = os.environ.get(env_name)
        if not v:
            continue
        d = Path(v)
        if env_name == "FLET_APP_STORAGE_DATA" and _probe_writable(d):
            print(f"[轻记] 数据目录（应用私有）: {d}")
            return d
        candidates.append(d)

    # 打包版：数据优先放 exe 同级的 .qingji_data（整个文件夹拷走，数据跟着走）；
    # 源码运行：沿用当前工作目录，保持开发时行为不变。
    base = _app_dir() if getattr(sys, "frozen", False) else Path(os.path.abspath("."))
    portable = base / ".qingji_data"
    if _probe_writable(portable):
        print(f"[轻记] 数据目录（便携）: {portable}")
        return portable

    # 安装到 Program Files 等只读目录时，退到用户专属数据目录
    if getattr(sys, "frozen", False):
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "轻记" / "data")
    try:
        candidates.append(Path.home() / ".qingji")
    except Exception:
        pass
    candidates.append(Path(os.path.abspath(".")) / ".qingji_data")
    candidates.append(Path(tempfile.gettempdir()) / "qingji_data")

    for d in candidates:
        if _probe_writable(d):
            print(f"[轻记] 数据目录: {d}")
            return d
    return Path(tempfile.gettempdir()) / "qingji_data"


DATA_DIR = _pick_data_dir()
DATA_FILE = DATA_DIR / "qingji_data.json"
CUSTOM_MASCOT_DIR = DATA_DIR / "mascots"
CUSTOM_FONT_DIR = DATA_DIR / "fonts"


def _migrate_legacy_data(chosen: Path):
    """当前数据目录还没有数据时，把旧目录里的数据接过来。

    背景：主目录 ~/.qingji 在部分环境里写不进去，程序会退到项目下的
    .qingji_data。但这会让之前存在 ~/.qingji 的事项“凭空消失”。这里在
    目标文件不存在时做一次只读导入（原文件不动），避免用户以为数据丢了。
    """
    target = chosen / "qingji_data.json"
    try:
        if target.exists():
            return
    except Exception:
        return

    candidates = []
    try:
        candidates.append(Path.home() / ".qingji")
    except Exception:
        pass
    try:
        candidates.append(Path(os.path.abspath(".")) / ".qingji_data")
    except Exception:
        pass

    for d in candidates:
        try:
            if d == chosen:
                continue
            src = d / "qingji_data.json"
            if not src.exists():
                continue
            text = src.read_text(encoding="utf-8")
            if not json.loads(text).get("items"):
                continue
            chosen.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            print(f"[轻记] 已从旧目录导入数据: {src}")
            return
        except Exception as e:
            print(f"[轻记] 导入旧数据失败 {d}: {e}")


_migrate_legacy_data(DATA_DIR)


# ============================================================
# 储存权限 & 导出的备份文件
# ============================================================
# Flet 0.24 的权限枚举（flet_core.permission_handler.PermissionType）。
# STORAGE 在 Android 11+ 映射到 MANAGE_EXTERNAL_STORAGE，Android 10 及以下
# 映射到 READ/WRITE_EXTERNAL_STORAGE；MEDIA_LIBRARY 是 iOS 的相册/文件权限。
STORAGE_PERMISSIONS = ["STORAGE", "MEDIA_LIBRARY"]


def _perm_enum(name):
    return getattr(ft.PermissionType, name, None)


def storage_permission_state(handler) -> str:
    """返回 "granted" / "pending" / "unsupported"。handler 为 None 表示当前端不支持。"""
    if handler is None:
        return "unsupported"
    granted = ft.PermissionStatus.GRANTED
    for name in STORAGE_PERMISSIONS:
        perm = _perm_enum(name)
        if perm is None:
            continue
        try:
            if handler.check_permission(perm) == granted:
                return "granted"
        except Exception:
            continue
    return "pending"


def request_storage_permission_sync(handler):
    """同步版（用于 on_click 回调）：返回 (是否拿到, 最后一次状态)。

    PERMANENTLY_DENIED 时调用 open_app_settings 直接把用户带到系统设置页。
    """
    if handler is None:
        return False, "unsupported"
    granted = ft.PermissionStatus.GRANTED
    last = None
    for name in STORAGE_PERMISSIONS:
        perm = _perm_enum(name)
        if perm is None:
            continue
        try:
            st = handler.check_permission(perm)
            if st != granted:
                st = handler.request_permission(perm)
            last = st
            if st == granted:
                return True, st
        except Exception as e:
            print(f"申请 {name} 权限失败: {e}")
            last = None
    if last == ft.PermissionStatus.PERMANENTLY_DENIED:
        try:
            handler.open_app_settings()
        except Exception as e:
            print(f"打开系统设置失败: {e}")
    return False, last


def open_app_settings(handler):
    if handler is None:
        return False
    try:
        return handler.open_app_settings()
    except Exception as e:
        print(f"打开系统设置失败: {e}")
        return False


def _export_dir():
    """备份文件的落盘目录。

    安卓：优先 /storage/emulated/0/Download —— 就是手机自带的"下载"文件夹，
         连上电脑、用文件管理器都能直接看到（需要储存权限）；
         写不进去（没授权 / 分区不存在）就退回 App 专属外部目录。
    桌面：数据目录旁边的"导出备份"。
    """
    candidates = []
    if os.path.isdir("/storage/emulated/0") or os.environ.get("ANDROID_DATA"):
        candidates.append(Path("/storage/emulated/0/Download"))
        ext = os.environ.get("EXTERNAL_STORAGE")
        if ext:
            candidates.append(Path(ext) / "Download")
            candidates.append(Path(ext) / "Documents")
    candidates.append(DATA_DIR / "导出备份")
    for d in candidates:
        if _probe_writable(d):
            return d
    return DATA_DIR


def write_backup_file(payload: str):
    """把备份 JSON 写成文件，返回路径；失败返回 None。"""
    try:
        d = _export_dir()
        d.mkdir(parents=True, exist_ok=True)
        name = "轻记备份_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
        path = d / name
        with open(path, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        return str(path)
    except Exception as e:
        print(f"写出备份文件失败: {e}")
        return None


# 保存到文件后，再往 Flutter 的 shared_preferences 里镜像一份（安卓上独立于文件的第二条通道）
SAVE_HOOK = {"fn": None}


BACKUP_FILE = None      # 运行时确定：DATA_DIR / "backup.json"


def _read_json(p):
    with open(p, "r", encoding="utf-8-sig") as f:
        data = json.load(f)
    # 结构校验：JSON 合法但形状不对（比如被别的程序覆盖成 [] 或 {"x":1}）
    # 也算损坏，否则 to_dict/from_dict 会在后面AttributeError崩溃。
    if not isinstance(data, dict):
        raise ValueError("数据结构不是对象")
    if not isinstance(data.get("items", []), list):
        raise ValueError("items 字段损坏")
    return data


def _quarantine_bad_file(p):
    """把损坏文件改名留档，避免下次启动反复读同一个坏文件。"""
    try:
        bad = p.with_name(p.stem + ".broken-" +
                          datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
        p.replace(bad)
        print(f"[轻记] 坏文件已保留为 {bad.name}")
    except Exception:
        pass


def load_state():
    """读数据；主文件坏了就退回上一版备份，再坏就留一份坏文件并新建。"""
    global BACKUP_FILE
    try:
        BACKUP_FILE = DATA_DIR / "backup.json"
    except Exception:
        pass
    if DATA_FILE.exists():
        try:
            return _read_json(DATA_FILE)
        except Exception as e:
            print(f"读取数据失败: {e}")
            _quarantine_bad_file(DATA_FILE)
    # 主文件坏 / 不存在 → 退回备份（备份同样做结构校验）
    try:
        if BACKUP_FILE and Path(BACKUP_FILE).exists():
            data = _read_json(BACKUP_FILE)
            print("[轻记] 已从备份恢复数据")
            # 用备份内容修复主文件，让下次启动回到正常路径
            try:
                save_state(data)
            except Exception:
                pass
            return data
    except Exception as e:
        print(f"读取备份失败: {e}")
        _quarantine_bad_file(Path(BACKUP_FILE)) if BACKUP_FILE else None
    return None


def save_state(state):
    payload = None
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state, ensure_ascii=False, indent=2)
        # 留一版备份：只在“当前文件本身是好的 JSON”时才覆盖备份
        try:
            if BACKUP_FILE and DATA_FILE.exists():
                text = DATA_FILE.read_text(encoding="utf-8")
                json.loads(text)
                Path(BACKUP_FILE).write_text(text, encoding="utf-8")
        except Exception:
            pass
        tmp = DATA_FILE.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, DATA_FILE)  # 原子替换，断电也不会写出半个文件
    except Exception as e:
        print(f"保存数据失败: {e}")
    if payload:
        try:
            if SAVE_HOOK["fn"]:
                SAVE_HOOK["fn"](payload)
        except Exception as e:
            print(f"镜像保存失败: {e}")


def uid():
    return f"i{int(time.time() * 1000)}{random.randint(1000, 9999)}"


def today_str():
    t = time.localtime()
    return f"{t.tm_year}-{t.tm_mon:02d}-{t.tm_mday:02d}"


def today_dow():
    return time.localtime().tm_wday + 1


def add_duration(date_str, num, unit):
    import calendar as _cal
    y, m, d = map(int, date_str.split("-"))
    if unit == "day":
        t = time.mktime((y, m, d, 0, 0, 0, 0, 0, -1)) + num * 86400
        lt = time.localtime(t)
        return f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}"
    if unit == "month":
        m2 = m + num
        y2 = y + (m2 - 1) // 12
        m2 = (m2 - 1) % 12 + 1
        # 月末要夹取，否则 1-31 加一个月会得到不存在的 2-31
        d2 = min(d, _cal.monthrange(y2, m2)[1])
        return f"{y2}-{m2:02d}-{d2:02d}"
    if unit == "year":
        d2 = min(d, _cal.monthrange(y + num, m)[1])
        return f"{y + num}-{m:02d}-{d2:02d}"
    if unit == "hour":
        return add_duration(date_str, max(1, num // 24), "day")
    return date_str


def days_between(d1, d2):
    try:
        t1 = time.mktime(time.strptime(d1, "%Y-%m-%d"))
        t2 = time.mktime(time.strptime(d2, "%Y-%m-%d"))
        return int((t2 - t1) / 86400)
    except Exception:
        return 0


def parse_remind(s):
    """把「2026-11-18 14:30」（也容忍只写时间）解析成 datetime，失败返回 None。"""
    if not s:
        return None
    s = str(s).strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M",
                "%m-%d %H:%M", "%H:%M"):
        try:
            dt = datetime.strptime(s, fmt)
        except Exception:
            continue
        now = datetime.now()
        if fmt == "%m-%d %H:%M":
            dt = dt.replace(year=now.year)
        elif fmt == "%H:%M":
            dt = now.replace(hour=dt.hour, minute=dt.minute, second=0, microsecond=0)
            # 只写时间的提醒：今天这个点已经过了就顺延到明天，
            # 否则保存即过期，永远不触发。
            if dt <= now:
                dt += timedelta(days=1)
        return dt
    return None


class AppState:
    def __init__(self):
        self.items = []
        self.trash = []
        self.tags = []
        self.theme = "paper_ink"
        self.theme_migrated = True
        self.mono_mascot_migrated = False  # 兼容旧字段，不再参与迁移
        self.theme_before_nailong = None  # 兼容旧字段：主题与桌宠已解耦
        self.custom_color_before_nailong = ""
        self.active_theme_before_nailong = ""
        self.btn_colors = dict(DEFAULT_BTN_COLORS)
        self.font = "system"
        self.mascot = ""          # 默认不显示桌宠，用户自己选爱莉或奶龙
        self.remind_front = True
        self.sys_toast = True
        self.bubble_pos = "br"
        self.bubble_size = "m"
        self.bubble_mascot = "l"
        self.bubble_keep = 60
        self.bubble_keys = {"done": "a", "snooze": "d", "dismiss": "k"}
        self.custom_color = ""
        self.font_path = ""
        self.font_name = ""
        self.my_mascots = []
        # 自定义主题：用户保存的完整方案（颜色 + 桌宠 + 弹窗）
        self.my_themes = []
        self.active_theme_id = ""
        self.popup_accent = ""
        self.popup_title = ""
        self.popup_bg = ""
        self.bubble_accent = ""
        self.bubble_bg = ""
        self.mascot_pos = "br"
        self.mascot_hidden = True
        self.mascot_love = 0
        self.pet_mode = False   # 默认从主界面启动；桌面桌宠由用户主动拉起（独立奶龙进程）
        self.onboarded = False
        self.pet_x = -1
        self.pet_y = -1
        self.ui_size = "m"
        # 按钮/胶囊字号档位：s=0.92 / m=1.0（默认）/ l=1.12 / xl=1.24
        self.btn_scale = "m"
        self.grid_cols = 1
        self.last_quadrant = ""   # 上次放大的象限（今日页优先展示），空=用宫格
        self.portrait = False     # 竖屏贴边模式（像 QQ 贴左边、鼠标靠近滑出）
        self.killfeed = True        # 完成时的击杀反馈（独立透明窗）
        self.killfeed_sound = True  # 击杀反馈音效
        # 专注模式（番茄钟）
        self.focus_min = 25         # 专注时长（分钟）
        self.break_min = 5          # 休息时长（分钟）
        self.focus_sound = True     # 结束提示音
        self.disconnect_on_focus_done = False  # 专注完成后自动断网（默认关，需管理员）
        self.focus_session = None   # 当前会话 dict 或 None
        self.focus_records = []     # 完成/中断记录
        # 应用名单管控（全局共享一份，约束与专注都读它）
        self.app_whitelist = []     # 白名单：进程名（小写，不含 .exe）
        self.app_blacklist = []     # 黑名单：进程名
        self.app_guard_on = False   # 约束黑名单强制拦截总开关
        self.focus_app_check = False  # 专注期间检查名单（只提醒记违规，不关应用）
        self.focus_violations = 0   # 当前专注会话的违规次数
        # AI 监督（OpenAI 兼容接口，用户自填 Key；纯标准库调用）
        self.ai_base_url = "https://api.deepseek.com"
        self.ai_api_key = ""
        self.ai_model = "deepseek-chat"
        self.ai_preset = ""         # 选中的 AI 服务商预设名
        self.focus_goal = ""        # 当前专注/约束目标，AI 判断与复盘的依据
        self.ai_supervise = False   # 专注/约束期间让 AI 监督分心
        self.ai_review = False      # 结束后 AI 复盘点评
        self.last_review = ""       # 最近一次 AI 点评（专注页展示）
        # 课表：课程列表（独立数据，不与事项混淆）
        self.courses = []
        self.schedule_term = ""     # 学期名（如 2026秋）

    def to_dict(self):
        return {
            "items": self.items,
            "trash": self.trash,
            "tags": self.tags,
            "theme": self.theme,
            "theme_migrated": getattr(self, "theme_migrated", False),
            "mono_mascot_migrated": getattr(self, "mono_mascot_migrated", False),
            "theme_before_nailong": getattr(self, "theme_before_nailong", None),
            "custom_color_before_nailong": getattr(self, "custom_color_before_nailong", ""),
            "active_theme_before_nailong": getattr(self, "active_theme_before_nailong", ""),
            "btn_colors": self.btn_colors,
            "font": self.font,
            "mascot": self.mascot,
            "remind_front": self.remind_front,
            "sys_toast": self.sys_toast,
            "bubble_pos": self.bubble_pos,
            "bubble_size": self.bubble_size,
            "bubble_mascot": self.bubble_mascot,
            "bubble_keep": self.bubble_keep,
            "bubble_keys": self.bubble_keys,
            "custom_color": self.custom_color,
            "font_path": self.font_path,
            "font_name": self.font_name,
            "my_mascots": self.my_mascots,
            "my_themes": self.my_themes,
            "active_theme_id": self.active_theme_id,
            "popup_accent": self.popup_accent,
            "popup_title": self.popup_title,
            "popup_bg": self.popup_bg,
            "bubble_accent": self.bubble_accent,
            "bubble_bg": self.bubble_bg,
            "mascot_pos": self.mascot_pos,
            "mascot_hidden": self.mascot_hidden,
            "mascot_love": self.mascot_love,
            "pet_mode": self.pet_mode,
            "onboarded": self.onboarded,
            "pet_x": self.pet_x,
            "pet_y": self.pet_y,
            "ui_size": self.ui_size,
            "btn_scale": self.btn_scale,
            "grid_cols": self.grid_cols,
            "last_quadrant": self.last_quadrant,
            "portrait": self.portrait,
            "killfeed": self.killfeed,
            "killfeed_sound": self.killfeed_sound,
            "focus_min": self.focus_min,
            "break_min": self.break_min,
            "focus_sound": self.focus_sound,
            "disconnect_on_focus_done": getattr(self, "disconnect_on_focus_done", False),
            "focus_session": self.focus_session,
            "focus_records": self.focus_records,
            "app_whitelist": self.app_whitelist,
            "app_blacklist": self.app_blacklist,
            "app_guard_on": self.app_guard_on,
            "focus_app_check": self.focus_app_check,
            "focus_violations": self.focus_violations,
            "ai_base_url": self.ai_base_url,
            "ai_api_key": self.ai_api_key,
            "ai_model": self.ai_model,
            "ai_preset": self.ai_preset,
            "focus_goal": self.focus_goal,
            "ai_supervise": self.ai_supervise,
            "ai_review": self.ai_review,
            "last_review": self.last_review,
            "courses": self.courses,
            "schedule_term": self.schedule_term,
        }

    def from_dict(self, d):
        if not isinstance(d, dict):
            return
        # 手改/第三方写入的数据可能不是列表或含非 dict 元素，先过滤再落内存
        _items = d.get("items")
        self.items = ([x for x in _items if isinstance(x, dict)]
                      if isinstance(_items, list) else [])
        _trash = d.get("trash")
        self.trash = ([x for x in _trash if isinstance(x, dict)]
                      if isinstance(_trash, list) else [])[:TRASH_LIMIT]
        # 旧数据迁移：补上重要/紧急字段；修正历史被误永久完成的习惯/约束
        for it in self.items + self.trash:
            it.setdefault("important", True)
            it.setdefault("urgent", False)
            if it.get("type") in ("habit", "limit") and it.get("done") \
                    and it.get("checkinDays"):
                it["done"] = False
                it.pop("doneAt", None)
        self.tags = d.get("tags", [])
        # v3.4 起只保留 A/B/C 三套新主题；旧主题一律迁移到宣纸清单。
        _raw_theme = d.get("theme", "paper_ink")
        self.theme = _raw_theme if _raw_theme in THEMES else "paper_ink"
        self.theme_migrated = True
        self.mono_mascot_migrated = False
        self._mono_migrated_now = False
        self.theme_before_nailong = None
        self.custom_color_before_nailong = ""
        self.active_theme_before_nailong = ""
        bc = d.get("btn_colors") or {}
        self.btn_colors = dict(DEFAULT_BTN_COLORS)
        self.btn_colors.update(bc)
        f = d.get("font", "system")
        if f not in FONT_PRESETS:
            f = "system"
        self.font = f
        m = d.get("mascot", "")
        # 只保留爱莉希雅与奶龙；旧的小墨/自定义形象一律视为未选择。
        self.mascot = m if isinstance(m, str) and m in MASCOT_NAMES else ""
        self.remind_front = bool(d.get("remind_front", True))
        self.sys_toast = bool(d.get("sys_toast", True))
        self.bubble_pos = d.get("bubble_pos", "br") if d.get("bubble_pos") in (
            "br", "bl", "tr", "tl") else "br"
        self.bubble_size = d.get("bubble_size", "m") if d.get("bubble_size") in (
            "s", "m", "l") else "m"
        self.bubble_mascot = d.get("bubble_mascot", "l") if d.get("bubble_mascot") in (
            "off", "s", "m", "l") else "l"
        try:
            self.bubble_keep = int(d.get("bubble_keep", 60))
        except Exception:
            self.bubble_keep = 60
        keys = d.get("bubble_keys") or {}
        self.bubble_keys = {"done": "a", "snooze": "d", "dismiss": "k"}
        for k in ("done", "snooze", "dismiss"):
            v = str(keys.get(k, "") or "").strip().lower()
            if v and len(v) <= 24 and all(c.isalnum() or c == "+" for c in v):
                self.bubble_keys[k] = v
        # 旧自定义主色属于旧主题体系，统一清掉
        self.custom_color = ""
        self.font_path = str(d.get("font_path", "") or "")
        self.font_name = str(d.get("font_name", "") or "")
        self.my_mascots = []
        # 自定义主题：旧实现每次启动都清空，导致保存的主题重启即丢，与 to_dict 不一致。
        # 这里恢复并做结构清洗，不合法条目丢弃，避免坏数据把外观页拖崩。
        self.my_themes = []
        for t in (d.get("my_themes") or []):
            if not isinstance(t, dict):
                continue
            name = str(t.get("name") or "").strip()
            if not name:
                continue
            item = dict(t)
            item["name"] = name[:24]
            item["id"] = str(item.get("id") or "").strip()
            if not item["id"]:
                item["id"] = f"t{int(time.time() * 1000)}{random.randint(1000, 9999)}"
            self.my_themes.append(item)
        _atid = str(d.get("active_theme_id") or "").strip()
        self.active_theme_id = _atid if any(
            str(t.get("id")) == _atid for t in self.my_themes) else ""
        for attr, key in (("popup_accent", "popup_accent"),
                          ("popup_bg", "popup_bg"),
                          ("bubble_accent", "bubble_accent"),
                          ("bubble_bg", "bubble_bg")):
            v = str(d.get(key, "") or "").strip()
            setattr(self, attr, v if _is_hex(v) else "")
        self.popup_title = str(d.get("popup_title", "") or "")[:24]
        self.mascot_pos = d.get("mascot_pos", "br") if d.get("mascot_pos") in (
            "br", "bl", "tr", "tl") else "br"
        self.mascot_hidden = True if not self.mascot else bool(d.get("mascot_hidden", False))
        self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图
        self.onboarded = bool(d.get("onboarded", False))
        try:
            self.pet_x = int(d.get("pet_x", -1))
            self.pet_y = int(d.get("pet_y", -1))
        except Exception:
            self.pet_x, self.pet_y = -1, -1
        try:
            self.mascot_love = int(d.get("mascot_love", 0))
        except Exception:
            self.mascot_love = 0
        self.ui_size = d.get("ui_size", "m") if d.get("ui_size") in (
            "s", "m", "l") else "m"
        _bs = str(d.get("btn_scale", "m") or "m")
        self.btn_scale = _bs if _bs in BTN_SCALE_PRESETS else "m"
        gc = d.get("grid_cols", 1)
        try:
            gc = int(gc)
        except Exception:
            gc = 1
        if gc < 1 or gc > 4:
            gc = 1
        self.grid_cols = gc
        lq = str(d.get("last_quadrant", "") or "")
        self.last_quadrant = lq if lq in QUADRANT_ORDER else ""
        self.portrait = bool(d.get("portrait", False))
        self.killfeed = bool(d.get("killfeed", True))
        self.killfeed_sound = bool(d.get("killfeed_sound", True))
        # 专注模式：全部带默认值，旧数据文件没有这些字段也能安全读取
        try:
            self.focus_min = max(1, min(240, int(d.get("focus_min", 25))))
        except Exception:
            self.focus_min = 25
        try:
            self.break_min = max(1, min(240, int(d.get("break_min", 5))))
        except Exception:
            self.break_min = 5
        self.focus_sound = bool(d.get("focus_sound", True))
        self.disconnect_on_focus_done = bool(d.get("disconnect_on_focus_done", False))
        _sess = d.get("focus_session")
        self.focus_session = _sess if isinstance(_sess, dict) and _sess.get("status") in (
            "running", "paused") else None
        _recs = d.get("focus_records")
        self.focus_records = [r for r in (_recs or [])
                              if isinstance(r, dict) and "end" in r][-500:]
        # 应用名单：去重 + 规范化，旧数据缺字段时为空
        try:
            import app_guard as _ag
            self.app_whitelist = list(dict.fromkeys(
                _ag.normalize(x) for x in (d.get("app_whitelist") or [])
                if _ag.normalize(x)))[:200]
            self.app_blacklist = list(dict.fromkeys(
                _ag.normalize(x) for x in (d.get("app_blacklist") or [])
                if _ag.normalize(x)))[:200]
        except Exception:
            self.app_whitelist = []
            self.app_blacklist = []
        self.app_guard_on = bool(d.get("app_guard_on", False))
        self.focus_app_check = bool(d.get("focus_app_check", False))
        try:
            self.focus_violations = max(0, int(d.get("focus_violations", 0)))
        except Exception:
            self.focus_violations = 0
        # AI 配置：旧数据缺字段用默认值，Key 只在本地 JSON，不上传
        self.ai_base_url = str(d.get("ai_base_url") or "https://api.deepseek.com").strip()
        self.ai_api_key = str(d.get("ai_api_key") or "").strip()
        self.ai_model = str(d.get("ai_model") or "deepseek-chat").strip()
        self.ai_preset = str(d.get("ai_preset") or "").strip()
        self.focus_goal = str(d.get("focus_goal") or "")
        self.ai_supervise = bool(d.get("ai_supervise", False))
        self.ai_review = bool(d.get("ai_review", False))
        self.last_review = str(d.get("last_review") or "")[:500]
        # 课表：规范化每条课程，旧数据无该字段时为空
        try:
            import course as _course
            self.courses = _course.dedup(d.get("courses") or [])
        except Exception:
            self.courses = []
        self.schedule_term = str(d.get("schedule_term") or "")
        # 主题与桌宠完全解耦：不再因为奶龙形象偷偷改回旧主题

    def save(self):
        save_state(self.to_dict())

    def find_tag(self, tid):
        for t in self.tags:
            if t["id"] == tid:
                return t
        return None


# ==================== UI BLOCK START ====================
# UI_SCALE：全屏/大窗口时整体等比放大字号与按钮。620 宽的设计稿为 1.0，
# 小窗完全不变；窗口越大放大越多（上限 1.8，避免控件溢出）。
UI_SCALE = 1.0

# 按钮/胶囊字号额外缩放：用户在「设置 → 界面 → 按钮字号」里可以调。
# 单独一个字典是为了让闭包里的 btxt() 能实时读到最新值，不用 global。
BTN_SCALE_REF = {"v": 1.0}
BTN_SCALE_PRESETS = {"s": 0.92, "m": 1.0, "l": 1.12, "xl": 1.24}
BTN_SCALE_LABELS = {"s": "小", "m": "标准", "l": "大", "xl": "特大"}

def sc(v):
    """按当前 UI 缩放系数换算尺寸（像素）。UI_SCALE=1 时原样返回。"""
    return max(1, int(round(v * UI_SCALE)))

WIN_W, WIN_H = 620, 360          # 设计尺寸（逻辑像素）
STRIP_H = 30                     # 顶部拖拽条
SIDE_W = 92                      # 左侧导航栏
RIDE_W = 78                      # 右侧圆钮区
PANEL_PAD = 12
SHEET_TOP = 52
DOCK_W = 42
DOCK_H = 166
# 竖屏贴边模式（像 QQ 贴屏幕左边）：布局常量 + 贴边手感参数
PORTRAIT = False                 # 当前是否竖屏模式（由 fit 保持，切换时赋值）
P_NAV_H = 44                     # 竖屏顶部横排导航高度
P_DOCK_H = 54                    # 竖屏底部圆钮条高度
P_PEEK = 10                      # 收起时露出屏幕左缘的像素（QQ 式细边）
P_WAKE = 8                       # 鼠标进入左缘多少像素内触发滑出
P_WAKE_Y = 220                   # 左缘触发带的纵向范围（从顶部往下）

# 下面这些由 fit() 按真实视口重算：窗口多大，界面就铺多大，不留白边
BODY_W, BODY_H = WIN_W, WIN_H - STRIP_H
PANEL_W = BODY_W - SIDE_W - RIDE_W
PANEL_H = BODY_H - 12
INNER_W = PANEL_W - 2 * PANEL_PAD
INNER_H = PANEL_H - 2 * PANEL_PAD
ROW_W = INNER_W
ROW_INNER_W = ROW_W - 22
SHEET_W = WIN_W
SHEET_H = WIN_H - SHEET_TOP
SHEET_INNER_W = SHEET_W - 32

# 导航统一线性图标 + 同一主色；选中态由 style_nav 用主色胶囊高亮
NAV_SPEC = [
    ("today", "今日", ft.icons.CALENDAR_TODAY_OUTLINED, "#34B892"),
    ("all", "清单", ft.icons.CHECKLIST_OUTLINED, "#34B892"),
    ("goals", "目标", ft.icons.FLAG_OUTLINED, "#34B892"),
    ("focus", "专注", ft.icons.TIMER_OUTLINED, "#34B892"),
    ("course", "课表", ft.icons.SCHOOL_OUTLINED, "#34B892"),
    ("stats", "统计", ft.icons.INSIGHTS_OUTLINED, "#34B892"),
]

DOCK_SPEC = [
    ("todo", ft.icons.ADD_TASK_OUTLINED, "记个待办"),
    ("habit", ft.icons.REPEAT_OUTLINED, "养个习惯"),
    ("limit", ft.icons.BLOCK_OUTLINED, "设个约束"),
    ("contest", ft.icons.SPORTS_BASKETBALL_OUTLINED, "记比赛"),
    ("anniversary", ft.icons.FAVORITE_OUTLINED, "纪念日"),
]


def fit(w, h):
    """按真实视口重算布局尺寸。竖屏模式走纵向布局分支。"""
    global WIN_W, WIN_H, BODY_W, BODY_H, PANEL_W, PANEL_H, INNER_W, INNER_H
    global ROW_W, ROW_INNER_W, SHEET_W, SHEET_H, SHEET_INNER_W
    global SIDE_W, RIDE_W, PANEL_PAD, UI_SCALE
    global STRIP_H, SHEET_TOP, DOCK_W, DOCK_H
    try:
        w, h = int(w), int(h)
    except Exception:
        w, h = WIN_W, WIN_H
    # 竖屏固定窄窗不放大；横屏按窗口宽度等比放大（620=1.0，上限 1.8）
    UI_SCALE = 1.0 if PORTRAIT else max(1.0, min(1.8, (w or 620) / 620.0))
    if PORTRAIT:
        # 竖屏：窄而高，导航移到顶部横排、圆钮移到底部，侧栏/右栏归零让面板全宽
        # 忽略调用方传来的横屏视口尺寸（_calibrate/_on_resize 会传），一律按屏幕高度定
        try:
            import ctypes
            _sw, _sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            _sw, _sh = 1920, 1080
        WIN_W = 360
        WIN_H = max(560, min(1600, _sh - 40))
        SIDE_W = 0
        RIDE_W = 0
        PANEL_PAD = 10
        STRIP_H = 30
        SHEET_TOP = 52
        DOCK_W, DOCK_H = 42, 166
        BODY_W = WIN_W
        BODY_H = WIN_H - STRIP_H
        PANEL_W = max(260, BODY_W - 16)
        PANEL_H = max(220, BODY_H - P_NAV_H - P_DOCK_H - 16)
    else:
        # 上限只做超大屏兜底，不能小于常见全屏逻辑尺寸（1920×1080），
        # 否则 root 比真实客户区小，右侧露白、底部出屏。
        WIN_W = max(520, min(3840, w or 620))
        WIN_H = max(300, min(2160, h or 360))
        SIDE_W = sc(92)
        RIDE_W = sc(78)
        PANEL_PAD = sc(12)
        STRIP_H = sc(30)
        SHEET_TOP = sc(52)
        DOCK_W, DOCK_H = sc(42), sc(166)
        BODY_W = WIN_W
        BODY_H = WIN_H - STRIP_H
        PANEL_W = max(280, BODY_W - SIDE_W - RIDE_W)
        PANEL_H = max(220, BODY_H - sc(12))
    INNER_W = PANEL_W - 2 * PANEL_PAD
    INNER_H = PANEL_H - 2 * PANEL_PAD
    ROW_W = INNER_W
    ROW_INNER_W = ROW_W - sc(22)
    SHEET_W = WIN_W
    SHEET_H = WIN_H - SHEET_TOP
    SHEET_INNER_W = SHEET_W - sc(32)


def main(page: ft.Page):
    """轻记 · 主界面（按概念图重做的紧凑小窗）

      ┌──────────────────────────────────────────┐
      │ ● ● ●            ▬▬▬          ⚙ ◑ 🗑   │  顶条 30（可拖动）
      ├────────┬──────────────────────┬─────────┤
      │ 轻记    │                      │  ● 待办 │
      │ 把要做… │   白色面板（列表）    │  ● 习惯 │
      │ 今日    │                      │  ● 约束 │
      │ 清单    │                      │  ● 课程 │
      │ 目标    │                      │ 吉祥物  │
      │ 统计    │                      │         │
      └────────┴──────────────────────┴─────────┘
    """
    page.title = "轻记"
    page.padding = 0
    page.bgcolor = "#FFFFFF"
    page.theme_mode = ft.ThemeMode.LIGHT

    # ---------------- 无边框小窗 ----------------
    # 先把自己标成 DPI 感知：否则从本进程量到的窗口尺寸都被系统“虚拟化”过，
    # 拿它算布局会算小，内容就会被窗口裁掉。
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    try:
        page.window.title_bar_hidden = True
        page.window.title_bar_buttons_hidden = True
        page.window.maximizable = False
        page.window.width = WIN_W
        page.window.height = WIN_H
        page.window.min_width = 520
        page.window.min_height = 320
        # 不再把主窗口设为透明：开屏是独立覆盖层，主窗口保持可见即可，
        # 避免"不播开屏时 opacity 停在 0 导致整个界面（含吉祥物）看不见"。
        try:
            page.window.opacity = 1.0
        except Exception:
            pass
    except Exception as e:
        print(f"窗口设置失败: {e}")

    # 开屏动画：只在「首次正常启动」时播放。
    #  - 桌宠「打开主界面」会带 --no-splash 参数 → 不播；
    #  - 用持久化信号 splash_ever_played 保证整个安装周期只播第一次；
    #  - 不播时立刻恢复 opacity，绝不让主界面停在透明状态。
    _data_dir = _app_dir() / ".qingji_data"
    _stop_sig = _data_dir / "splash_stop"
    _ever_sig = _data_dir / "splash_ever_played"
    try:
        _data_dir.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    try:
        if _stop_sig.exists():
            _stop_sig.unlink()
    except Exception:
        pass

    _no_splash = "--no-splash" in sys.argv
    _play_splash = (not _no_splash) and (not _ever_sig.exists())
    global _splash_launched
    if _play_splash and not _splash_launched:
        _splash_launched = True
        try:
            # 先落盘「已播放过」标记，之后任何启动都不再播
            _ever_sig.write_text(str(os.getpid()), encoding="utf-8")
        except Exception:
            pass
        try:
            import threading as _th
            _th.Thread(target=_start_splash, daemon=True).start()

            def _reveal_after_splash():
                import time as _t
                stop = _stop_sig
                _t.sleep(0.35)                  # 给动画进程一点启动时间再开始等信号
                for _ in range(80):             # 最多等 8 秒，动画失败也能兜底显示
                    if stop.exists():
                        try:
                            stop.unlink()
                        except Exception:
                            pass
                        break
                    _t.sleep(0.1)
                # windowOpacity 需在页面事件循环里设 1.0 并 update_async
                async def _do_reveal():
                    try:
                        page.window.opacity = 1.0
                        await page.update_async()
                        page.window.to_front()
                    except Exception:
                        pass
                try:
                    page.run_task(_do_reveal)
                except Exception:
                    try:
                        page.window.opacity = 1.0
                        page.update()
                    except Exception:
                        pass

            _th.Thread(target=_reveal_after_splash, daemon=True).start()
        except Exception:
            try:
                page.window.opacity = 1.0
                page.update()
            except Exception:
                pass
    else:
        # 不播开屏：立即恢复主窗口可见（之前已设为 opacity=0）
        try:
            page.window.opacity = 1.0
            page.update()
        except Exception:
            pass

    # ---------------- 状态 ----------------
    state = AppState()
    loaded = load_state()
    file_existed = DATA_FILE.exists()
    if loaded:
        state.from_dict(loaded)
    # 按钮字号档位生效（默认 m=1.0）
    BTN_SCALE_REF["v"] = BTN_SCALE_PRESETS.get(
        getattr(state, "btn_scale", "m"), 1.0)
    # 回收站自动过期清理：启动时按 deletedAt 清掉超过 30 天的项
    try:
        if purge_expired_trash(state.trash):
            state.save()
            print("[轻记] 已清理回收站过期项")
    except Exception as e:
        print(f"[轻记] 回收站清理失败: {e}")
    if not state.tags:
        state.tags = [
            {"id": "t_imp", "name": "重要", "color": "#D59A5C"},
            {"id": "t_wk", "name": "工作", "color": "#6E9DD1"},
            {"id": "t_lf", "name": "生活", "color": "#4FB98A"},
        ]

    MIRROR_KEY = "qingji_state_json"

    async def _mirror_save(payload):
        try:
            await page.client_storage.set_async(MIRROR_KEY, payload)
        except Exception:
            pass

    SAVE_HOOK["fn"] = lambda p: page.run_task(_mirror_save, p)

    global PORTRAIT
    PORTRAIT = bool(getattr(state, "portrait", False))
    # 上次以竖屏退出时，模块常量仍是横屏默认值。必须在首次 build 之前
    # 先用竖屏尺寸 fit 一次，否则会拿横屏的 SIDE_W/宽高去拼竖屏 body，
    # 出现左侧栏压住标题、面板错位的现象（_portrait_boot 要等 2.2s 才纠正）。
    if PORTRAIT:
        try:
            import ctypes
            _sh0 = ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            _sh0 = 1080
        fit(360, max(560, _sh0 - 40))

    import app_guard as _ag
    import ai_client as _ai
    import course as _course

    view = {"tab": "today", "tag": None, "multi": False, "sel": set(),
            "q_zoom": state.last_quadrant or None,
            "course_mode": "grid", "course_zoom": 1.0, "course_move_id": None}
    pinned = {"v": False}
    refs = {}
    # 常驻控件不在 rebuild_all() 的重建范围内，主题切换时单独同步底色
    visual_hosts = {"root": None, "sheet": None, "sheet_close": None}
    # 应用管控：抓取倒计时与拦截冷却（内存态，不需持久化）
    guard_rt = {"capturing": False, "last_block": {}, "last_focus": {},
                "last_ai_check": {}, "pending": set()}
    # 竖屏贴边状态：shown=是否滑出，watch=轮询线程开关，last_out=鼠标离开时刻
    edge = {"shown": True, "watch": False, "last_out": 0.0, "thread": None}

    # ---------------- 主题色 / 浮窗样式 ----------------
    def active_theme():
        """当前生效的自定义主题 dict；没有则 None。"""
        if not getattr(state, "active_theme_id", ""):
            return None
        for t in (state.my_themes or []):
            if t.get("id") == state.active_theme_id:
                return t
        return None

    def apply_theme():
        t = THEMES.get(state.theme, THEMES["paper_ink"])
        ct = active_theme()
        if ct:
            # 自定义主题：主色 / 底色 / 深色都取自用户保存的方案
            primary = ct.get("primary") if _is_hex(ct.get("primary", "")) else t["primary"]
            UI["primary"] = primary
            UI["primary_soft"] = (ct.get("soft") if _is_hex(ct.get("soft", ""))
                                  else _mix_white(primary, 0.88))
            UI["primary_deep"] = (ct.get("deep") if _is_hex(ct.get("deep", ""))
                                  else t.get("deep", primary))
            UI["bg2"] = UI["primary_soft"]
            UI["bg"] = ct.get("bg") if _is_hex(ct.get("bg", "")) else t.get("bg", "#FFFFFF")
        elif state.custom_color and _is_hex(state.custom_color):
            # 用户自己填的颜色优先：主色 + 一份 12% 的浅色
            c = state.custom_color
            UI["primary"] = c
            UI["primary_soft"] = _mix_white(c, 0.88)
            UI["primary_deep"] = c
            UI["bg2"] = UI["primary_soft"]
            # 自定义主色只改强调色，底色必须回到当前主题，否则会残留上一套粉色
            UI["bg"] = t.get("bg", "#FFFFFF")
        else:
            UI["primary"] = t["primary"]
            UI["primary_soft"] = t["accent_soft"]
            UI["primary_deep"] = t.get("deep", t["primary"])
            UI["bg2"] = t["accent_soft"]
            UI["bg"] = t.get("bg", "#FFFFFF")
        # 新美术规则：面层统一纯白，文字使用主题令牌；大面积渐变取消
        UI["bg2"] = UI["bg"]
        UI["card"] = t.get("card", "#FFFFFF")
        UI["text"] = t.get("text", "#252521")
        UI["text_sub"] = t.get("text_sub", "#75736B")
        UI["text_faint"] = t.get("text_faint", "#8C8A82")
        UI["divider"] = t.get("divider", "#E4E1D7")
        page.bgcolor = UI["bg"]
        # 外层渐变和抽屉是常驻控件，必须同步改，不能只靠 rebuild_all()
        root = visual_hosts.get("root")
        if root is not None:
            root.bgcolor = UI["bg"]
            root.gradient = None
        sheet = visual_hosts.get("sheet")
        if sheet is not None:
            sheet.bgcolor = UI["card"]
        close_btn = visual_hosts.get("sheet_close")
        if close_btn is not None:
            close_btn.bgcolor = UI["primary_soft"]
        sync_visuals()

    def _clear_visual_overrides():
        """清掉完整主题写入的弹窗覆盖，让弹窗重新跟随当前主题主色。"""
        for attr in ("popup_accent", "popup_title", "popup_bg",
                     "bubble_accent", "bubble_bg"):
            setattr(state, attr, "")

    def _apply_theme_visuals(t):
        """把某个主题（内置 bundle 或自定义主题）的弹窗样式写入状态。"""
        _clear_visual_overrides()
        if not t:
            return
        for attr, key in (("popup_accent", "popup_accent"),
                          ("popup_bg", "popup_bg"),
                          ("bubble_accent", "bubble_accent"),
                          ("bubble_bg", "bubble_bg")):
            v = str(t.get(key, "") or "").strip()
            setattr(state, attr, v if _is_hex(v) else "")
        state.popup_title = str(t.get("popup_title", "") or "")[:24]

    def _restore_theme_visuals():
        """按当前激活的自定义主题恢复弹窗样式；没有就跟随主题主色。"""
        ct = active_theme()
        if ct:
            _apply_theme_visuals(ct)
        else:
            _clear_visual_overrides()

    def _sync_theme_for_mascot(k):
        """主题与桌宠彻底解耦：换形象不再偷偷改配色。"""
        return False

    def sync_visuals():
        """把当前主题/自定义主题的弹窗设置同步给子进程浮窗与完成反馈。"""
        ct = active_theme()

        def visual(key, attr, fallback=""):
            v = (ct.get(key) if ct else "") or getattr(state, attr, "") or fallback
            return v if _is_hex(str(v or "")) else ""

        POPUP_CFG["accent"] = visual("popup_accent", "popup_accent") or UI["primary"]
        POPUP_CFG["title"] = str(
            ((ct.get("popup_title") if ct else "") or state.popup_title or "")
        )[:24]
        POPUP_CFG["bg"] = visual("popup_bg", "popup_bg")
        POPUP_CFG["sound"] = bool(getattr(state, "killfeed_sound", True))
        BUBBLE_CFG["accent"] = visual("bubble_accent", "bubble_accent") or UI["primary"]
        BUBBLE_CFG["bg"] = visual("bubble_bg", "bubble_bg")
        BUBBLE_CFG.update(pos=state.bubble_pos, size=state.bubble_size,
                          mascot_size=state.bubble_mascot,
                          keep=int(state.bubble_keep or 60),
                          keys=dict(state.bubble_keys or {}))

    def register_custom_font():
        """把用户加载的字体文件注册给 Flutter；失败就算了，下次启动再试。"""
        try:
            if not state.font_path or not Path(state.font_path).exists():
                return
            fonts = dict(page.fonts or {})
            fonts[CUSTOM_FONT] = state.font_path
            page.fonts = fonts
        except Exception as e:
            print(f"字体注册失败: {e}")

    apply_theme()
    sync_visuals()
    register_custom_font()

    # ---------------- 小工具 ----------------
    def ff():
        if state.font == "custom":
            return CUSTOM_FONT
        return FONT_PRESETS.get(state.font, FONT_PRESETS["system"])["family"]

    def a(color, alpha):
        """#RRGGBB + 不透明度 -> Flet 认识的 #AARRGGBB。"""
        c = (color or "#000000").lstrip("#")
        if len(c) == 8:
            c = c[2:]
        return "#%02X%s" % (max(0, min(255, int(round(alpha * 255)))), c[:6].upper())

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    # 全局字号缩放：默认版式偏紧凑清爽（1.0=原大小）。所有 txt() 与提示统一缩小。
    FONT_SCALE = 1.0

    def txt(value, size=12, color=None, weight=None, **kw):
        # 全屏/大窗口时按 UI_SCALE 等比放大，小窗（620）保持 1.0 不变。
        return ft.Text(value, size=round(size * FONT_SCALE * UI_SCALE, 1),
                       color=color or UI["text"], weight=weight,
                       font_family=ff(), **kw)

    def btxt(value, size=10.5, color=None, weight=None, **kw):
        """按钮 / 胶囊上的文字：在全局字号之上再乘一个可调的「按钮字号」系数。

        之前 chip() 写死 size=10.5 + W_500，导致所有按钮都偏大偏粗、
        用户在外观页怎么调都没反应。现在统一走这里。
        """
        return ft.Text(value,
                       size=round(size * FONT_SCALE * UI_SCALE * BTN_SCALE_REF["v"], 1),
                       color=color or UI["text"], weight=weight,
                       font_family=ff(), **kw)

    # ---------------- 轻提示 ----------------
    toast_text = ft.Text("", size=round(10.5 * FONT_SCALE * UI_SCALE, 1), color="#FFFFFF",
                         weight=ft.FontWeight.W_500, font_family=ff())
    toast_box = ft.Container(
        content=toast_text, bgcolor=a("#1E2A25", 0.94),
        padding=ft.padding.symmetric(horizontal=14, vertical=7),
        border_radius=14,
        shadow=ft.BoxShadow(blur_radius=16, color=a("#0E3B2A", 0.25), offset=ft.Offset(0, 6)),
    )
    toast_host = ft.Container(content=toast_box, left=0, top=WIN_H - 62,
                              width=WIN_W, height=40, alignment=ft.alignment.center,
                              visible=False, ignore_interactions=True)

    def show_toast(msg):
        toast_text.value = msg
        toast_host.left = 0
        toast_host.top = WIN_H - 62
        toast_host.width = WIN_W
        toast_host.visible = True
        safe_update()

        async def hide():
            await asyncio.sleep(1.9)
            toast_host.visible = False
            safe_update()

        page.run_task(hide)

    def show_toast_threadsafe(msg):
        """后台线程里弹提示：必须回到 Flet 的事件循环，不能跨线程 update。"""
        async def _show():
            show_toast(msg)
        try:
            page.run_task(_show)
        except Exception:
            pass

    # ---------------- 每日打卡数据（习惯 / 约束共用）----------------
    def today_key():
        return datetime.now().strftime("%Y-%m-%d")

    def was_checked(it, ds):
        return ds in (it.get("checkinDays") or [])

    def set_checkin(it, ds, on):
        """ds = 'YYYY-MM-DD'；左键 on=True，右键 on=False。"""
        days = it.get("checkinDays")
        if not isinstance(days, list):
            days = []
            it["checkinDays"] = days
        if on:
            if ds not in days:
                days.append(ds)
                days.sort()
        elif ds in days:
            days.remove(ds)
        state.save()
        return on

    # ---------------- 到点提醒：只弹屏幕角落的浮窗 ----------------
    bubble_state = {"open": False, "until": 0.0}

    def bubble_busy():
        if not bubble_state["open"]:
            return False
        if time.time() > bubble_state["until"]:
            bubble_state["open"] = False
            return False
        return True

    async def _bubble_loop():
        """浮窗里点的「完成 / 稍后 / 知道了」通过一个结果文件回到主程序。"""
        while True:
            await asyncio.sleep(0.5)
            try:
                action, item_id = read_bubble_result()
                if not action:
                    continue
                bubble_state["open"] = False
                if item_id == "catchup":
                    missed = missed_reminders()
                    if action == "snooze" and missed:
                        snooze_all(missed)
                    elif missed:
                        dismiss_catchup(missed)
                    continue
                item = None
                for it in state.items:
                    if it.get("id") == item_id:
                        item = it
                        break
                if item is None:
                    continue
                if action == "done":
                    remind_done(item)
                elif action == "snooze":
                    remind_snooze(item)
            except Exception as e:
                print(f"浮窗回调出错: {e}")

    page.run_task(_bubble_loop)

    def fire_reminder(item, when):
        bubble_state["open"] = True
        # 浮窗停留时间可配到 120 秒，忙碌窗口必须覆盖它，
        # 否则旧浮窗还在、新提醒就被判重复而吞掉。
        try:
            _keep = int(getattr(state, "bubble_keep", 60) or 60)
        except Exception:
            _keep = 60
        bubble_state["until"] = time.time() + max(65, _keep + 5)
        show_bubble(item.get("title", ""), when,
                    mascot_path(state.mascot), item.get("id", ""),
                    accent=BUBBLE_CFG.get("accent") or UI["primary"])
        play_chime()
        if state.sys_toast and system_toast_allowed():
            system_toast("轻记 · 该做这件事啦", f"{item.get('title', '')}（{when}）")
        flash_taskbar()

    def remind_done(item):
        if item.get("type") in ("habit", "limit"):
            # 习惯/约束点「完成」= 今天这一格打卡，不把它永久标记完成
            set_checkin(item, today_key(), True)
            state.save()
            render_panel()
            if getattr(state, "killfeed", True):
                show_killfeed(item.get("title", "打卡成功"), UI["primary"],
                              bool(getattr(state, "killfeed_sound", True)))
        else:
            complete_with_feedback(item)

    def remind_snooze(item):
        nxt = datetime.now() + timedelta(minutes=10)
        item["remindAt"] = nxt.strftime("%Y-%m-%d %H:%M")
        item["firedAt"] = ""
        state.save()
        render_panel()

    def _due_now(it, now):
        """该提醒了吗？返回 (是否, 展示文案, 去重键)。"""
        fired = str(it.get("firedAt") or "")
        t = it.get("type")
        if t in ("habit", "course", "limit"):
            # 习惯/约束：今天已经打卡就不再定点催了
            if t in ("habit", "limit") and was_checked(it, now.strftime("%Y-%m-%d")):
                return False, "", ""
            hm = (it.get("reminderTime") or "").strip()
            if not hm:
                return False, "", ""
            try:
                hh, mm = [int(x) for x in hm.split(":")[:2]]
            except Exception:
                return False, "", ""
            if not (0 <= hh < 24 and 0 <= mm < 60):
                return False, "", ""
            if t == "course":
                wds = [int(x) for x in (it.get("weekdays") or []) if str(x).isdigit()]
                if wds and now.isoweekday() not in wds:
                    return False, "", ""
            target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            delta = (now - target).total_seconds()
            key = now.strftime("%Y-%m-%d") + " " + hm
            if 0 <= delta < 90 and fired != key:
                when = (f"每天 {hm} · 该打卡了" if t == "habit" else
                        f"{hm} · 该打卡了" if t == "limit" else f"{hm} 上课")
                return True, when, key
            return False, "", ""

        ra = parse_remind(it.get("remindAt"))
        if not ra:
            return False, "", ""
        delta = (now - ra).total_seconds()
        key = ra.strftime("%Y-%m-%d %H:%M")
        if 0 <= delta < 120 and fired != key:
            return True, ra.strftime("%m-%d %H:%M"), key
        return False, "", ""

    def roll_yearly(it, fired_key=None):
        """年度循环事项触发后，把提醒时间滚到明年同一天，并清空去重标记。"""
        if it.get("type") not in ("anniversary", "contest") or not it.get("repeatYearly"):
            return False
        ra = parse_remind(it.get("remindAt"))
        if not ra:
            return False
        try:
            nxt = ra.replace(year=ra.year + 1)
        except ValueError:
            # 2月29日：退到 2月28日
            nxt = ra.replace(year=ra.year + 1, day=28)
        it["remindAt"] = nxt.strftime("%Y-%m-%d %H:%M")
        it["firedAt"] = ""
        return True

    def refresh_stale_yearly():
        """启动时把早已过期的年度事项滚到下一次，避免错过一整年。"""
        changed = False
        now = datetime.now()
        for it in state.items:
            if it.get("done") or it.get("type") not in ("anniversary", "contest"):
                continue
            if not it.get("repeatYearly"):
                continue
            ra = parse_remind(it.get("remindAt"))
            if not ra:
                continue
            # 已经过去超过 1 天且没补发价值 → 滚到未来最近的一次
            if (now - ra).total_seconds() > 24 * 3600:
                guard = 0
                while ra < now - timedelta(days=1) and guard < 200:
                    try:
                        ra = ra.replace(year=ra.year + 1)
                    except ValueError:
                        ra = ra.replace(year=ra.year + 1, day=28)
                    guard += 1
                it["remindAt"] = ra.strftime("%Y-%m-%d %H:%M")
                it["firedAt"] = ""
                changed = True
        if changed:
            state.save()

    def check_reminders():
        if bubble_busy():
            return
        now = datetime.now()
        for it in state.items:
            if it.get("done"):
                continue
            due, when, key = _due_now(it, now)
            if due:
                it["firedAt"] = key
                rolled = roll_yearly(it, key)
                state.save()
                fire_reminder(it, when + (" · 每年一次" if rolled else ""))
                return

    # ---- 错过补发：程序没开着的时候到点的提醒，启动后用浮窗提一次 ----
    def missed_reminders(now=None):
        now = now or datetime.now()
        out = []
        for it in state.items:
            if it.get("done"):
                continue
            ra = parse_remind(it.get("remindAt"))
            if not ra:
                continue
            key = ra.strftime("%Y-%m-%d %H:%M")
            if str(it.get("firedAt") or "") == key:
                continue
            late = (now - ra).total_seconds()
            if 120 < late <= 72 * 3600:
                # 过期超过 72 小时的不再补弹，避免一开机被积压刷屏
                out.append((it, ra))
        out.sort(key=lambda x: x[1])
        return out

    def catchup_summary(missed):
        """把漏掉的提醒拼成一句话，代替逐个弹窗。"""
        if len(missed) == 1:
            return f"「{missed[0][0].get('title', '')}」的提醒没赶上"
        return f"有 {len(missed)} 条提醒没赶上，点开轻记看看"

    def dismiss_catchup(missed):
        for it, ra in missed:
            it["firedAt"] = ra.strftime("%Y-%m-%d %H:%M")
        state.save()
        render_panel()

    def snooze_all(missed):
        nxt = datetime.now() + timedelta(minutes=10)
        for it, ra in missed:
            it["remindAt"] = nxt.strftime("%Y-%m-%d %H:%M")
            it["firedAt"] = ""
        state.save()
        render_panel()

    async def _catch_up():
        await asyncio.sleep(6)
        try:
            refresh_stale_yearly()
            missed = missed_reminders()
            if missed and not bubble_busy():
                bubble_state["open"] = True
                bubble_state["until"] = time.time() + 65
                show_bubble(catchup_summary(missed), "补发",
                            mascot_path(state.mascot), "catchup",
                            accent=BUBBLE_CFG.get("accent") or UI["primary"])
                play_chime(1)
                flash_taskbar()
        except Exception as e:
            print(f"补发提醒出错: {e}")

    page.run_task(_catch_up)

    async def _reminder_loop():
        await asyncio.sleep(4)
        last_purge = time.time()
        last_limit_warn = {}
        while True:
            try:
                check_reminders()
                # 约束额度快用完时提示一次（每个周期每个事项只提醒一次）
                for _it in state.items:
                    if _it.get("type") != "limit":
                        continue
                    _used, _key, _label, _limit = limit_usage(_it)
                    if _limit <= 0:
                        continue
                    _left = max(0, _limit - _used)
                    _warn_at = max(1, _limit // 4)
                    if 0 < _left <= _warn_at:
                        _tag = (_it.get("id"), _key, _left)
                        if last_limit_warn.get(_it.get("id")) != _tag:
                            last_limit_warn[_it.get("id")] = _tag
                            show_toast(f"「{_it.get('title','')}」{_label}只剩 {_left} 次啦")
                    elif _left == 0 and last_limit_warn.get(_it.get("id"), (0, 0, -1))[2] != 0:
                        last_limit_warn[_it.get("id")] = (_it.get("id"), _key, 0)
                        show_toast(f"「{_it.get('title','')}」{_label}额度已用完，要忍住哦")
                # 常驻托盘时每天清一次回收站过期项
                if time.time() - last_purge >= 86400:
                    last_purge = time.time()
                    if purge_expired_trash(state.trash):
                        state.save()
                        render_panel()
            except Exception as e:
                print(f"提醒检查出错: {e}")
            await asyncio.sleep(15)

    page.run_task(_reminder_loop)

    # ============================================================
    # 顶条：三个有实际作用的圆点 + 拖拽 + 右上角小功能
    # ============================================================
    def _really_close(keep_children=False):
        """真正退出：先存盘、解除关闭拦截，再让 Flet 客户端彻底销毁窗口。

        keep_children=True 时（切桌宠场景）兜底强杀不带 /T，避免误杀刚拉起的桌宠。

        要点：destroy()/close() 在 0.24.x 是同步方法、在 1.x 是 async 协程，
        必须按实际版本真正触发（协程版本要 await），关闭指令才会发给渲染端。
        触发后 flet 客户端自行销毁窗口、app() 主循环自然结束，不留孤儿进程。
        绝不再用 os._exit 抢先强杀——那样 flet.exe 收不到指令，会残留成
        无响应的空白窗（用户看到的“点红灯关不掉”）。
        """
        refs["force_quit"] = True
        try:
            state.save()
        except Exception:
            pass
        try:
            page.window.prevent_close = False
        except Exception:
            pass

        import threading

        def _stop_tray_bg():
            # pystray 的 stop() 会等托盘线程退出，放后台避免卡住界面
            try:
                icon = refs.get("tray_icon")
                if icon is not None:
                    icon.stop()
            except Exception:
                pass

        try:
            threading.Thread(target=_stop_tray_bg, daemon=True).start()
        except Exception:
            pass

        # 版本兼容：0.24.x 的 destroy()/close() 是同步方法（内部已 page.update()），
        # 1.x 是 async 协程。两种都要真正触发，不能在协程版本只创建不 await。
        def _fire_window_close():
            for name in ("destroy", "close"):
                try:
                    res = getattr(page.window, name)()
                    # 1.x：返回协程，必须 await 才会把指令发给渲染端
                    if asyncio.iscoroutine(res) or hasattr(res, "__await__"):
                        async def _await_close(_c=res):
                            try:
                                await _c
                            except Exception:
                                pass
                        try:
                            page.run_task(_await_close)
                        except Exception:
                            asyncio.run(_await_close())
                    return True
                except Exception:
                    continue
            return False

        # 用 Win32 给标题为「轻记」的窗口发 WM_CLOSE。Flet 的可见窗口属于
        # flet.exe 渲染子进程，按标题找比按所有 flet.exe 进程猜更安全，
        # 不会误关别的 Flet 程序，也不会碰到标题为「轻记桌宠」的桌宠窗口。
        # force_quit 已置 True，_on_window_event 不会再把它拦回托盘。
        def _close_main_windows():
            pids = set()
            try:
                import ctypes
                from ctypes import wintypes
                u = ctypes.windll.user32
                EnumWindowsProc = ctypes.WINFUNCTYPE(
                    wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

                def _cb(hwnd, _lparam):
                    if not u.IsWindowVisible(hwnd):
                        return True
                    n = u.GetWindowTextLengthW(hwnd)
                    if n <= 0:
                        return True
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value == "轻记":
                        pid = wintypes.DWORD()
                        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                        if pid.value:
                            pids.add(pid.value)
                        u.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                    return True

                u.EnumWindows(EnumWindowsProc(_cb), 0)
            except Exception:
                pass
            return pids

        renderer_pids = _close_main_windows()
        _fire_window_close()

        # 最后兜底：0.8 秒后若本进程仍在（destroy/WM_CLOSE 都没能让渲染端退出），
        # 先精确结束仍活着的「轻记」窗口进程，再结束本进程。
        # 切桌宠场景不带 /T：桌宠已 DETACHED，且窗口标题不同，不会被误杀。
        def _hard_exit_tree():
            import time
            time.sleep(0.8)
            me = os.getpid()
            try:
                import subprocess
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                for pid in (renderer_pids | _close_main_windows()):
                    if pid and pid != me:
                        subprocess.run(
                            ["taskkill", "/F", "/PID", str(pid)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=flags, timeout=5)
                cmd_kill = ["taskkill", "/F"]
                if not keep_children:
                    cmd_kill.append("/T")
                cmd_kill += ["/PID", str(me)]
                subprocess.run(cmd_kill, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,
                               creationflags=flags, timeout=8)
            except Exception:
                pass
            try:
                os._exit(0)
            except Exception:
                pass

        try:
            threading.Thread(target=_hard_exit_tree, daemon=True).start()
        except Exception:
            pass

    def win_close(e=None):
        """关闭 → 收进托盘继续提醒（托盘不可用时才真正退出）。"""
        if refs.get("tray_ok"):
            try:
                page.window.minimized = True
                safe_update()
            except Exception:
                pass
            show_toast("轻记还在托盘里提醒你")
            return
        _really_close()

    def _on_window_event(e):
        """拦截系统级关闭（点原生 X / Alt+F4），一律收进托盘而不是退出。"""
        try:
            if e.type == ft.WindowEventType.CLOSE and not refs.get("force_quit"):
                win_close()
        except Exception as ex:
            print(f"窗口事件处理失败: {ex}")

    # Flet 0.24 双重回调机制：page.window.on_event 处理渲染端事件，
    # page.on_close 是 Python 侧的关闭回调。两者必须都拦截，否则原生 X
    # 可能在渲染端直接退出而绕过托盘逻辑，导致进程残留。
    def _on_page_close(e):
        if not refs.get("force_quit"):
            win_close()

    page.on_close = _on_page_close

    def tray_show(icon=None, item=None):
        """托盘双击：把主窗口叫回来。竖屏收起时先滑出，否则窗口在屏幕外看不见。"""
        try:
            page.window.minimized = False
            if PORTRAIT and not edge["shown"]:
                _edge_slide(True)
            safe_update()
            page.window.to_front()
        except Exception:
            pass

    def tray_restore_net(icon=None, item=None):
        """托盘菜单：恢复被自动断网禁用的网卡。"""
        if netctl is None:
            return
        def _work():
            try:
                ok, msg = netctl.restore()
                show_toast_threadsafe(msg)
            except Exception as e:
                print(f"[轻记] 托盘恢复网络失败: {e}")
        import threading
        threading.Thread(target=_work, daemon=True).start()

    def tray_quit(icon=None, item=None):
        try:
            if icon is not None:
                icon.stop()
        except Exception:
            pass
        _really_close()

    def launch_desk_mode(icon=None, item=None):
        """拉起桌面整理独立进程（与桌宠同模式：脱离进程树、无黑框）。"""
        try:
            import subprocess
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--desk"]
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else Path(sys.executable))
                cmd = [runner, str(Path(__file__).resolve().parent / "desk_mode.py")]
            base = (Path(sys.executable).parent if getattr(sys, "frozen", False)
                    else Path(__file__).resolve().parent.parent)
            flags = getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(cmd, cwd=str(base), close_fds=True, creationflags=flags)
            show_toast("桌面整理已启动（F7 显示/隐藏，Ctrl+Alt+S 整理）")
        except Exception as e:
            print(f"[轻记] 启动桌面整理失败: {e}")
            try:
                show_toast("桌面整理启动失败，请检查日志")
            except Exception:
                pass

    def start_tray():
        try:
            import threading
            import pystray
            from PIL import Image as PILImage
        except Exception as e:
            print(f"[轻记] 托盘不可用（未装 pystray）：{e}")
            return
        _ico = mascot_path(state.mascot) or str(_assets_dir() / "icon.png")
        icon_path = Path(_ico) if _ico else (Path(MASCOT_DIR) / "elysian" / "ely_01.png")

        def build_icon():
            try:
                img = PILImage.open(icon_path).convert("RGBA")
                bg = PILImage.new("RGBA", img.size, (255, 255, 255, 255))
                bg.alpha_composite(img)
                return bg.resize((64, 64))
            except Exception:
                return PILImage.new("RGB", (64, 64), (63, 201, 160))

        _menu_items = [
            pystray.MenuItem("打开轻记", tray_show, default=True),
            pystray.MenuItem("桌面整理（DeskBox 风格）", launch_desk_mode),
            pystray.MenuItem("置顶显示 / 取消", toggle_pin),
            pystray.MenuItem("关闭窗口后仍在托盘提醒", None, enabled=False),
        ]
        # 恢复网络入口常驻：菜单是启动时构建的，按断网状态动态添加会导致
        # 专注结束后断网时托盘里找不到入口。netctl.restore() 无可恢复时会直接返回。
        _menu_items += [
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("⚠ 恢复网络（需要时）", tray_restore_net),
        ]
        _menu_items += [
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", tray_quit),
        ]
        menu = pystray.Menu(*_menu_items)
        try:
            icon = pystray.Icon("qingji", build_icon(), "轻记", menu)
            refs["tray_icon"] = icon

            def _tray_run():
                # icon.run 在子线程里跑；一旦崩了就撤销 tray_ok，
                # 否则关窗会缩到一个根本不存在的托盘里，用户找不回窗口。
                try:
                    icon.run()
                except Exception as ex:
                    print(f"[轻记] 托盘线程退出，退回直接关闭: {ex}")
                    refs["tray_ok"] = False

            threading.Thread(target=_tray_run, daemon=True).start()
            refs["tray_ok"] = True
            print("[轻记] 托盘已就绪")
        except Exception as e:
            print(f"[轻记] 托盘启动失败，退回直接关闭: {e}")
            refs["tray_ok"] = False

    def win_minimize(e=None):
        try:
            page.window.minimized = True
            safe_update()
        except Exception:
            pass

    def sync_window_dots():
        """按当前窗口状态刷新红黄绿三个点的提示（黄点全屏时变成“缩小”）。"""
        fs = bool(getattr(page.window, "full_screen", False))
        yd = refs.get("yellow_dot")
        if yd is not None:
            yd.tooltip = "缩小（退出全屏）" if fs else "最小化"
        gd = refs.get("full_dot")
        if gd is not None:
            gd.tooltip = "退出全屏" if fs else "全屏显示"

    def yellow_action(e=None):
        """黄点：平时最小化到托盘；全屏时缩小回普通窗口。"""
        if bool(getattr(page.window, "full_screen", False)):
            toggle_fullscreen(e)
        else:
            win_minimize(e)

    async def _reflow_after_fullscreen(entering):
        """全屏切换后主动重排：Flet 无边框窗不一定触发 on_resize，
        不重排的话新尺寸下内容还是旧坐标，用户看到的就是一片空白。"""
        await asyncio.sleep(0.22)
        try:
            if PORTRAIT:
                _set_portrait(False)
            if entering:
                # 按真实客户区逻辑尺寸铺满：GetSystemMetrics 是物理像素，
                # 高 DPI 下要除以 dpr 才是 fit() 期望的逻辑像素。
                m = _win_metrics()
                if m and m[0] > 200 and m[1] > 120:
                    fit(int(round(m[0] / m[2])), int(round(m[1] / m[2])))
                else:
                    import ctypes
                    u = ctypes.windll.user32
                    dpr = max(1.0, (u.GetDpiForSystem() or 96) / 96.0)
                    fit(int(round(u.GetSystemMetrics(0) / dpr)),
                        int(round(u.GetSystemMetrics(1) / dpr)))
            else:
                m = _win_metrics()
                if m and m[0] > 120 and m[1] > 80:
                    fit(int(round(m[0] / m[2])), int(round(m[1] / m[2])))
                else:
                    pre = refs.get("pre_full_size")
                    if pre:
                        fit(*pre)
            apply_geometry()
        except Exception as ex:
            print(f"全屏后重排失败: {ex}")
        sync_window_dots()

    def toggle_fullscreen(e=None):
        """绿灯：进入/退出全屏。竖屏贴边态先切回横屏，再铺满整屏。"""
        try:
            cur = bool(getattr(page.window, "full_screen", False))
            if not cur:
                if PORTRAIT:
                    _set_portrait(False)
                refs["pre_full_size"] = (WIN_W, WIN_H)
            else:
                pre = refs.get("pre_full_size")
                if pre:
                    try:
                        page.window.width, page.window.height = pre
                    except Exception:
                        pass
            page.window.full_screen = not cur
            safe_update()
            page.run_task(_reflow_after_fullscreen, not cur)
            sync_window_dots()
            show_toast("已退出全屏" if cur else "已进入全屏 · 点黄点缩小")
        except Exception as ex:
            print(f"切换全屏失败: {ex}")

    def toggle_pin(e=None):
        pinned["v"] = not pinned["v"]
        try:
            page.window.always_on_top = pinned["v"]
        except Exception as e:
            print(f"置顶失败: {e}")
        show_toast("已置顶（托盘可取消）" if pinned["v"] else "已取消置顶")
        safe_update()

    def dot(color, tip, on_click):
        """三色点：点击热区按 UI_SCALE 放大，圆点同步放大（小窗=16/9）。"""
        hit = sc(16)
        core = sc(9)
        return ft.Container(
            content=ft.Container(width=core, height=core,
                                 border_radius=core // 2 + 1, bgcolor=color),
            width=hit, height=hit, border_radius=hit // 2,
            bgcolor=a("#FFFFFF", 0.01),
            alignment=ft.alignment.center, tooltip=tip,
            on_click=on_click, ink=True,
        )

    def strip_icon(icon, tip, on_click):
        side = sc(24)
        return ft.Container(
            content=ft.Icon(icon, size=sc(13), color=UI["text_faint"]),
            width=side, height=side, border_radius=side // 3,
            bgcolor=a("#FFFFFF", 0.01),
            alignment=ft.alignment.center, tooltip=tip,
            on_click=on_click, ink=True,
        )

    def build_strip():
        """拖拽区铺最底下，按钮浮在上面；空白处拖得动，按钮也点得中。"""
        drag = ft.WindowDragArea(
            content=ft.Container(width=WIN_W, height=STRIP_H),
            width=WIN_W, height=STRIP_H, maximizable=False,
        )
        full_dot = dot("#28C840", "全屏显示", toggle_fullscreen)
        yellow_dot = dot("#FEBC2E", "最小化", yellow_action)
        refs["full_dot"] = full_dot
        refs["yellow_dot"] = yellow_dot
        sync_window_dots()
        dh = sc(16)
        dots = ft.Container(
            content=ft.Row([
                dot("#FF5F57", "关闭", ask_close_action),
                yellow_dot,
                full_dot,
            ], spacing=sc(2)),
            left=sc(10), top=(STRIP_H - dh) // 2,
            width=sc(16) * 3 + sc(2) * 2, height=dh,
        )
        pw = sc(34)
        pill = ft.Container(
            width=pw, height=sc(4), border_radius=sc(2), bgcolor=a("#26332D", 0.10),
            left=(WIN_W - pw) // 2, top=(STRIP_H - sc(4)) // 2,
        )
        icons = ft.Container(
            content=ft.Row([
                strip_icon(ft.icons.SEARCH_OUTLINED, "搜索", lambda e: open_search()),
                strip_icon(ft.icons.SETTINGS_OUTLINED, "设置",
                           lambda e: open_sheet("设置", build_settings_body)),
                strip_icon(ft.icons.PALETTE_OUTLINED, "外观",
                           lambda e: open_sheet("外观", build_appearance_body)),
                strip_icon(ft.icons.DELETE_OUTLINE, "最近删除",
                           lambda e: open_sheet("最近删除", build_trash_body)),
                strip_icon(ft.icons.GRID_VIEW, "桌面整理（DeskBox）",
                           lambda e: launch_desk_mode()),
                strip_icon(ft.icons.PETS, "切到桌宠", lambda e: push_to_pet()),
                ft.Container(width=sc(4)),
                strip_icon(ft.icons.AUTO_AWESOME, "AI 接入",
                           lambda e: open_ai_setup_panel()),
            ], spacing=sc(2)),
            left=WIN_W - sc(12) - (sc(24) * 7 + sc(8)), top=(STRIP_H - sc(24)) // 2,
            width=(sc(24) * 7 + sc(8)), height=sc(24),
        )
        # 顶栏浅底：一层近乎透明的主色磨砂，和下方内容区拉开轻层级
        veil = ft.Container(
            width=WIN_W, height=STRIP_H,
            gradient=ft.LinearGradient(
                begin=ft.alignment.top_center, end=ft.alignment.bottom_center,
                colors=[a(UI["primary"], 0.09), a(UI["primary"], 0.0)],
            ),
            ignore_interactions=True,
        )
        return ft.Stack([veil, drag, pill, dots, icons], width=WIN_W, height=STRIP_H)

    # ============================================================
    # 左侧：品牌 + 导航
    # ============================================================
    nav_refs = {}

    def nav_item(key, label, icon, color):
        box = ft.Container(
            content=ft.Row([
                ft.Icon(icon, size=sc(15), color=UI["text_faint"]),
                txt(label, 11.5, UI["text_sub"], weight=ft.FontWeight.W_400),
            ], spacing=sc(8), width=SIDE_W - sc(22),
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=SIDE_W - sc(22), height=sc(32), border_radius=sc(16),
            bgcolor=a(UI["primary"], 0.07),
            padding=ft.padding.symmetric(horizontal=sc(9)),
            on_click=lambda e, _k=key: switch_tab(_k), ink=True,
        )
        nav_refs[key] = {"box": box, "icon": box.content.controls[0],
                         "label": box.content.controls[1], "color": color}
        return box

    def style_nav():
        for key, ref in nav_refs.items():
            active = view["tab"] == key
            # 选中：主色浅胶囊 + 主色图标 + 柔和主色投影；未选中：透明浅底
            ref["box"].bgcolor = UI["primary_soft"] if active else a(UI["primary"], 0.06)
            ref["box"].shadow = (ft.BoxShadow(blur_radius=12, color=a(UI["shadow"], 0.13),
                                              offset=ft.Offset(0, 3)) if active else None)
            ref["icon"].color = UI["primary_deep"] if active else UI["text_faint"]
            ref["label"].color = UI["text"] if active else UI["text_sub"]
            ref["label"].weight = ft.FontWeight.W_700 if active else ft.FontWeight.W_400

    def build_sidebar():
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(width=7, height=7, border_radius=4,
                                 bgcolor=UI["primary"],
                                 shadow=ft.BoxShadow(blur_radius=8,
                                                     color=a(UI["primary"], 0.45))),
                    ft.Container(width=5),
                    txt("轻记", 17, UI["text"], ft.FontWeight.W_700),
                ], spacing=0, height=30, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=6),
                txt("把要做的事", 8.5, UI["text_faint"]),
                txt("轻轻放下", 8.5, UI["text_faint"]),
                ft.Container(height=16),
                ft.Column([nav_item(k, label, icon, color)
                           for k, label, icon, color in NAV_SPEC], spacing=5),
            ], spacing=0, width=SIDE_W - 22),
            left=0, top=0, width=SIDE_W, height=BODY_H,
            padding=ft.padding.only(left=16, right=6, top=8),
        )

    # ============================================================
    # 主面板
    # ============================================================
    def make_panel():
        p = ft.Container(
            left=SIDE_W, top=2, width=PANEL_W, height=PANEL_H,
            bgcolor=UI["card"], border_radius=22,
            padding=ft.padding.all(PANEL_PAD),
            shadow=ft.BoxShadow(blur_radius=34, color=a(UI["shadow"], 0.10),
                                spread_radius=-3, offset=ft.Offset(0, 10)),
            content=ft.Column([], spacing=0, expand=True),
        )
        refs["panel"] = p
        return p

    def panel_header(title, sub, plus=True):
        return ft.Row([
            txt(title, 14, UI["text"], ft.FontWeight.W_700),
            ft.Container(width=7),
            txt(sub, 9.5, UI["text_faint"]),
            ft.Container(expand=True),
            ft.Container(
                content=ft.Icon(ft.icons.ADD, size=15, color="#FFFFFF"),
                width=25, height=25, border_radius=13, bgcolor=UI["primary"],
                alignment=ft.alignment.center, tooltip="新建事项", visible=plus,
                shadow=ft.BoxShadow(blur_radius=10, color=a(UI["primary"], 0.38),
                                    offset=ft.Offset(0, 3)),
                on_click=lambda e: open_editor(None), ink=True,
            ),
        ], spacing=0, width=INNER_W,
            vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def build_empty():
        src = mascot_path(state.mascot)
        pic = ft.Stack([
            ft.Container(width=96, height=96, border_radius=48,
                         bgcolor=a(UI["primary"], 0.08)),
            ft.Container(width=60, height=10, border_radius=20,
                         bgcolor=a(UI["primary"], 0.18), left=18, bottom=12),
            ft.Image(src=flet_src(src), width=108, height=108, fit=ft.ImageFit.CONTAIN)
            if src else ft.Container(width=1, height=1),
        ], width=108, height=108, alignment=ft.alignment.center)
        return ft.Container(
            content=ft.Row([
                pic,
                ft.Container(width=16),
                ft.Column([
                    txt("这里还很安静", 15, UI["text"], ft.FontWeight.W_700),
                    ft.Container(height=5),
                    txt("把第一件事交给轻记吧", 10, UI["text_sub"]),
                    ft.Container(height=13),
                    ft.Container(
                        content=ft.Row([
                            ft.Icon(ft.icons.ADD, size=12, color="#FFFFFF"),
                            ft.Container(width=4),
                            txt("开始记录", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                        ], spacing=0),
                        padding=ft.padding.symmetric(horizontal=16, vertical=8),
                        bgcolor=UI["primary"], border_radius=16,
                        shadow=ft.BoxShadow(blur_radius=13, color=a(UI["primary"], 0.35),
                                            offset=ft.Offset(0, 5)),
                        on_click=lambda e: open_editor(None), ink=True,
                    ),
                ], spacing=0),
            ], spacing=0, width=360, height=sc(118),
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=INNER_W, height=max(150, INNER_H - 30),
            alignment=ft.alignment.center,
        )

    _feedback_guard = {"id": None, "at": 0.0}
    # 完成动画中的事项 id：build_row 据此渲染成主色纯色填充态
    completing = {"id": None}

    def complete_with_feedback(it, with_sound=True):
        """统一「完成」路径：保存 + 刷新 + 屏幕下方击杀反馈。

        双击任务行走这里；勾选圈和浮窗「完成」也复用，保证反馈一致。
        """
        # 双击时单击回调与 on_double_tap 可能都触发，去重避免反馈重叠
        now = time.monotonic()
        if (_feedback_guard["id"] == it.get("id")
                and now - _feedback_guard["at"] < 0.6):
            return False
        _feedback_guard["id"] = it.get("id")
        _feedback_guard["at"] = now
        iid = it.get("id")
        # ① 先把该行渲染成主色纯色填充（事项仍在列表里，不会瞬间消失）
        completing["id"] = iid
        render_panel()
        # ② 击杀弹窗与填充同时出现
        if getattr(state, "killfeed", True):
            show_killfeed(it.get("title", "完成"), UI["primary"],
                          bool(getattr(state, "killfeed_sound", True)) and with_sound)
        # ③ 短暂过渡后真正完成，事项才从列表消失
        def _apply_done():
            """习惯/约束只打卡当天这一格，不写 done（否则次日永久消失）。"""
            if it.get("type") in ("habit", "limit"):
                set_checkin(it, today_key(), True)
            else:
                it["done"] = True
                it["doneAt"] = int(time.time() * 1000)

        async def _finish_complete():
            try:
                await asyncio.sleep(0.62)
                _apply_done()
                state.save()
                if completing["id"] == iid:
                    completing["id"] = None
                render_panel()
            except Exception:
                # 兜底：确保数据最终落盘
                _apply_done()
                state.save()
                completing["id"] = None
        try:
            page.run_task(_finish_complete)
        except Exception:
            # 事件循环不可用时的同步兜底
            _apply_done()
            state.save()
            completing["id"] = None
            render_panel()
        return True

    _row_click = {"id": None, "at": 0.0}

    def row_click(it, single_fn):
        """单击照旧打开编辑器；0.45 秒内再点同一行 = 双击完成。

        Flet 0.24 的 on_double_tap 与子控件 on_click 会抢手势，这里自己记时
        兜底，保证「双击即完成」一定生效。
        """
        now = time.monotonic()
        if _row_click["id"] == it.get("id") and now - _row_click["at"] < 0.45:
            _row_click["id"], _row_click["at"] = None, 0.0
            complete_with_feedback(it)
            if sheet.visible:
                close_sheet()
            return
        _row_click["id"], _row_click["at"] = it.get("id"), now
        single_fn()

    def build_row(it):
        t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
        done = bool(it.get("done"))
        when, late = remind_label(it)
        q = QUADRANTS.get(quadrant_of(it), QUADRANTS["q2"])
        important = bool(q["important"])
        multi = view.get("multi", False)
        iid = it.get("id")
        selected = iid in view.get("sel", set())
        is_completing = (completing["id"] == iid and not done)
        # 状态优先级：完成动画 > 完成 > 逾期 > 重要 > 普通
        state_bar = UI["primary"] if is_completing else (
            UI["primary_deep"] if done else (
                UI["danger"] if (late and not done) else (
                    UI["primary"] if important else a(UI["text_faint"], 0.35))))
        # 完成动画中：整行纯色填充（主色），与击杀弹窗同时出现，短暂后消失
        card_bg = UI["primary"] if is_completing else (
            "#F7FAF8" if done else (
                UI["danger_soft"] if late else "#FFFFFF"))

        def toggle(e):
            if not bool(it.get("done")):
                complete_with_feedback(it)
            else:
                it["done"] = False
                it.pop("doneAt", None)
                if it.get("type") in ("habit", "limit"):
                    set_checkin(it, today_key(), False)
                state.save()
                render_panel()
                show_toast("已改回未完成")

        def toggle_sel(e):
            s = view.setdefault("sel", set())
            if iid in s:
                s.discard(iid)
            else:
                s.add(iid)
            render_panel()

        csz = sc(19)
        if multi:
            check = ft.Container(
                content=ft.Icon(ft.icons.CHECK, size=sc(12), color="#FFFFFF") if selected else None,
                width=csz, height=csz, border_radius=sc(5),
                bgcolor=UI["primary"] if selected else a("#FFFFFF", 0.01),
                border=ft.border.all(1.5, UI["primary"] if selected else a(UI["text_faint"], 0.5)),
                alignment=ft.alignment.center, on_click=toggle_sel, ink=True,
            )
        else:
            check = ft.Container(
                content=ft.Icon(
                    ft.icons.CHECK, size=sc(12),
                    color="#FFFFFF" if (done or is_completing) else "#FFFFFF") if (done or is_completing) else None,
                width=csz, height=csz, border_radius=csz // 2,
                bgcolor=(a("#FFFFFF", 0.22) if is_completing else
                         (UI["primary"] if done else a("#FFFFFF", 0.01))),
                border=ft.border.all(
                    1.5, "#FFFFFF" if is_completing else (
                        UI["primary"] if done else a(UI["text_faint"], 0.5))),
                alignment=ft.alignment.center, on_click=toggle, ink=True,
            )
        # 标题：完成动画→白字；完成→删除线+淡化；重要未完成→加主色星标
        title_controls = []
        if important and not done:
            title_controls.append(ft.Icon(
                ft.icons.STAR, size=11,
                color="#FFFFFF" if is_completing else UI["primary"]))
            title_controls.append(ft.Container(width=5))
        title_controls.append(txt(
            it.get("title", ""), 12.5,
            "#FFFFFF" if is_completing else (
                UI["text_faint"] if done else UI["text"]),
            weight=ft.FontWeight.W_400 if done else ft.FontWeight.W_600 if is_completing else ft.FontWeight.W_500,
            style=(ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH,
                                decoration_color=UI["text_faint"]) if done else None),
            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True))
        chips = []
        if when:
            chips.append(ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.ALARM_ON if late else ft.icons.SCHEDULE,
                            size=10, color="#FFFFFF" if is_completing else (
                                UI["danger"] if late else UI["text_faint"])),
                    ft.Container(width=3),
                    txt(when, 9, "#FFFFFF" if is_completing else (
                        UI["danger"] if late else UI["text_sub"])),
                ], spacing=0),
                padding=ft.padding.symmetric(horizontal=6, vertical=3),
                bgcolor=a("#FFFFFF", 0.18) if is_completing else (
                    UI["danger_soft"] if late else a("#FFFFFF", 0.01)),
                border_radius=8,
            ))
        chips.append(ft.Container(
            content=txt(t["name"], 9,
                        "#FFFFFF" if is_completing else t["color"]),
            padding=ft.padding.symmetric(horizontal=8, vertical=3),
            bgcolor=a("#FFFFFF", 0.18) if is_completing else t["bg"],
            border_radius=9,
        ))
        # 事项标签（最多显示 2 个，避免撑破行）
        for tid in (it.get("tagIds") or [])[:2]:
            tag = state.find_tag(tid)
            if tag:
                chips.append(ft.Container(
                    content=txt(str(tag["name"])[:6], 8.5,
                                "#FFFFFF" if is_completing else tag["color"],
                                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    padding=ft.padding.symmetric(horizontal=7, vertical=3),
                    bgcolor=a("#FFFFFF", 0.18) if is_completing else a(tag["color"], 0.12),
                    border_radius=9,
                ))
        row = ft.Container(
            content=ft.Row([
                # 左侧 3px 状态条
                ft.Container(width=max(3, sc(3)), height=sc(22),
                             border_radius=sc(2), bgcolor=state_bar),
                ft.Container(width=sc(9)),
                check,
                ft.Container(width=sc(9)),
                ft.Row(title_controls, spacing=0, expand=True),
            ] + chips, spacing=sc(7), width=ROW_INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=ROW_W, height=sc(50), padding=ft.padding.symmetric(horizontal=sc(10)),
            bgcolor=card_bg, border_radius=16,
            border=ft.border.all(
                1.5 if ((multi and selected) or is_completing) else 1,
                a("#FFFFFF", 0.35) if is_completing else
                a(UI["primary"] if (important and not done) or (multi and selected)
                  else UI["shadow"],
                  0.35 if (multi and selected) else (0.12 if important and not done else 0.05))),
            shadow=ft.BoxShadow(blur_radius=13, color=a(UI["shadow"], 0.08),
                                spread_radius=-2, offset=ft.Offset(0, 4)),
            on_click=(toggle_sel if multi else
                      (lambda e: row_click(it, lambda: open_editor(it)))), ink=True,
        )
        if multi:
            return row

        def on_double(_e):
            # 左键双击整行 = 直接完成，并在屏幕下方给一次击杀反馈。
            # 单击会先打开编辑器，这里顺手收掉，避免浮层残留。
            complete_with_feedback(it)
            if sheet.visible:
                close_sheet()

        return ft.GestureDetector(content=row, on_double_tap=on_double)

    def remind_label(it):
        """行内显示提醒时间：返回 (文案, 是否已过时)。"""
        if it.get("done"):
            return "", False
        now = datetime.now()
        ra = parse_remind(it.get("remindAt"))
        if ra:
            txtime = ra.strftime("%H:%M")
            yearly = it.get("repeatYearly") and it.get("type") in ("anniversary", "contest")
            if ra.date() == now.date():
                return (f"今天 {txtime}" + (" · 每年" if yearly else "")), ra < now
            if ra.date() == (now + timedelta(days=1)).date():
                return f"明天 {txtime}", False
            base = ra.strftime("%m-%d %H:%M")
            if yearly:
                base = f"{ra.year}年 " + base + " ·每年"
            return base, ra < now
        if it.get("type") in ("habit", "course", "limit"):
            hm = (it.get("reminderTime") or "").strip()
            if hm:
                if it.get("type") == "habit":
                    return f"每天 {hm}", False
                if it.get("type") == "limit":
                    return f"打卡 {hm}", False
                return hm, False
        return "", False

    def empty_hint(text):
        """统一空状态：吉祥物插画 + 主色柔光底座 + 分层引导文案。"""
        ico = mascot_path(state.mascot)
        lines = str(text).split("\n")
        pic = ft.Stack([
            ft.Container(width=92, height=92, border_radius=46,
                         bgcolor=a(UI["primary"], 0.08)),
            ft.Container(width=58, height=9, border_radius=20,
                         bgcolor=a(UI["primary"], 0.18), left=17, bottom=12),
            ft.Image(src=flet_src(ico), width=104, height=104, fit=ft.ImageFit.CONTAIN)
            if ico else ft.Container(width=1, height=1),
        ], width=104, height=104, alignment=ft.alignment.center)
        return ft.Container(
            content=ft.Column([
                pic,
                ft.Container(height=14),
                txt(lines[0] if lines else "", 11.5, UI["text_sub"],
                    ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER),
                ft.Container(height=4),
                txt(lines[1] if len(lines) > 1 else "",
                    9.5, UI["text_faint"], text_align=ft.TextAlign.CENTER),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=INNER_W, height=sc(176), alignment=ft.alignment.center,
        )

    def checkin_streak(it):
        """连续打卡天数：今天没打卡就从昨天往前数。"""
        cur = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        if not was_checked(it, cur.strftime("%Y-%m-%d")):
            cur -= timedelta(days=1)
        n = 0
        while was_checked(it, cur.strftime("%Y-%m-%d")) and n < 3650:
            n += 1
            cur -= timedelta(days=1)
        return n

    def checkin_strip(it, color):
        """近 14 天每日打卡格：小黑块 = 已完成，左键打卡 / 右键取消。"""
        gap = 3
        cell = max(13, (ROW_W - 24 - gap * 13) // 14)
        today0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        cells = []
        for i in range(13, -1, -1):
            dt = today0 - timedelta(days=i)
            ds = dt.strftime("%Y-%m-%d")
            on = was_checked(it, ds)
            is_today = (i == 0)

            def tap(_e, _ds=ds, _on=on):
                if set_checkin(it, _ds, True):
                    render_panel()
                    show_toast(f"{_ds[5:]} 已打卡 · 连续 {checkin_streak(it)} 天")

            def right(_e, _ds=ds, _on=on):
                set_checkin(it, _ds, False)
                render_panel()
                show_toast(f"{_ds[5:]} 已取消打卡")

            block = ft.Container(
                content=txt(str(dt.day), 8,
                            "#FFFFFF" if on else UI["text_faint"],
                            ft.FontWeight.W_700 if on else ft.FontWeight.W_400,
                            width=cell, text_align=ft.TextAlign.CENTER),
                width=cell, height=sc(30),
                bgcolor=UI["primary"] if on else "#FFFFFF",
                border_radius=6,
                border=ft.border.all(1.4 if is_today else 1,
                                     UI["primary"] if is_today else a(UI["shadow"], 0.14)),
                alignment=ft.alignment.center,
                tooltip=f"{ds} · {'已打卡（右键取消）' if on else '未打卡（左键完成）'}",
            )
            cells.append(ft.GestureDetector(
                content=block, on_tap=tap, on_secondary_tap=right,
            ))
        streak = checkin_streak(it)
        return ft.Column([
            ft.Row([
                txt("每日打卡 · 近 14 天", 8.5, UI["text_sub"], ft.FontWeight.W_600),
                ft.Container(expand=True),
                txt(f"连续 {streak} 天", 8.5,
                    UI["primary"] if streak else UI["text_faint"], ft.FontWeight.W_600),
            ], spacing=0, width=ROW_W - 24),
            ft.Container(height=4),
            ft.Row(cells, spacing=gap, width=ROW_W - 24),
            ft.Container(height=3),
            txt("左键打卡 · 右键取消（每个小黑块是一天）", 7.5, UI["text_faint"]),
        ], spacing=0, width=ROW_W - 24)

    def use_limit(item_id):
        """约束：用掉一次额度，超额仍记录但明确提示。"""
        for it in state.items:
            if it.get("id") != item_id:
                continue
            limit = int(it.get("limitCount", 1) or 0)
            usages = it.setdefault("limitUsages", {})
            if not isinstance(usages, dict):
                usages = {}
                it["limitUsages"] = usages
            key, label, _ = period_key(None, it.get("limitPeriod", "month"))
            lst = usages.setdefault(key, [])
            if limit > 0 and len(lst) >= limit:
                show_toast(f"{label}额度已经用完了，真的要再来一次吗？")
            lst.append(int(time.time() * 1000))
            state.save()
            render_panel()
            left = max(0, limit - len(lst)) if limit else 0
            if limit == 0:
                show_toast(f"记了一次破戒（{label}第 {len(lst)} 次）")
            elif left == 0:
                show_toast(f"{label}额度用完了，接下来要忍住呀")
            else:
                show_toast(f"已用 1 次，还剩 {left} 次")
            return

    def undo_limit(item_id):
        for it in state.items:
            if it.get("id") != item_id:
                continue
            usages = it.get("limitUsages", {})
            if not isinstance(usages, dict):
                show_toast("还没有使用记录")
                return
            key, label, _ = period_key(None, it.get("limitPeriod", "month"))
            lst = usages.get(key, [])
            if not lst:
                show_toast(f"{label}还没有使用记录")
                return
            lst.pop()
            state.save()
            render_panel()
            show_toast("已撤销一次")
            return

    # ============================================================
    # 应用名单管控（全局共享一份；约束/专注两页都能管理）
    # ============================================================
    def _app_member_add(kind, name):
        n = _ag.normalize(name)
        if not n:
            show_toast("没读到窗口程序名")
            return False
        if _ag.is_safe(n):
            show_toast(f"「{n}」是系统/本程序进程，已跳过")
            return False
        white = state.app_whitelist
        black = state.app_blacklist
        if n in white or n in black:
            show_toast(f"「{n}」已经在名单里了")
            return False
        # 两边互斥：加到一边就从另一边移除
        (black if kind == "white" else white)[:] = [
            x for x in (black if kind == "white" else white) if x != n]
        (white if kind == "white" else black).append(n)
        state.save()
        render_panel()
        show_toast(f"已加入{'白' if kind == 'white' else '黑'}名单：{n}")
        return True

    def _app_member_remove(kind, name):
        lst = state.app_whitelist if kind == "white" else state.app_blacklist
        lst[:] = [x for x in lst if x != name]
        state.save()
        render_panel()
        show_toast(f"已从名单移除：{name}")

    async def _app_capture_task(kind):
        """点抓取后 4 秒内持续采样前台窗口，取最后一个有效应用加入名单。

        旧实现只等 3 秒读一次，且误用 guard_rt["capturing"]（抓取开始即 True）
        当「取消」判断，导致永远走「抓取已取消」分支——这就是抓取失效的根因。
        现在倒计时内每 0.15 秒采样，避开瞬时焦点抖动，拿到的窗口更准。
        """
        try:
            show_toast("4 秒内切到目标应用窗口，松手后自动记下")
            picked = None
            deadline = time.time() + 4.0
            # 前 0.4 秒跳过（用户还在点按钮，前台是轻记自己）
            sample_from = time.time() + 0.4
            while time.time() < deadline:
                await asyncio.sleep(0.15)
                if time.time() < sample_from:
                    continue
                try:
                    _pid, _name, _title = _ag.foreground_info()
                except Exception:
                    continue
                if _name and not _ag.is_safe(_name):
                    picked = (_pid, _name, _title)   # 最后一个非安全窗口胜出
            if not picked:
                show_toast("没读到应用窗口，请切到目标应用后重试")
            else:
                _pid, _name, _title = picked
                _app_member_add(kind, _name)
                if _title:
                    show_toast(f"已抓取「{_name}」· {_title[:24]}")
        except Exception as ex:
            print(f"抓取窗口失败: {ex}")
            show_toast("抓取失败，请重试")
        finally:
            guard_rt["capturing"] = False

    def _app_capture(kind):
        if guard_rt["capturing"]:
            show_toast("正在抓取，请稍候")
            return
        guard_rt["capturing"] = True
        try:
            page.run_task(_app_capture_task, kind)
        except Exception:
            guard_rt["capturing"] = False
            show_toast("抓取启动失败")

    def _app_clear_list(kind):
        def do():
            lst = state.app_whitelist if kind == "white" else state.app_blacklist
            lst.clear()
            state.save()
            render_panel()
            show_toast(f"已清空{'白' if kind == 'white' else '黑'}名单")
        confirm(f"清空{'白' if kind == 'white' else '黑'}名单",
                "这会移除名单里的所有应用，确定继续吗？", do)

    def _app_add_many(kind, names, tip_prefix=""):
        """批量加入：返回成功条数。"""
        added = 0
        for n in (names or []):
            nn = _ag.normalize(n)
            if not nn or _ag.is_safe(nn):
                continue
            white, black = state.app_whitelist, state.app_blacklist
            if nn in white or nn in black:
                continue
            (black if kind == "white" else white)[:] = [
                x for x in (black if kind == "white" else white) if x != nn]
            (white if kind == "white" else black).append(nn)
            added += 1
        if added:
            state.save()
            render_panel()
        show_toast(f"{tip_prefix}已加入{added} 个应用到{'白' if kind == 'white' else '黑'}名单"
                   if added else f"{tip_prefix}没有新应用可加入")
        return added

    def _app_batch_input(kind):
        """弹面板：输入多个进程名/路径，逗号空格换行分隔，一次批量加入。"""
        label_txt = "白" if kind == "white" else "黑"
        fld = ft.TextField(
            multiline=True, min_lines=4, max_lines=6, width=INNER_W - 60,
            text_size=10.5, hint_text="例如：chrome, msedge, qq.exe\n抖音 steam.exe obsidian",
            border_color="#E8EFEB", focused_border_color=UI["primary"])
        submit = [False]

        def do_add(e=None):
            raw = fld.value or ""
            parts = re.split(r"[,，\s、;；\n\r]+", raw.strip())
            got = _app_add_many(kind, parts, tip_prefix="批量：")
            if got:
                submit[0] = True
                close_sheet()

        def on_cancel(e=None):
            close_sheet()

        open_sheet(f"批量加入{label_txt}名单", lambda: ft.Column([
            txt("用逗号、空格或换行分隔，支持进程名或完整路径，自动去掉 .exe",
                9.5, UI["text_faint"]),
            ft.Container(height=6), fld, ft.Container(height=8),
            ft.Row([
                opt_chip("取消", False, on_cancel),
                ft.Container(width=8),
                opt_chip(f"加入{label_txt}名单", True, do_add),
            ], spacing=0),
        ], spacing=4, width=SHEET_INNER_W,
            scroll=ft.ScrollMode.AUTO))

    def _app_pick_running(kind):
        """弹面板：列出当前运行中的非系统进程，勾选后批量加入。"""
        label_txt = "白" if kind == "white" else "黑"
        existing = set(state.app_whitelist) | set(state.app_blacklist)
        cands = _ai.list_candidates(exclude=existing, limit=60)
        if not cands:
            show_toast("没读到可添加的运行中程序")
            return
        chosen = set()
        boxes = []

        def toggle(name, ctrl, val):
            if val:
                chosen.add(name)
            else:
                chosen.discard(name)

        rows = []
        for nm in cands:
            cb = ft.Checkbox(label=nm, value=False, scale=0.8,
                             on_change=lambda e, _n=nm: toggle(_n, e.control, e.control.value))
            boxes.append(cb)
            rows.append(cb)

        def do_add(e=None):
            if not chosen:
                show_toast("先勾选几个程序")
                return
            got = _app_add_many(kind, list(chosen), tip_prefix="已选：")
            if got:
                close_sheet()

        open_sheet(f"从运行中程序加入{label_txt}名单", lambda: ft.Column([
            txt(f"当前运行中的程序（已排除系统进程与已在名单中的），勾选后加入：",
                9.5, UI["text_faint"]),
            ft.Container(height=6),
            ft.Column(rows, spacing=2, scroll=ft.ScrollMode.AUTO,
                      height=min(330, 22 * len(rows) + 10)),
            ft.Container(height=8),
            ft.Row([
                opt_chip("取消", False, lambda e: close_sheet()),
                ft.Container(width=8),
                opt_chip(f"加入{label_txt}名单", True, do_add),
            ], spacing=0),
        ], spacing=4, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

    def _app_ai_recommend(kind):
        """按专注/约束目标让 AI 推荐应用，勾选后批量加入。"""
        label_txt = "白" if kind == "white" else "黑"
        if not _ai.is_configured(state):
            show_toast("请先在设置里填 AI API Key")
            return
        goal = (state.focus_goal or "").strip() or (view.get("goal_text") or "")
        fld = ft.TextField(
            value=goal, width=INNER_W - 60, text_size=10.5,
            hint_text="例如：备考研究生、写代码、少刷短视频",
            border_color="#E8EFEB", focused_border_color=UI["primary"])
        result_box = ft.Column(spacing=3, width=INNER_W - 60)
        chosen = set()
        sides = {}   # 应用名 -> white/black，AI 推荐自带的分组

        def do_recommend(e=None):
            g = (fld.value or "").strip()
            if not g:
                show_toast("先写一句你的目标")
                return
            state.focus_goal = g
            state.save()
            show_toast("AI 正在推荐应用…")

            async def _work():
                apps, err = _ai.recommend_apps(
                    state, g, state.app_whitelist, state.app_blacklist)
                result_box.controls.clear()
                if err:
                    result_box.controls.append(txt(f"推荐失败：{err}", 9.5, UI["danger"]))
                    safe_update()
                    return
                chosen.clear()
                sides.clear()
                for item in apps:
                    nm = item["name"]
                    sides[nm] = item.get("side", "white")
                    cb = ft.Checkbox(
                        label=f"{nm} · {item.get('why', '')}", value=True, scale=0.78,
                        on_change=lambda ev, _n=nm: (
                            chosen.add(_n) if ev.control.value else chosen.discard(_n)))
                    chosen.add(nm)
                    result_box.controls.append(cb)
                result_box.controls.append(
                    txt(f"共 {len(apps)} 条建议，默认全选，可取消勾选", 8.5, UI["text_faint"]))
                safe_update()

            try:
                page.run_task(_work)
            except Exception:
                show_toast("AI 推荐启动失败")

        def do_add(e=None):
            # chosen 里就是当前勾选项；不要再遍历 controls 去读 c.label——
            # 其中混有 ft.Text，没有 label 属性，会直接 AttributeError。
            picked = list(chosen)
            if not picked:
                show_toast("先让 AI 推荐，再勾选要加的应用")
                return
            # AI 的 side 要各归各位：白名单建议进白名单，黑名单建议进黑名单，
            # 不能一律加到打开面板时选的那一侧。
            groups = {"white": [], "black": []}
            for n in picked:
                groups["black" if sides.get(n) == "black" else "white"].append(n)
            got = False
            if groups["white"]:
                got = bool(_app_add_many("white", groups["white"], tip_prefix="AI：")) or got
            if groups["black"]:
                got = bool(_app_add_many("black", groups["black"], tip_prefix="AI：")) or got
            if got:
                close_sheet()

        open_sheet(f"AI 推荐加入{label_txt}名单", lambda: ft.Column([
            txt("写一句目标，AI 会推荐适合加入该名单的常用应用",
                9.5, UI["text_faint"]),
            ft.Container(height=6), fld, ft.Container(height=6),
            ft.Row([
                opt_chip("AI 推荐", True, do_recommend),
                ft.Container(width=8),
                opt_chip(f"加入{label_txt}名单", False, do_add),
            ], spacing=0),
            ft.Container(height=8), result_box,
        ], spacing=4, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

    def app_lists_card():
        """目标页的应用名单卡片：导引 + 两个开关 + 白/黑名单 chips + 抓取按钮。

        专注页不再展示名单，只保留一句提示；名单与检测开关统一放这里。
        """
        rows = []
        rows.append(ft.Row([
            ft.Icon(ft.icons.APPS_OUTLINED, size=13, color=UI["primary"]),
            ft.Container(width=5),
            txt("应用名单 · 约束与专注共用", 10.5,
                UI["text"], ft.FontWeight.W_600, expand=True),
            txt("全局共享", 8, UI["text_faint"]),
        ], spacing=0, width=INNER_W - 24,
            vertical_alignment=ft.CrossAxisAlignment.CENTER))
        rows.append(ft.Container(height=5))

        # 导引：名单在这里统一维护，专注页只放提示
        guide = (
            "加应用四种方式：「抓取」切到目标窗口自动记下；「批量」输入多个进程名；"
            "「运行」从当前运行程序里勾选；「AI」写句目标让 AI 推荐。"
            "白名单=专注时只认名单内的应用；黑名单=列出要拦的应用。"
            "约束黑名单会「暂时禁用」：检测到先弹 5 秒提示，可点取消保留；"
            "专注时违反名单只提醒并记违规，不会强关应用。"
        )
        rows.append(ft.Container(
            content=ft.Row([
                ft.Icon(ft.icons.INFO_OUTLINE, size=11, color=UI["text_faint"]),
                ft.Container(width=4),
                txt(guide, 8.2, UI["text_faint"], max_lines=6),
            ], spacing=0, width=INNER_W - 32),
            bgcolor="#F8FBF9", border_radius=9,
            padding=ft.padding.symmetric(horizontal=7, vertical=6),
        ))
        rows.append(ft.Container(height=7))

        # 两个开关：约束拦截 + 专注名单检测，都只在目标页出现
        def _switch_row(title, sub, value, on_change):
            return ft.Container(
                content=ft.Row([
                    ft.Column([
                        txt(title, 9.8, UI["text"]),
                        txt(sub, 8, UI["text_faint"], max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS, width=INNER_W - 96),
                    ], spacing=1, width=INNER_W - 96),
                    ft.Container(width=6),
                    ft.Switch(value=value, on_change=on_change, scale=0.72),
                ], spacing=0, width=INNER_W - 30,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                bgcolor="#F8FBF9", border_radius=9,
                padding=ft.padding.symmetric(horizontal=8, vertical=4),
            )

        def _toggle_guard(e):
            state.app_guard_on = bool(e.control.value)
            state.save()
            if state.app_guard_on and not _ag.is_admin():
                show_toast("已开启；拦管理员应用需以管理员启动轻记")
            else:
                show_toast("约束应用拦截已开启" if state.app_guard_on else "约束应用拦截已关闭")

        def _toggle_focus_check(e):
            state.focus_app_check = bool(e.control.value)
            state.save()
            show_toast("专注名单检测已开启" if state.focus_app_check else "专注名单检测已关闭")

        rows.append(_switch_row(
            "约束黑名单拦截", "开启后黑名单应用运行时会被暂时禁用",
            bool(getattr(state, "app_guard_on", False)), _toggle_guard))
        rows.append(ft.Container(height=5))
        rows.append(_switch_row(
            "专注时检查名单", "违反只提醒记违规，不关闭应用",
            bool(getattr(state, "focus_app_check", False)), _toggle_focus_check))
        rows.append(ft.Container(height=4))
        rows.append(txt(f"本轮专注违规：{getattr(state, 'focus_violations', 0)} 次",
                        8.5, UI["text_faint"]))
        rows.append(ft.Container(height=7))

        # 两条名单：chips + 抓取/清空按钮
        for kind, label_txt, lst, color in (
                ("white", "白名单", state.app_whitelist, UI["green"]),
                ("black", "黑名单", state.app_blacklist, UI["danger"])):
            chips = []
            for nm in lst[:12]:
                chips.append(ft.Container(
                    content=ft.Row([
                        txt(nm, 8.5, color),
                        ft.Container(
                            content=ft.Icon(ft.icons.CLOSE, size=8, color=UI["text_faint"]),
                            width=13, height=13, alignment=ft.alignment.center,
                            on_click=lambda e, _k=kind, _n=nm: _app_member_remove(_k, _n),
                        ),
                    ], spacing=2),
                    bgcolor=a(color, 0.10), border_radius=7,
                    padding=ft.padding.symmetric(horizontal=5, vertical=3),
                ))
            if not chips:
                chips = [txt("（空）", 8.5, UI["text_faint"])]
            rows.append(ft.Row([
                txt(label_txt, 9, UI["text_sub"], ft.FontWeight.W_600),
                ft.Container(width=6),
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.ADD, size=9, color="#FFFFFF"),
                        txt("抓取", 8, "#FFFFFF"),
                    ], spacing=1),
                    bgcolor=color, border_radius=7,
                    padding=ft.padding.symmetric(horizontal=6, vertical=3),
                    tooltip=f"抓取当前窗口加入{label_txt}",
                    on_click=lambda e, _k=kind: _app_capture(_k), ink=True,
                ),
                ft.Container(width=5),
                ft.Container(
                    content=txt("批量", 8, UI["primary"]),
                    tooltip="输入多个进程名批量加入",
                    on_click=lambda e, _k=kind: _app_batch_input(_k), ink=True,
                ),
                ft.Container(width=5),
                ft.Container(
                    content=txt("运行", 8, UI["primary"]),
                    tooltip="从当前运行中的程序勾选加入",
                    on_click=lambda e, _k=kind: _app_pick_running(_k), ink=True,
                ),
                ft.Container(width=5),
                ft.Container(
                    content=txt("AI", 8, UI["green"]),
                    tooltip="按目标让 AI 推荐应用并加入",
                    on_click=lambda e, _k=kind: _app_ai_recommend(_k), ink=True,
                ),
                ft.Container(width=5),
                ft.Container(
                    content=txt("清空", 8, UI["text_faint"]),
                    on_click=lambda e, _k=kind: _app_clear_list(_k), ink=True,
                ),
            ], spacing=0, width=INNER_W - 30,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
            rows.append(ft.Container(height=4))
            rows.append(ft.Row(chips, spacing=4, wrap=True, width=INNER_W - 30))
            rows.append(ft.Container(height=8))

        return ft.Container(
            content=ft.Column(rows, spacing=0, width=INNER_W - 24),
            width=INNER_W, padding=ft.padding.symmetric(horizontal=12, vertical=10),
            bgcolor="#FFFFFF", border_radius=13,
            border=ft.border.all(1, a(UI["primary"], 0.14)),
        )

    def build_goals():
        cards = []
        for it in state.items:
            t = it.get("type")
            if t not in ("habit", "limit"):
                continue
            color = TYPES[t]["color"]
            extra_controls = []
            if t == "limit":
                used, key, label, limit = limit_usage(it)
                left = max(0, limit - used)
                ratio = 1.0 if limit <= 0 else max(0.0, min(1.0, left / float(limit)))
                low = limit > 0 and left <= max(1, limit // 4)
                sub = f"{label}还能 {left} 次" if limit else f"{label}一次都不许哦"
                if low:
                    sub = f"⚠ {label}只剩 {left} 次了"
                _rt = (it.get("reminderTime") or "").strip()
                if _rt:
                    sub += f" · 每天 {_rt} 打卡"
                right = f"{used}/{limit}" if limit else f"{used} 次"
                mini = lambda ic, tip, fn, clr: ft.Container(
                    content=ft.Row([ft.Icon(ic, size=11, color=clr),
                                    txt(tip, 8.5, clr)], spacing=2),
                    padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    bgcolor=a(clr, 0.10), border_radius=8, ink=True, on_click=fn)
                extra_controls = [ft.Container(height=6), ft.Row([
                    mini(ft.icons.ADD, "用一次", lambda e, _id=it["id"]: use_limit(_id), color),
                    ft.Container(width=6),
                    mini(ft.icons.UNDO, "撤销", lambda e, _id=it["id"]: undo_limit(_id), UI["text_sub"]),
                ], spacing=0)]
            else:
                rt = it.get("reminderTime") or ""
                sub = f"每天 {rt} 定点提醒" if rt else "每天坚持一点点"
                checked = was_checked(it, today_key())
                ratio = 1.0 if checked else 0.0
                right = "今天已打卡" if checked else "今天待打卡"
            warn = (t == "limit" and limit > 0 and left <= max(1, limit // 4))
            head_row = ft.GestureDetector(
                content=ft.Row([
                    txt(it.get("title", ""), 12, UI["text"], ft.FontWeight.W_500,
                        expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    txt(right, 9, UI["danger"] if warn else color),
                ], spacing=8, width=ROW_W - 24,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                on_tap=lambda e, _it=it: open_editor(_it),
            )
            controls = [
                head_row,
                ft.Container(height=6),
                ft.ProgressBar(value=ratio, bar_height=3,
                               color=UI["danger"] if warn else color,
                               bgcolor=a(color, 0.14), border_radius=2),
                ft.Container(height=5),
                txt(sub, 9, UI["danger"] if warn else UI["text_faint"]),
            ] + extra_controls + [ft.Container(height=8), checkin_strip(it, color)]
            cards.append(ft.Container(
                content=ft.Column(controls, spacing=0),
                width=ROW_W,
                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                bgcolor="#FFFFFF", border_radius=13,
                border=ft.border.all(1, a("#26332D", 0.05)),
                shadow=ft.BoxShadow(blur_radius=7, color=a(UI["shadow"], 0.05),
                                    offset=ft.Offset(0, 2)),
            ))
        # habit/limit 前置，AI 目标与复盘 + 应用名单管控后置
        bottom = [app_lists_card(), ai_goal_card()]
        if len(cards) == 1:
            cards.append(empty_hint("还没有习惯或约束\n点右边的小圆钮加一个吧"))
        return ft.Column(cards + bottom, spacing=7, scroll=ft.ScrollMode.AUTO, expand=True,
                         width=INNER_W)

    def stat_tile(label, value, color):
        # 字号走 txt() 会按 UI_SCALE 放大，卡片高度和 padding 必须一起放大，
        # 否则大窗口下数字和标签会把 72 高的卡片撑破，标签下半截被裁掉。
        return ft.Container(
            content=ft.Column([
                txt(value, 19, color, ft.FontWeight.W_700),
                ft.Container(height=1),
                txt(label, 9, UI["text_faint"]),
            ], spacing=0),
            padding=ft.padding.symmetric(horizontal=sc(12), vertical=sc(9)),
            height=sc(72),
            bgcolor="#FFFFFF", border_radius=16,
            border=ft.border.all(1, a(UI["shadow"], 0.05)),
            shadow=ft.BoxShadow(blur_radius=11, color=a(UI["shadow"], 0.07),
                                spread_radius=-2, offset=ft.Offset(0, 3)),
            expand=True,
        )

    def build_stats():
        total = len(state.items)
        done = sum(1 for x in state.items if x.get("done"))
        rate = f"{int(done * 100 / total)}%" if total else "—"
        goals = sum(1 for x in state.items if x.get("type") in ("habit", "limit"))
        # 今天完成：doneAt 是毫秒时间戳，转成日期再比对
        today_key = datetime.now().strftime("%Y-%m-%d")
        def _done_day(x):
            v = x.get("doneAt")
            if not v:
                return ""
            try:
                return datetime.fromtimestamp(int(v) / 1000).strftime("%Y-%m-%d")
            except Exception:
                return ""
        done_today = sum(1 for x in state.items
                         if x.get("done") and _done_day(x) == today_key)
        tiles = [
            ("全部事项", str(total), UI["text"]),
            ("已完成", str(done), UI["green"]),
            ("完成率", rate, UI["primary_deep"]),
            ("今天完成", str(done_today), UI["blue"]),
        ]
        head = ft.Column([
            ft.Row([stat_tile(*tiles[0]), ft.Container(width=7), stat_tile(*tiles[1])],
                   spacing=0, width=INNER_W),
            ft.Container(height=7),
            ft.Row([stat_tile(*tiles[2]), ft.Container(width=7), stat_tile(*tiles[3])],
                   spacing=0, width=INNER_W),
        ], spacing=0, width=INNER_W)

        # 专注统计：今日完成次数 + 今日专注分钟（来自专注模式记录）
        import focus as _focus_stats
        _fn, _fm = _focus_stats.today_stats(getattr(state, "focus_records", []))
        focus_head = ft.Column([
            label("专注"),
            ft.Container(height=2),
            ft.Row([
                stat_tile("今日专注次数", str(_fn), UI["primary_deep"]),
                ft.Container(width=7),
                stat_tile("今日专注分钟", str(_fm), UI["green"]),
            ], spacing=0, width=INNER_W),
        ], spacing=0, width=INNER_W)

        # 按类型的分布条：一眼看出时间都花在哪类事项上
        counts = {}
        for x in state.items:
            k = x.get("type", "todo")
            counts[k] = counts.get(k, 0) + 1
        type_rows = []
        if counts:
            for k, n in sorted(counts.items(), key=lambda kv: -kv[1]):
                meta = TYPES.get(k, TYPES["todo"])
                frac = n / float(total) if total else 0
                type_rows.append(ft.Row([
                    ft.Container(width=7, height=7, border_radius=4, bgcolor=meta["color"]),
                    ft.Container(width=6),
                    txt(meta["name"], 9, UI["text_sub"], width=52),
                    ft.Container(
                        content=ft.Container(
                            width=max(2, int((INNER_W - 150) * frac)),
                            height=7, border_radius=4, bgcolor=meta["color"]),
                        width=INNER_W - 150, height=7,
                        bgcolor=UI["divider"], border_radius=4),
                    ft.Container(width=6),
                    txt(str(n), 9, UI["text_faint"], width=18,
                        text_align=ft.TextAlign.RIGHT),
                ], spacing=0, width=INNER_W,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER))
            section = ft.Column([
                label("类型分布"),
                ft.Container(height=2),
                ft.Column(type_rows, spacing=6, width=INNER_W),
            ], spacing=0, width=INNER_W)
        else:
            section = empty_hint("还没有数据，记下第一件事就能看到报表")

        # ---- 习惯打卡：近 14 天完成热力（doneAt + 每日打卡格一起归集）----
        # 同一事项同一天只计一次，避免 doneAt 与 checkinDays 双重计入。
        day_seen = set()
        day_counts = {}
        for x in state.items:
            iid = x.get("id", "")
            counted = set()
            if x.get("done"):
                d = _done_day(x)
                if d and d not in counted:
                    counted.add(d)
                    day_seen.add((iid, d))
            for d in (x.get("checkinDays") or []):
                if isinstance(d, str) and len(d) == 10 and (iid, d) not in day_seen:
                    day_seen.add((iid, d))
                    counted.add(d)
            for d in counted:
                day_counts[d] = day_counts.get(d, 0) + 1
        today0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        gap = 3
        cell_w = max(16, (INNER_W - gap * 13) // 14)
        heat = []
        for i in range(13, -1, -1):
            dt = today0 - timedelta(days=i)
            n = day_counts.get(dt.strftime("%Y-%m-%d"), 0)
            bg = (UI["primary"] if n >= 3 else
                  a(UI["primary"], 0.55) if n == 2 else
                  a(UI["primary"], 0.28) if n == 1 else UI["divider"])
            heat.append(ft.Container(
                content=ft.Column([
                    txt(str(dt.day), 8, "#FFFFFF" if n else UI["text_faint"],
                        width=cell_w, text_align=ft.TextAlign.CENTER),
                    txt(str(n) if n else "·", 8, "#FFFFFF" if n else UI["text_faint"],
                        width=cell_w, text_align=ft.TextAlign.CENTER),
                ], spacing=1, width=cell_w),
                width=cell_w, height=sc(34), bgcolor=bg, border_radius=sc(7),
                alignment=ft.alignment.center,
            ))
        habit_section = ft.Column([
            txt("习惯打卡 · 近 14 天", 9.5, UI["text_sub"], ft.FontWeight.W_600),
            ft.Container(height=3),
            ft.Row(heat, spacing=gap, width=INNER_W),
        ], spacing=0, width=INNER_W)

        # ---- 周 / 月完成报表 ----
        week_start = (today0 - timedelta(days=today0.weekday())).strftime("%Y-%m-%d")
        week_done = sum(v for k, v in day_counts.items() if k >= week_start)
        month_done = sum(v for k, v in day_counts.items()
                         if k.startswith(today_key[:7]))
        week_counts = [day_counts.get((today0 - timedelta(days=i)).strftime("%Y-%m-%d"), 0)
                       for i in range(6, -1, -1)]
        max_n = max(week_counts + [1])
        week_bars = []
        for n in week_counts:
            bh = max(3, int(30 * n / max_n))
            week_bars.append(ft.Container(
                content=ft.Container(width=max(8, cell_w - 8), height=bh,
                                     bgcolor=UI["primary"], border_radius=4),
                width=max(10, cell_w - 4), height=34,
                bgcolor=a(UI["primary"], 0.08), border_radius=6,
                alignment=ft.alignment.bottom_center,
            ))
        period_section = ft.Column([
            txt(f"本周 {week_done} 件 · 本月 {month_done} 件", 9.5,
                UI["text_sub"], ft.FontWeight.W_600),
            ft.Container(height=3),
            ft.Row(week_bars, spacing=gap, width=INNER_W),
            txt("周一 → 周日", 8, UI["text_faint"]),
        ], spacing=2, width=INNER_W)

        # ---- 逾期统计 ----
        now_dt = datetime.now()
        overdue = []
        for x in state.items:
            if x.get("done"):
                continue
            ra = parse_remind(x.get("remindAt"))
            if ra and ra < now_dt:
                overdue.append(x)
        over_rows = [txt("· " + str(x.get("title", ""))[:20], 9, UI["danger"])
                     for x in overdue[:3]]
        if len(overdue) > 3:
            over_rows.append(txt(f"还有 {len(overdue) - 3} 件…", 8.5,
                                 UI["text_faint"]))
        overdue_section = ft.Column([
            txt(f"逾期未办 · {len(overdue)} 件", 9.5,
                UI["danger"] if overdue else UI["text_sub"], ft.FontWeight.W_600),
            ft.Container(height=2),
            *(over_rows if overdue else [txt("没有逾期，节奏很稳", 9, UI["text_faint"])]),
        ], spacing=2, width=INNER_W)

        # ---- 约束次数消耗可视化 ----
        limit_rows = []
        for x in state.items:
            if x.get("type") != "limit":
                continue
            used, _k, _lab, lim = limit_usage(x)
            frac = min(1.0, used / float(lim)) if lim else 0.0
            color = UI["danger"] if lim and used >= lim else UI["primary"]
            limit_rows.append(ft.Row([
                txt(str(x.get("title", ""))[:12], 9, UI["text"], width=96),
                ft.ProgressBar(value=frac, bar_height=6, color=color,
                               bgcolor=a(color, 0.12), border_radius=3,
                               width=max(40, INNER_W - 168)),
                ft.Container(width=5),
                txt(f"{used}/{lim}", 9, color, width=40,
                    text_align=ft.TextAlign.RIGHT),
            ], spacing=0, width=INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.CENTER))
        limit_section = ft.Column([
            txt("约束次数 · 本期消耗", 9.5, UI["text_sub"], ft.FontWeight.W_600),
            ft.Container(height=3),
            *(limit_rows if limit_rows
              else [txt("还没有约束目标", 9, UI["text_faint"])]),
        ], spacing=5, width=INNER_W)

        return ft.Column([
            head, ft.Container(height=10), focus_head,
            ft.Container(height=10), section,
            ft.Container(height=10), habit_section,
            ft.Container(height=10), period_section,
            ft.Container(height=10), overdue_section,
            ft.Container(height=10), limit_section,
            ft.Container(height=4),
            txt(f"目标 {goals} · 回收站 {len(state.trash)}", 8.5, UI["text_faint"]),
        ], spacing=0, width=INNER_W, height=max(120, INNER_H - 66),
           scroll=ft.ScrollMode.AUTO)

    # ============================================================
    # 专注模式（番茄钟）：计时引擎 + 面板 + 提前结束确认
    # ============================================================
    import focus as _focus

    def _focus_notify(title, body):
        """专注结束提醒：站内 Toast + 系统通知 + 可选合成音，全程不抢焦点。"""
        try:
            show_toast(title)
        except Exception:
            pass
        try:
            if system_toast_allowed():
                system_toast(title, body)
        except Exception:
            pass
        try:
            if getattr(state, "focus_sound", True):
                play_chime(2)
        except Exception:
            pass

    def _ai_review_async(focus_minutes=None):
        """专注/约束完成后异步生成 AI 点评（不阻塞计时与界面）。"""
        if not (getattr(state, "ai_review", False) and _ai.is_configured(state)):
            return
        if focus_minutes is None:
            try:
                import focus as _fr
                _fn, focus_minutes = _fr.today_stats(getattr(state, "focus_records", []))
            except Exception:
                focus_minutes = 0

        async def _work():
            text, err = _ai.review(
                state, getattr(state, "focus_goal", ""),
                getattr(state, "focus_records", []), focus_minutes,
                getattr(state, "focus_violations", 0))
            if not err and text:
                state.last_review = text[:500]
                try:
                    state.save()
                except Exception:
                    pass
                if view["tab"] == "focus":
                    render_panel()
                show_toast("AI 复盘已生成，见专注页")
            else:
                show_toast(f"AI 复盘失败：{(err or '未知错误')[:40]}")

        try:
            page.run_task(_work)
        except Exception:
            pass

    def _auto_disconnect(reason=""):
        """专注完成后自动断网（后台线程执行，避免卡住 UI）。"""
        if netctl is None:
            return
        import threading
        def _work():
            try:
                ok, msg = netctl.disconnect()
                tip = msg if ok else f"自动断网未生效：{msg}"
                show_toast_threadsafe(tip)
                _focus_notify("已自动断网" if ok else "自动断网失败", tip)
                print(f"[轻记] 自动断网({reason}): {msg}")
            except Exception as e:
                print(f"[轻记] 自动断网异常: {e}")
        try:
            threading.Thread(target=_work, daemon=True).start()
        except Exception:
            _work()

    def _auto_restore(reason=""):
        """恢复被自动断网禁用的网卡（后台线程）。"""
        if netctl is None:
            return
        import threading
        def _work():
            try:
                ok, msg = netctl.restore()
                if ok:
                    show_toast_threadsafe(msg)
                print(f"[轻记] 恢复网络({reason}): {msg}")
            except Exception as e:
                print(f"[轻记] 恢复网络异常: {e}")
        try:
            threading.Thread(target=_work, daemon=True).start()
        except Exception:
            _work()

    def _focus_on_complete(sess):
        """计时归零：写完成记录 → 提醒 → 专注后自动进休息，休息后归零。"""
        try:
            rec = _focus.make_record(sess, _focus.ST_DONE)
            state.focus_records = _focus.append_record(state.focus_records, rec)
        except Exception:
            pass
        phase = sess.get("phase", _focus.PHASE_FOCUS)
        if phase == _focus.PHASE_FOCUS:
            _ai_review_async(sess.get("minutes", state.focus_min))
            # 专注完成 → 提醒并自动进入休息
            state.focus_session = _focus.new_session(
                _focus.PHASE_BREAK, state.break_min)
            _focus_notify("专注完成，休息一下", f"已专注 {state.focus_min} 分钟，接下来休息 {state.break_min} 分钟")
            # 可选：专注完成后自动断网（默认关闭，需管理员；不影响无该习惯的用户）
            if getattr(state, "disconnect_on_focus_done", False):
                _auto_disconnect("专注完成")
        else:
            # 休息结束 → 归零；若之前被自动断网，这里恢复
            state.focus_session = None
            if netctl is not None and netctl.is_disconnected():
                _auto_restore("休息结束")
            _focus_notify("休息结束", "状态已满，可以继续下一轮专注了")
        try:
            state.save()
        except Exception:
            pass
        if view["tab"] in ("focus", "stats"):
            render_panel()

    def _launch_guard(pid, name):
        """拉起独立宽限拦截窗子进程（5 秒可取消，未取消才结束进程）。"""
        try:
            import json as _json
            import subprocess as _sp
            token = str(int(time.time() * 1000)) + str(random.randint(10, 99))
            payload = _json.dumps({"pid": int(pid), "name": name,
                                   "seconds": 5, "token": token},
                                  ensure_ascii=False)
            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--guard", payload]
            else:
                exe = sys.executable
                pyw = Path(exe).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else exe)
                script = str(Path(__file__).resolve().parent / "main.py")
                cmd = [runner, script, "--guard", payload]
            _sp.Popen(cmd, close_fds=True,
                      creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0))
            guard_rt["pending"].add(token)
            return token
        except Exception as ex:
            print(f"拉起应用拦截窗失败: {ex}")
            return None

    def _consume_guard_results():
        """读取宽限窗写回的结果，给用户明确反馈。"""
        try:
            d = _ag.guard_queue_dir()
            if not d:
                return
            for p in d.glob("r_*.json"):
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    p.unlink()
                except Exception:
                    continue
                token = str(data.get("token", ""))
                if token not in guard_rt["pending"]:
                    continue
                guard_rt["pending"].discard(token)
                name = data.get("name", "")
                action = data.get("action", "")
                if action == "cancelled":
                    show_toast(f"已保留「{name}」未关闭")
                elif action == "closed":
                    show_toast(f"已暂时禁用「{name}」")
                elif action == "failed":
                    show_toast(f"无法关闭「{name}」：{data.get('msg', '需要管理员权限')}")
        except Exception as ex:
            print(f"读取拦截结果失败: {ex}")

    def _focus_violation_hit(name, reason, notify=True):
        """记一次专注违规（名单命中与 AI 判定共用）。"""
        guard_rt["last_focus"][name] = time.time()
        state.focus_violations = getattr(state, "focus_violations", 0) + 1
        try:
            state.save()
        except Exception:
            pass
        if notify:
            show_toast(f"分心提醒：{reason}")
            try:
                if system_toast_allowed():
                    system_toast("专注分心提醒", reason[:60])
            except Exception:
                pass
        if view["tab"] in ("focus", "stats"):
            render_panel()

    def _ai_supervise_check(name, title, phase):
        """异步把当前窗口交 AI 判断是否偏离目标；失败静默不打扰。"""
        if not (getattr(state, "ai_supervise", False) and _ai.is_configured(state)):
            return
        goal = (getattr(state, "focus_goal", "") or "").strip()
        if not goal:
            return

        async def _work():
            result, err = _ai.judge_focus(state, goal, name, title, phase)
            if err or not result:
                return
            if not result.get("violate"):
                return
            reason = f"「{name}」{result.get('reason', '偏离目标')}"
            if phase == "focus":
                _focus_violation_hit(name, reason)
            else:
                # 约束场景只提醒（拦截仍由名单机制执行），避免重复记专注违规
                show_toast(f"AI 复核：{reason}")

        try:
            page.run_task(_work)
        except Exception:
            pass

    async def _app_guard_tick():
        """每 1.5s 检测前台窗口：名单判定 + AI 监督 + 约束黑名单拦截。"""
        while True:
            await asyncio.sleep(1.5)
            try:
                _consume_guard_results()
                pid, name, title = _ag.foreground_info()
                if not name or _ag.is_safe(name):
                    continue
                now = time.time()
                sess = getattr(state, "focus_session", None)
                in_focus = bool(sess and sess.get("status") == "running")
                phase = sess.get("phase", "focus") if sess else "focus"

                # 专注期间：名单违规只提醒 + 记违规（20s 冷却）
                if (in_focus and phase == "focus"
                        and getattr(state, "focus_app_check", False)):
                    if _ag.is_violation(name, state.app_whitelist, state.app_blacklist,
                                        True, True):
                        if now - guard_rt["last_focus"].get(name, 0) >= 20:
                            _focus_violation_hit(
                                name, f"检测到「{name}」，违反应用名单")

                # AI 监督：独立 25s 冷却，避免频繁请求；与名单判定互补
                if (in_focus and getattr(state, "ai_supervise", False)
                        and _ai.is_configured(state)
                        and (getattr(state, "focus_goal", "") or "").strip()):
                    if now - guard_rt["last_ai_check"].get(name, 0) >= 25:
                        guard_rt["last_ai_check"][name] = now
                        _ai_supervise_check(name, title, phase)

                # 约束黑名单：命中即弹 5 秒宽限窗（25s 冷却）
                if (getattr(state, "app_guard_on", False) and state.app_blacklist
                        and pid and name in state.app_blacklist):
                    if now - guard_rt["last_block"].get(name, 0) >= 25:
                        guard_rt["last_block"][name] = now
                        _launch_guard(pid, name)
                        show_toast(f"检测到受限应用「{name}」，5 秒后可取消保留")

                # 约束 AI 监督：开了 AI 且填了目标，命中黑名单交 AI 复核是否真违规
                if (getattr(state, "app_guard_on", False)
                        and getattr(state, "ai_supervise", False)
                        and _ai.is_configured(state)
                        and (getattr(state, "focus_goal", "") or "").strip()
                        and name in state.app_blacklist
                        and now - guard_rt["last_ai_check"].get("g_" + name, 0) >= 25):
                    guard_rt["last_ai_check"]["g_" + name] = now
                    _ai_supervise_check(name, title, "limit")
            except Exception as ex:
                print(f"应用管控检测异常: {ex}")

    async def _focus_tick():
        """每秒 tick：按绝对 endAt 判断，避免切后台/休眠后计时漂移。"""
        while True:
            await asyncio.sleep(1)
            try:
                sess = getattr(state, "focus_session", None)
                if not sess or sess.get("status") != "running":
                    continue
                remain = _focus.remain_seconds(sess)
                # 只更新大 countdown 文本，不重建整页，避免闪烁
                clock = refs.get("focus_clock")
                if clock is not None and view["tab"] == "focus":
                    new_val = _focus.format_clock(remain)
                    if clock.value != new_val:
                        clock.value = new_val
                        safe_update()
                if remain <= 0:
                    _focus_on_complete(sess)
            except Exception as ex:
                print(f"专注计时异常: {ex}")

    def _focus_start():
        if getattr(state, "focus_session", None):
            show_toast("已有进行中的专注，请先结束或暂停")
            return
        state.focus_session = _focus.new_session(
            _focus.PHASE_FOCUS, state.focus_min)
        state.focus_violations = 0   # 新的一轮专注，违规计数归零
        guard_rt["last_focus"].clear()
        state.save()
        render_panel()
        show_toast(f"开始专注 {state.focus_min} 分钟")

    def _focus_pause_resume():
        sess = getattr(state, "focus_session", None)
        if not sess:
            return
        now = time.time()
        if sess.get("status") == "running":
            _focus.pause(sess, now)
        elif sess.get("status") == "paused":
            _focus.resume(sess, now)
        state.save()
        render_panel()

    def _focus_end_confirm():
        """提前结束：二次确认，三选一。"""
        sess = getattr(state, "focus_session", None)
        if not sess:
            return

        def close():
            confirm_host.visible = False
            safe_update()

        def keep(e):
            close()  # 继续专注，什么都不改

        def abandon(e):
            close()
            sess["status"] = _focus.ST_ABANDONED
            state.focus_session = None
            state.save()
            render_panel()
            show_toast("已放弃本次专注")

        def interrupted(e):
            close()
            sess["status"] = _focus.ST_INTERRUPTED
            try:
                rec = _focus.make_record(sess, _focus.ST_INTERRUPTED)
                state.focus_records = _focus.append_record(state.focus_records, rec)
            except Exception:
                pass
            state.focus_session = None
            state.save()
            render_panel()
            show_toast("已记录为中断")

        confirm_host.content = ft.Container(
            content=ft.Column([
                txt("提前结束专注？", 12.5, UI["text"], ft.FontWeight.W_700),
                ft.Container(height=6),
                txt("本次尚未完成，请选择如何处理", 10, UI["text_sub"], max_lines=3),
                ft.Container(height=14),
                ft.Row([
                    ft.Container(
                        content=txt("继续", 10.5, UI["text_sub"], ft.FontWeight.W_600),
                        width=68, height=32, border_radius=10, bgcolor="#F4F8F6",
                        alignment=ft.alignment.center, on_click=keep, ink=True),
                    ft.Container(width=6),
                    ft.Container(
                        content=txt("放弃本次", 10.5, UI["danger"], ft.FontWeight.W_600),
                        width=76, height=32, border_radius=10, bgcolor=a(UI["danger"], 0.10),
                        alignment=ft.alignment.center, on_click=abandon, ink=True),
                    ft.Container(width=6),
                    ft.Container(
                        content=txt("记录中断", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                        width=76, height=32, border_radius=10, bgcolor=UI["primary"],
                        alignment=ft.alignment.center, on_click=interrupted, ink=True),
                ], spacing=0, width=232),
            ], spacing=0, width=250),
            padding=ft.padding.all(16), bgcolor="#FFFFFF", border_radius=16,
            shadow=ft.BoxShadow(blur_radius=26, color=a("#0E3B2A", 0.26),
                                offset=ft.Offset(0, 10)),
        )
        confirm_host.visible = True
        safe_update()

    def ai_goal_card():
        """专注/约束共用的 AI 目标 + 复盘卡片。"""
        goal_field = ft.TextField(
            value=getattr(state, "focus_goal", ""),
            hint_text="这段时间要做什么？（AI 监督与复盘依据）",
            width=INNER_W - 52, height=32, text_size=9.5,
            border_color="#E8EFEB", focused_border_color=UI["primary"],
        )

        def _save_goal(e=None):
            state.focus_goal = (goal_field.value or "").strip()
            state.save()
            show_toast("目标已保存" if state.focus_goal else "已清空目标")

        goal_field.on_blur = _save_goal
        goal_field.on_submit = _save_goal

        ai_rows = [
            ft.Row([
                ft.Icon(ft.icons.TRACK_CHANGES_OUTLINED, size=13, color=UI["primary"]),
                ft.Container(width=5),
                txt("AI 目标 / 复盘", 10, UI["text"], ft.FontWeight.W_600, expand=True),
                txt("监督依据", 8, UI["text_faint"]),
            ], spacing=0, width=INNER_W - 48,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=5),
            goal_field,
        ]
        if getattr(state, "last_review", ""):
            ai_rows += [
                ft.Container(height=7),
                txt("AI 复盘", 9, UI["text_sub"], ft.FontWeight.W_600),
                ft.Container(height=3),
                ft.Container(
                    content=txt(state.last_review, 8.8, UI["text_sub"], max_lines=8),
                    bgcolor="#F8FBF9", border_radius=8,
                    padding=ft.padding.symmetric(horizontal=7, vertical=6),
                    width=INNER_W - 52),
            ]
        elif getattr(state, "ai_review", False):
            ai_rows.append(txt("专注结束后自动生成点评", 8.5, UI["text_faint"]))
        return ft.Container(
            content=ft.Column(ai_rows, spacing=0, width=INNER_W - 24),
            width=INNER_W, padding=ft.padding.symmetric(horizontal=12, vertical=9),
            bgcolor="#FFFFFF", border_radius=13,
            border=ft.border.all(1, a(UI["primary"], 0.14)),
        )

    def build_focus():
        """专注面板：大倒计时 + 状态 + 控制按钮 + 今日统计。"""
        sess = getattr(state, "focus_session", None)
        if not sess:
            status_txt, clock, sub = "未开始", "25:00", f"专注 {state.focus_min} 分钟 · 休息 {state.break_min} 分钟"
            cap, accent = "开始专注", UI["primary"]
        else:
            phase = sess.get("phase", _focus.PHASE_FOCUS)
            running = sess.get("status") == "running"
            remain = _focus.remain_seconds(sess)
            clock = _focus.format_clock(remain)
            if phase == _focus.PHASE_BREAK:
                status_txt = "休息中" if running else "休息已暂停"
                sub = "休息一下，马上回来"
            else:
                status_txt = "专注中" if running else "已暂停"
                sub = "保持专注，别分心"
            cap = "暂停" if running else "恢复"
            accent = UI["danger"] if running else UI["primary"]

        clock_view = txt(clock, 46, accent, ft.FontWeight.W_700,
                         text_align=ft.TextAlign.CENTER)
        refs["focus_clock"] = clock_view

        # 控制按钮行
        if not sess:
            btns = [ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.PLAY_ARROW, size=15, color="#FFFFFF"),
                    ft.Container(width=5), txt(cap, 11, "#FFFFFF", ft.FontWeight.W_600),
                ], spacing=0),
                width=132, height=40, border_radius=20, bgcolor=accent,
                alignment=ft.alignment.center, ink=True, on_click=lambda e: _focus_start())]
        else:
            btns = [
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.PAUSE if sess.get("status") == "running" else ft.icons.PLAY_ARROW,
                                size=14, color="#FFFFFF"),
                        ft.Container(width=4), txt(cap, 10.5, "#FFFFFF", ft.FontWeight.W_600),
                    ], spacing=0),
                    width=100, height=38, border_radius=19, bgcolor=accent,
                    alignment=ft.alignment.center, ink=True,
                    on_click=lambda e: _focus_pause_resume()),
                ft.Container(width=8),
                ft.Container(
                    content=txt("结束", 10.5, UI["danger"], ft.FontWeight.W_600),
                    width=70, height=38, border_radius=19, bgcolor=a(UI["danger"], 0.10),
                    alignment=ft.alignment.center, ink=True,
                    on_click=lambda e: _focus_end_confirm()),
            ]

        done_n, done_min = _focus.today_stats(state.focus_records)

        # ---- 断网选项：只在专注页显式设置，启动应用本身绝不断网 ----
        def _toggle_disconnect(e):
            state.disconnect_on_focus_done = bool(e.control.value)
            state.save()
            if state.disconnect_on_focus_done and not (netctl and netctl.is_admin()):
                show_toast("已开启；断网需以管理员身份启动轻记")

        def _focus_switch_row(title, sub, value, on_change):
            return ft.Container(
                content=ft.Row([
                    ft.Column([
                        txt(title, 10.5, UI["text"]),
                        txt(sub, 8.5, UI["text_faint"], max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS, width=INNER_W - 100),
                    ], spacing=1, width=INNER_W - 100),
                    ft.Container(width=6),
                    ft.Switch(value=value, on_change=on_change, scale=0.75),
                ], spacing=0, width=INNER_W - 20,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                width=INNER_W - 20, padding=ft.padding.symmetric(horizontal=10, vertical=5),
                bgcolor="#F8FBF9", border_radius=10,
            )

        net_busy = bool(netctl and netctl.is_disconnected())
        disconnect_card = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.icons.WIFI_OFF, size=13, color=UI["text_sub"]),
                    ft.Container(width=6),
                    txt("断网选项", 10, UI["text"], ft.FontWeight.W_600, expand=True),
                    txt("仅专注完成后生效", 8, UI["text_faint"]),
                ], spacing=0, width=INNER_W - 20,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=5),
                _focus_switch_row(
                    "专注完成后断网",
                    "默认关闭；开启后进入休息时断网、休息结束自动恢复（需管理员）",
                    bool(getattr(state, "disconnect_on_focus_done", False)),
                    _toggle_disconnect),
                ft.Container(height=4),
                (ft.Row([
                    txt("⚠ 当前仍是断网状态", 9, "#D6839F", width=INNER_W - 120),
                    ft.Container(
                        content=txt("恢复网络", 9, UI["primary"], ft.FontWeight.W_600),
                        width=100, height=30, border_radius=15,
                        bgcolor=a(UI["primary"], 0.10),
                        alignment=ft.alignment.center, ink=True,
                        on_click=lambda e: _auto_restore("专注页手动")),
                ], spacing=4, width=INNER_W - 20,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER)
                 if net_busy else ft.Container(height=0)),
            ], spacing=0, width=INNER_W - 20),
            width=INNER_W,
            padding=ft.padding.symmetric(horizontal=10, vertical=9),
            bgcolor="#FFFFFF", border_radius=13,
            border=ft.border.all(1, a(UI["primary"], 0.14)),
        )

        # ---- AI 目标 + 复盘卡片（与约束页共用）----
        ai_card = ai_goal_card()

        return ft.Column([
            ft.Container(height=6),
            ft.Container(
                content=ft.Column([
                    txt(status_txt, 11, UI["text_sub"], ft.FontWeight.W_600,
                        text_align=ft.TextAlign.CENTER),
                    ft.Container(height=8),
                    clock_view,
                    ft.Container(height=8),
                    txt(sub, 9.5, UI["text_faint"], text_align=ft.TextAlign.CENTER),
                ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER),
                alignment=ft.alignment.center, width=INNER_W, height=sc(178),
            ),
            ft.Container(height=10),
            ft.Row(btns, spacing=0, alignment=ft.MainAxisAlignment.CENTER, width=INNER_W),
            ft.Container(height=16),
            ft.Row([
                stat_tile("今日专注", str(done_n), UI["primary_deep"]),
                ft.Container(width=7),
                stat_tile("专注分钟", str(done_min), UI["green"]),
            ], spacing=0, width=INNER_W),
            ft.Container(height=10),
            disconnect_card,
            ft.Container(height=10),
            ai_card,
            ft.Container(height=10),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.INFO_OUTLINE, size=12, color=UI["text_faint"]),
                    ft.Container(width=6),
                    txt("应用黑白名单与专注检测已统一放在「目标」页，这里只管专心计时。",
                        9, UI["text_faint"], expand=True),
                ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                width=INNER_W, bgcolor="#F8FBF9", border_radius=9,
                padding=ft.padding.symmetric(horizontal=10, vertical=8),
            ),
            ft.Container(height=8),
            txt("计时在后台持续，退出程序也会按结束时间恢复", 8.5, UI["text_faint"],
                text_align=ft.TextAlign.CENTER, width=INNER_W),
        ], spacing=0, width=INNER_W,
           scroll=ft.ScrollMode.AUTO, height=max(120, INNER_H - 66))

    # ============================================================
    # 课表（右侧 dock 的 course 图标单开；24×7 网格 + Excel + AI 链接）
    # ============================================================
    COURSE_COLORS = ["#34B892", "#6E9DD1", "#D59A5C", "#9884C7",
                     "#E06C75", "#5BA8A0", "#C97BA8"]

    def _course_save(courses=None, term=None):
        if courses is not None:
            state.courses = _course.dedup(courses)
        if term is not None:
            state.schedule_term = str(term)[:30]
        state.save()
        render_panel()

    def _course_color(idx):
        return COURSE_COLORS[idx % len(COURSE_COLORS)]

    def _course_delete(cid):
        state.courses = [c for c in state.courses if c.get("id") != cid]
        state.save()
        render_panel()
        show_toast("已删除这节课")

    def _course_editor(c=None):
        """单节课编辑弹窗（新增/编辑）。"""
        is_new = c is None
        c = c or {}
        tf_name = ft.TextField(
            value=c.get("name", ""), label="课程名", width=SHEET_INNER_W - 30,
            text_size=11, border_color="#E8EFEB", focused_border_color=UI["primary"])
        dd_day = ft.Dropdown(
            value=str(c.get("day", 1)),
            options=[ft.dropdown.Option(str(i), _course.DAYS[i - 1]) for i in range(1, 8)],
            label="星期", width=(SHEET_INNER_W - 40) // 2, text_size=11)
        tf_start = ft.TextField(
            value=_course.hour_label(c.get("start", 8.0)), label="开始 (如 8:30)",
            width=(SHEET_INNER_W - 40) // 2, text_size=11, keyboard_type=ft.KeyboardType.TEXT)
        tf_end = ft.TextField(
            value=_course.hour_label(c.get("end", 9.5)), label="结束 (如 10:00)",
            width=(SHEET_INNER_W - 40) // 2, text_size=11, keyboard_type=ft.KeyboardType.TEXT)
        tf_teacher = ft.TextField(
            value=c.get("teacher", ""), label="教师（可选）",
            width=(SHEET_INNER_W - 40) // 2, text_size=11)
        tf_place = ft.TextField(
            value=c.get("place", ""), label="地点（可选）",
            width=SHEET_INNER_W - 30, text_size=11, border_color="#E8EFEB")
        tf_weeks = ft.TextField(
            value=c.get("weeks", ""), label="周数（可选，如 1-16周）",
            width=SHEET_INNER_W - 30, text_size=11)

        def do_save(e=None):
            name = (tf_name.value or "").strip()
            if not name:
                show_toast("先写课程名")
                return
            st = _course.clock_to_hour(tf_start.value)
            en = _course.clock_to_hour(tf_end.value)
            if st is None or en is None or en <= st:
                show_toast("时间格式不对，结束要晚于开始")
                return
            item = {
                "id": c.get("id") or uid(), "name": name,
                "day": int(dd_day.value or 1), "start": st, "end": en,
                "teacher": (tf_teacher.value or "").strip(),
                "place": (tf_place.value or "").strip(),
                "weeks": (tf_weeks.value or "").strip(),
                "color": c.get("color") or _course_color(len(state.courses)),
            }
            rows = [x for x in state.courses if x.get("id") != item["id"]]
            rows.append(item)
            _course_save(rows)
            close_sheet()
            show_toast("课程已保存")

        open_sheet("编辑课程" if not is_new else "添加课程", lambda: ft.Column([
            tf_name, ft.Container(height=6),
            ft.Row([dd_day, tf_start], spacing=8),
            ft.Container(height=6),
            ft.Row([tf_end, tf_teacher], spacing=8),
            ft.Container(height=6), tf_place,
            ft.Container(height=6), tf_weeks,
            ft.Container(height=10),
            ft.Row([
                opt_chip("取消", False, lambda e: close_sheet()),
                ft.Container(width=8),
                opt_chip("保存", True, do_save),
            ], spacing=0),
        ], spacing=2, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

    def _course_cell_click(day, hour, course):
        """网格点击：移动模式→落位；否则有课→编辑，空格→新增。"""
        moving = view.get("course_move_id")
        if moving:
            # 落位：把正在移动的课挪到目标时段（保持原有持续时长）
            src = next((c for c in state.courses if c.get("id") == moving), None)
            if src and not course:
                dur = max(1.0, float(src.get("end", 0)) - float(src.get("start", 0)))
                src["day"] = day
                src["start"] = float(hour)
                src["end"] = float(hour) + dur
                view["course_move_id"] = None
                _course_save(list(state.courses))
                show_toast(f"已移动到 {_course.DAYS[day-1]} {hour}:00")
            else:
                show_toast("目标时段已有课，请先取消移动")
            return
        if course:
            _course_editor(dict(course))
        else:
            _course_editor({"day": day, "start": float(hour), "end": float(hour) + 1.0})

    def _course_cell_long(course):
        """长按已有课：进入移动模式，再点目标格完成挪动。"""
        if not course:
            return
        view["course_move_id"] = course.get("id")
        show_toast(f"已选中「{course.get('name','课程')}」· 点目标格移动，长按取消")

    def _course_zoom_change(delta):
        cur = float(view.get("course_zoom", 1.0))
        new = min(2.2, max(0.7, round(cur + delta, 1)))
        if new != cur:
            view["course_zoom"] = new
            render_panel()

    def build_schedule_grid():
        """24×7 网格：点空格加课、点课编辑、长按课进入移动模式；右下角缩放。"""
        hours = list(range(8, 22))
        zoom = float(view.get("course_zoom", 1.0))
        cell_w = max(34, int((INNER_W - 34) / 7 * zoom))
        cell_h = max(26, int(22 * zoom))
        head = ft.Row(
            [ft.Container(txt(d[1:], 8, UI["text_sub"], width=cell_w,
                              text_align=ft.TextAlign.CENTER), width=cell_w)
             for d in _course.DAYS], spacing=2)
        grid_rows = [head]
        moving = view.get("course_move_id")
        for h in hours:
            cells = [ft.Container(txt(f"{h}", 7.5, UI["text_faint"], width=20), width=20)]
            for day in range(1, 8):
                has = [c for c in state.courses
                       if c.get("day") == day and c.get("start", 0) <= h < c.get("end", 0)]
                course = has[0] if has else None
                is_moving = bool(course and moving and course.get("id") == moving)
                bg = (course.get("color", UI["primary"]) if course else "#F4F7F5")
                if is_moving:
                    bg = "#F0A500"  # 待移动高亮
                lbl = (course.get("name", "")[:5] if course else "")
                # 用 GestureDetector 包裹，on_tap 负责点击，on_long_press_start 负责长按
                # Container 的 on_long_press 在部分 Flet 0.24 环境下不触发，GestureDetector 更可靠
                cell_content = ft.Container(
                    content=txt(lbl, 7.5 if not is_moving else 8,
                                "#FFFFFF" if course else UI["text_faint"],
                                width=cell_w - 4, text_align=ft.TextAlign.CENTER,
                                max_lines=2, weight=ft.FontWeight.W_600 if is_moving else ft.FontWeight.W_400),
                    width=cell_w, height=cell_h, bgcolor=bg, border_radius=5,
                    border=ft.border.all(2, "#F0A500") if is_moving else None,
                    alignment=ft.alignment.center,
                tooltip=(f"{_course.DAYS[day-1]} {h}:00 · "
                         + ("点目标格移动" if moving else ("点按编辑·长按移动" if course else "点击加课"))),
                )

                # 用函数工厂捕获当前循环变量的值，避免lambda延迟求值问题
                def make_tap(_day=day, _h=h, _course=course):
                    def tap(e=None):
                        _course_cell_click(_day, _h, _course)
                    return tap

                def make_long(_course=course):
                    def long(e=None):
                        _course_cell_long(_course)
                    return long

                cells.append(ft.GestureDetector(
                    content=cell_content,
                    on_tap=make_tap(),
                    on_long_press_start=make_long(),
                ))
            grid_rows.append(ft.Row(cells, spacing=2))

        # 右下角放大/缩小按钮
        zoom_row = ft.Row([
            ft.Container(expand=True),
            ft.Container(
                content=ft.Icon(ft.icons.REMOVE, size=12, color=UI["text_sub"]),
                width=24, height=24, border_radius=12, bgcolor="#EEF3F0",
                alignment=ft.alignment.center, ink=True, tooltip="缩小网格",
                on_click=lambda e: _course_zoom_change(-0.2)),
            ft.Container(width=6),
            txt(f"{int(zoom * 100)}%", 8.5, UI["text_faint"]),
            ft.Container(width=6),
            ft.Container(
                content=ft.Icon(ft.icons.ADD, size=12, color=UI["text_sub"]),
                width=24, height=24, border_radius=12, bgcolor="#EEF3F0",
                alignment=ft.alignment.center, ink=True, tooltip="放大网格",
                on_click=lambda e: _course_zoom_change(0.2)),
        ], spacing=0, width=INNER_W)

        hint = txt("点空格加课 · 点课程编辑 · 长按课程后点目标格移动",
                   8, UI["text_faint"])
        return ft.Column([
            ft.Column(grid_rows, spacing=2, width=INNER_W, scroll=ft.ScrollMode.AUTO),
            ft.Container(height=4),
            hint,
            ft.Container(height=4),
            zoom_row,
        ], spacing=0, width=INNER_W)

    def build_week_view():
        """周视图：按天列出课程卡片（三屏通用，竖向滚动）。"""
        if not state.courses:
            return empty_hint("还没有课程\n点下面「导入课表」或「手动添加」")
        cards = []
        for day in range(1, 8):
            day_courses = sorted(
                [c for c in state.courses if c.get("day") == day],
                key=lambda x: x.get("start", 0))
            rows = []
            for c in day_courses:
                rows.append(ft.Row([
                    ft.Container(width=3, height=27, border_radius=2,
                                 bgcolor=c.get("color", UI["primary"])),
                    ft.Container(width=4),
                    ft.Column([
                        txt(c.get("name", ""), 10, UI["text"], ft.FontWeight.W_600),
                        txt(f"{_course.hour_label(c.get('start',0))}-{_course.hour_label(c.get('end',0))}"
                            + (f" · {c.get('place')}" if c.get("place") else ""),
                            8, UI["text_faint"]),
                    ], spacing=1, expand=True),
                    ft.Container(
                        content=ft.Icon(ft.icons.DELETE_OUTLINE, size=11,
                                        color=UI["text_faint"]),
                        width=20, height=20, alignment=ft.alignment.center, ink=True,
                        tooltip="删除这节",
                        on_click=lambda e, _id=c.get("id"): _course_delete(_id)),
                ], spacing=0, width=INNER_W - 40,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER))
            if rows:
                cards.append(ft.Container(
                    content=ft.Column([
                        txt(_course.DAYS[day - 1], 9.5, UI["primary_deep"],
                            ft.FontWeight.W_700),
                        ft.Container(height=3),
                    ] + rows, spacing=3, width=INNER_W - 28),
                    bgcolor="#FFFFFF", border_radius=10,
                    padding=ft.padding.symmetric(horizontal=8, vertical=7),
                    border=ft.border.all(1, a(UI["shadow"], 0.05)),
                ))
        return ft.Column(cards, spacing=6, width=INNER_W, scroll=ft.ScrollMode.AUTO)

    def _course_import_result(courses, err, src=""):
        """统一的导入结果处理：确认后覆盖课表。"""
        if err:
            show_toast(f"导入失败：{err}")
            return
        if not courses:
            show_toast("没识别到课程")
            return

        def do_apply():
            for i, c in enumerate(courses):
                c.setdefault("id", uid())
                c.setdefault("color", _course_color(len(state.courses) + i))
            _course_save(courses)
            close_sheet()
            show_toast(f"已导入 {len(courses)} 节课")

        preview = ft.Column([
            txt(f"{c.get('name','')} · {_course.DAYS[c.get('day',1)-1]} "
                f"{_course.hour_label(c.get('start',0))}-{_course.hour_label(c.get('end',0))}",
                9, UI["text_sub"])
            for c in courses[:30]
        ], spacing=3, scroll=ft.ScrollMode.AUTO, height=200)
        open_sheet(f"识别到 {len(courses)} 节课", lambda: ft.Column([
            txt(f"来源：{src}。确认后将覆盖现有课表。", 9, UI["text_faint"]),
            ft.Container(height=6), preview, ft.Container(height=10),
            ft.Row([
                opt_chip("取消", False, lambda e: close_sheet()),
                ft.Container(width=8),
                opt_chip("导入并覆盖", True, do_apply),
            ], spacing=0),
        ], spacing=4, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

    def _course_pick_excel():
        try:
            capture["pick"] = "course_excel"
            file_picker.pick_files(allow_multiple=False,
                                   allowed_extensions=["xlsx", "xlsm"])
        except Exception as e:
            show_toast(f"打开文件框失败：{e}")

    def on_course_excel_picked(path):
        show_toast("正在识别 Excel 课表…")

        async def _work():
            courses, err = _course.read_excel(path)
            _course_import_result(courses, err, "Excel 表格")

        try:
            page.run_task(_work)
        except Exception:
            show_toast("识别启动失败")

    def _course_download_template():
        """动态生成标准课表模板 xlsx 并保存到数据目录，提示路径。"""
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "课表"
            ws.append(["节次", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"])
            for i in range(1, 13):
                ws.append([f"{i}-{i}" if i == 1 else f"{i}"])
            p = DATA_DIR / "课表模板.xlsx"
            wb.save(str(p))
            show_toast(f"模板已生成：{p.name}（在数据目录）")
        except Exception as e:
            show_toast(f"生成模板失败：{e}")

    def _course_ai_link():
        """教务链接/复制文本 → AI 识别。"""
        if not _ai.is_configured(state):
            show_toast("请先在设置里填 AI API Key")
            return
        tf = ft.TextField(
            multiline=True, min_lines=5, max_lines=8, width=SHEET_INNER_W - 30,
            text_size=10.5,
            hint_text="粘贴教务系统课表文字 / 选课结果 / 课表链接…",
            border_color="#E8EFEB", focused_border_color=UI["primary"])

        def do_parse(e=None):
            content = (tf.value or "").strip()
            if not content:
                show_toast("先粘贴课表内容或链接")
                return
            show_toast("AI 正在识别课表…")

            async def _work():
                text, err = _ai.chat(
                    state, _course.SYS_COURSE_AI,
                    _course.ai_parse_prompt(content), timeout=35, max_tokens=1200)
                if err:
                    show_toast(f"AI 识别失败：{err[:50]}")
                    return
                courses, perr = _course.parse_ai_result(text)
                _course_import_result(courses, perr, "AI 识别")

            try:
                page.run_task(_work)
            except Exception:
                show_toast("识别启动失败")

        open_sheet("AI 识别课表", lambda: ft.Column([
            txt("把教务系统的课表文字、选课结果或课表链接粘进来，AI 会提取课程。"
                "（链接需要是可访问的文本内容）", 9, UI["text_faint"]),
            ft.Container(height=6), tf, ft.Container(height=10),
            ft.Row([
                opt_chip("取消", False, lambda e: close_sheet()),
                ft.Container(width=8),
                opt_chip("AI 识别", True, do_parse),
            ], spacing=0),
        ], spacing=4, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

    def build_schedule():
        """课表主页面：默认 24×7 网格，右上角大加号展开其他添加方式。"""
        mode = [view.get("course_mode", "grid")]  # grid / week（默认网格）
        count = len(state.courses)

        def set_mode(m):
            view["course_mode"] = m
            render_panel()

        def open_add_choices(e=None):
            """右上角大加号：选择添加课程的其他方式。"""
            if view.get("course_move_id"):
                view["course_move_id"] = None
                show_toast("已取消移动")
            open_sheet("添加课程", lambda: ft.Column([
                txt("选择一种方式把课程加进课表：", 9.5, UI["text_sub"]),
                ft.Container(height=10),
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.ADD_CIRCLE_OUTLINE, size=18, color=UI["primary"]),
                        ft.Container(width=10),
                        ft.Column([
                            txt("在网格里手动添加", 10.5, UI["text"], ft.FontWeight.W_600),
                            txt("回到 24×7 网格，点空格直接加课（默认方式）", 8.5, UI["text_faint"]),
                        ], spacing=2, expand=True),
                    ], spacing=0),
                    bgcolor="#F5FAF7", border_radius=12, padding=ft.padding.all(12),
                    ink=True, on_click=lambda e: (set_mode("grid"), close_sheet())),
                ft.Container(height=8),
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.UPLOAD_FILE, size=18, color=UI["primary"]),
                        ft.Container(width=10),
                        ft.Column([
                            txt("Excel 表格导入", 10.5, UI["text"], ft.FontWeight.W_600),
                            txt("识别教务系统导出的 xlsx 课表", 8.5, UI["text_faint"]),
                        ], spacing=2, expand=True),
                    ], spacing=0),
                    bgcolor="#F5FAF7", border_radius=12, padding=ft.padding.all(12),
                    ink=True, on_click=lambda e: (close_sheet(), _course_pick_excel())),
                ft.Container(height=8),
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.AUTO_AWESOME, size=18, color=UI["primary"]),
                        ft.Container(width=10),
                        ft.Column([
                            txt("AI 识别课表", 10.5, UI["text"], ft.FontWeight.W_600),
                            txt("粘贴教务链接/课表文字，让 AI 提取", 8.5, UI["text_faint"]),
                        ], spacing=2, expand=True),
                    ], spacing=0),
                    bgcolor="#F5FAF7", border_radius=12, padding=ft.padding.all(12),
                    ink=True, on_click=lambda e: (close_sheet(), _course_ai_link())),
                ft.Container(height=8),
                ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.DOWNLOAD, size=18, color=UI["primary"]),
                        ft.Container(width=10),
                        ft.Column([
                            txt("下载 Excel 模板", 10.5, UI["text"], ft.FontWeight.W_600),
                            txt("按标准格式填好后再导入", 8.5, UI["text_faint"]),
                        ], spacing=2, expand=True),
                    ], spacing=0),
                    bgcolor="#F5FAF7", border_radius=12, padding=ft.padding.all(12),
                    ink=True, on_click=lambda e: (close_sheet(), _course_download_template())),
            ], spacing=0, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO))

        # 视图切换（弱化为一排小字）
        toggles = ft.Row([
            opt_chip("网格", mode[0] == "grid", lambda e: set_mode("grid")),
            ft.Container(width=4),
            opt_chip("周视图", mode[0] == "week", lambda e: set_mode("week")),
        ], spacing=0, scroll=ft.ScrollMode.AUTO)

        body = build_schedule_grid() if mode[0] == "grid" else build_week_view()

        # 下一节课提示
        nxt = _course.next_course(state.courses)
        next_card = ft.Container(height=0)
        if nxt:
            next_card = ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.SCHEDULE, size=12, color=UI["primary"]),
                    ft.Container(width=5),
                    txt(f"下一节：{nxt.get('name')} · {_course.DAYS[nxt['day']-1]} "
                        f"{_course.hour_label(nxt['start'])}", 9, UI["text_sub"]),
                ], spacing=0),
                bgcolor="#F2F8F5", border_radius=9,
                padding=ft.padding.symmetric(horizontal=8, vertical=6),
                width=INNER_W)

        return ft.Column([
            ft.Row([
                txt(f"共 {count} 节课" + (f" · {state.schedule_term}" if state.schedule_term else ""),
                    9, UI["text_faint"], expand=True),
                # 右上角大加号：主入口
                ft.Container(
                    content=ft.Icon(ft.icons.ADD, size=18, color="#FFFFFF"),
                    width=38, height=38, border_radius=19, bgcolor=UI["primary"],
                    alignment=ft.alignment.center, ink=True, tooltip="添加课程",
                    shadow=ft.BoxShadow(blur_radius=12, color=a(UI["primary"], 0.42),
                                        offset=ft.Offset(0, 3)),
                    on_click=open_add_choices),
                ft.Container(width=8),
                ft.Container(
                    content=ft.Icon(ft.icons.DELETE_OUTLINE, size=12, color=UI["text_faint"]),
                    width=26, height=26, border_radius=13, alignment=ft.alignment.center,
                    ink=True, tooltip="清空课表",
                    on_click=lambda e: confirm("清空课表", "确定删除所有课程？",
                                               lambda: _course_save([]))),
            ], spacing=0, width=INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=4), toggles,
            ft.Container(height=6), next_card,
            ft.Container(height=6), body,
        ], spacing=0, width=INNER_W, scroll=ft.ScrollMode.AUTO,
            height=max(120, INNER_H - 20))

    def build_progress():
        """面板顶部的完成进度条（勾掉一条就往前走一点）。"""
        total = len(state.items)
        done = sum(1 for x in state.items if x.get("done"))
        if total <= 0:
            return ft.Container(height=0)
        ratio = done / float(total)
        label = f"{done}/{total}"
        return ft.Row([
            ft.ProgressBar(value=ratio, bar_height=5, color=UI["primary"],
                           bgcolor=a(UI["primary"], 0.12), border_radius=3,
                           width=INNER_W - 46),
            ft.Container(width=6),
            ft.Container(
                content=txt(label, 9.5, UI["primary_deep"], ft.FontWeight.W_600),
                width=40, alignment=ft.alignment.center_right,
            ),
        ], spacing=0, width=INNER_W,
            vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def build_quadrant_tabs():
        """四象限小卡：一次只看一块，点哪块看哪块。"""
        cells = []
        cell_w = (INNER_W - 12) // 4
        for k in QUADRANT_ORDER:
            q = QUADRANTS[k]
            n = sum(1 for it in state.items
                    if not it.get("done") and quadrant_of(it) == k)
            active = view.get("q", "q1") == k
            cells.append(ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Container(width=7, height=7, border_radius=4,
                                     bgcolor=q["color"]),
                        ft.Container(expand=True),
                        txt(str(n), 10.5, q["color"], ft.FontWeight.W_700),
                    ], spacing=0, width=cell_w - 16,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    txt(q["name"], 8.5,
                        UI["text"] if active else UI["text_sub"],
                        ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
                ], spacing=sc(4)),
                width=cell_w, height=sc(44),
                padding=ft.padding.symmetric(horizontal=sc(8), vertical=sc(7)),
                bgcolor=q["bg"] if active else "#F8FBF9",
                border=ft.border.all(1.5 if active else 1,
                                     q["color"] if active else "#EDF2EF"),
                border_radius=11,
                on_click=lambda e, _k=k: pick_quadrant(_k), ink=True,
            ))
        return ft.Row(cells, spacing=4, width=INNER_W)

    def pick_quadrant(k):
        view["q"] = k
        view["q_manual"] = True
        render_panel()

    def auto_quadrant():
        """第一次进来时，先落在有事的那一块；全空就落在「重要且紧急」。"""
        if view.get("q_manual"):
            return view.get("q", "q1")
        for k in QUADRANT_ORDER:
            if any(not it.get("done") and quadrant_of(it) == k for it in state.items):
                return k
        return "q1"

    def build_tag_filter():
        """标签筛选条：全部 + 各标签，选中态用主色。没有标签时不占位。"""
        if not state.tags:
            return ft.Container(height=0)
        cur = view.get("tag")

        def pick(tid):
            view["tag"] = None if cur == tid else tid
            render_panel()

        chips_ = [ft.Container(
            content=txt("全部", 9, UI["primary"] if cur is None else UI["text_sub"],
                        ft.FontWeight.W_600 if cur is None else ft.FontWeight.W_400),
            padding=ft.padding.symmetric(horizontal=10, vertical=4),
            bgcolor=UI["primary_soft"] if cur is None else a("#FFFFFF", 0.01),
            border=ft.border.all(1, a(UI["primary"], 0.35) if cur is None else a(UI["shadow"], 0.10)),
            border_radius=11, on_click=lambda e: pick(None), ink=True,
        )]
        for t in state.tags:
            active = cur == t["id"]
            chips_.append(ft.Container(
                content=txt(t["name"], 9, t["color"] if active else UI["text_sub"],
                            ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
                padding=ft.padding.symmetric(horizontal=10, vertical=4),
                bgcolor=t["bg"] if active and "bg" in t else (
                    a(t["color"], 0.10) if active else a("#FFFFFF", 0.01)),
                border=ft.border.all(1, a(t["color"], 0.35) if active else a(UI["shadow"], 0.10)),
                border_radius=11,
                on_click=lambda e, _tid=t["id"]: pick(_tid), ink=True,
            ))
        return ft.Container(
            content=ft.Row(chips_, spacing=5, scroll=ft.ScrollMode.AUTO,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=INNER_W,
        )

    def mini_row(it, qcolor):
        """宫格里的紧凑任务行：勾选圈 + 单行标题 + 提醒时间。"""
        iid = it.get("id")

        def toggle_done(e):
            if not bool(it.get("done")):
                complete_with_feedback(it)
            else:
                it["done"] = False
                it.pop("doneAt", None)
                state.save()
                render_panel()

        when, _late = remind_label(it)
        _mini_completing = (completing["id"] == iid and not it.get("done"))
        row = ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Icon(ft.icons.CHECK, size=sc(9), color="#FFFFFF"),
                    width=sc(14), height=sc(14), border_radius=sc(7),
                    bgcolor=qcolor, alignment=ft.alignment.center,
                    on_click=toggle_done, ink=True,
                ),
                ft.Container(width=sc(6)),
                txt(it.get("title", ""), 10,
                    "#FFFFFF" if _mini_completing else UI["text"],
                    weight=ft.FontWeight.W_600 if _mini_completing else ft.FontWeight.W_400,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
            ] + ([ft.Container(width=sc(4)),
                  txt(when, 8, "#FFFFFF" if _mini_completing else UI["text_faint"],
                      max_lines=1,
                      width=sc(52), overflow=ft.TextOverflow.ELLIPSIS)] if when else []),
                spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=sc(7), vertical=sc(5)),
            bgcolor=UI["primary"] if _mini_completing else "#FFFFFF", border_radius=9,
            border=ft.border.all(1, a(UI["shadow"], 0.07)),
            on_click=lambda e: row_click(it, lambda: open_editor(it)), ink=True,
        )

        def on_double(_e):
            complete_with_feedback(it)
            if sheet.visible:
                close_sheet()

        return ft.GestureDetector(content=row, on_double_tap=on_double)

    def build_quadrant_matrix():
        """今日页：一屏 2×2 四象限宫格，每格直接列该象限任务。"""
        cell_gap = 8
        cell_w = (INNER_W - cell_gap) // 2
        # 减去进度条与标题占用，宫格高度按剩余空间算（今日页无标签条）
        matrix_h = max(190, INNER_H - 64)
        cell_h = (matrix_h - cell_gap) // 2
        cells = []
        for k in QUADRANT_ORDER:
            q = QUADRANTS[k]
            items = [x for x in state.items
                     if not x.get("done") and quadrant_of(x) == k]
            items.sort(key=lambda x: (not x.get("pinned", False),
                                      -x.get("createdAt", 0)))
            head_row = ft.Row([
                ft.Container(width=6, height=6, border_radius=3, bgcolor=q["color"]),
                ft.Container(width=5),
                txt(q["name"], 9, q["color"], ft.FontWeight.W_700, expand=True,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                txt(str(len(items)), 9, q["color"], ft.FontWeight.W_700),
                ft.Container(width=3),
                ft.Container(
                    content=ft.Icon(ft.icons.OPEN_IN_FULL, size=11, color=q["color"]),
                    width=18, height=18, border_radius=9,
                    bgcolor=a(q["color"], 0.10), alignment=ft.alignment.center,
                    on_click=lambda e, _k=k: zoom_quadrant(_k), ink=True,
                ),
                ft.Container(width=3),
                ft.Container(
                    content=ft.Icon(ft.icons.ADD, size=11, color=q["color"]),
                    width=18, height=18, border_radius=9,
                    bgcolor=a(q["color"], 0.10), alignment=ft.alignment.center,
                    on_click=lambda e, _k=k: add_in_quadrant(_k), ink=True,
                ),
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER)
            if items:
                body_col = ft.Column(
                    [mini_row(it, q["color"]) for it in items[:8]],
                    spacing=5, scroll=ft.ScrollMode.AUTO, expand=True)
            else:
                body_col = ft.Container(
                    content=txt("空着 · 点 + 记一件", 8.5, UI["text_faint"],
                                text_align=ft.TextAlign.CENTER),
                    alignment=ft.alignment.center, expand=True)
            cells.append(ft.Container(
                content=ft.Column([
                    head_row, ft.Container(height=6), body_col,
                ], spacing=0, expand=True),
                width=cell_w, height=cell_h,
                padding=ft.padding.symmetric(horizontal=8, vertical=8),
                bgcolor=q["bg"], border_radius=14,
                border=ft.border.all(1, a(q["color"], 0.22)),
            ))
        # 2×2：q1 q2 / q3 q4
        return ft.Column([
            ft.Row(cells[:2], spacing=cell_gap, width=INNER_W, expand=True),
            ft.Container(height=cell_gap),
            ft.Row(cells[2:], spacing=cell_gap, width=INNER_W, expand=True),
        ], spacing=0, width=INNER_W, height=matrix_h)

    def add_in_quadrant(k):
        """从象限格直接新建，预置重要/紧急。"""
        q = QUADRANTS[k]
        # 先改默认象限再打开，编辑器构建表单时会读到 form["prio"]
        reset_form()
        form["prio"] = k
        form["type"] = "todo"
        f_rdate.value = datetime.now().strftime("%Y-%m-%d")
        open_sheet(f"新建 · {q['name']}", build_editor_body)

    def zoom_quadrant(k):
        """点象限的放大按钮：进入该象限详情，并记住它作为下次优先展示。"""
        view["q_zoom"] = k
        state.last_quadrant = k
        state.save()
        render_panel()

    def build_quadrant_zoom(k):
        """象限放大视图：返回条 + 该象限全部未完成任务（完整任务行）。"""
        q = QUADRANTS[k]
        items = [x for x in state.items
                 if not x.get("done") and quadrant_of(x) == k]
        items.sort(key=lambda x: (not x.get("pinned", False),
                                  -x.get("createdAt", 0)))
        back = ft.Container(
            content=ft.Row([
                ft.Icon(ft.icons.ARROW_BACK_IOS, size=13, color=UI["primary"]),
                ft.Container(width=6),
                txt("返回四象限", 9.5, UI["primary"], ft.FontWeight.W_600),
                ft.Container(expand=True),
                ft.Container(width=7, height=7, border_radius=4, bgcolor=q["color"]),
                ft.Container(width=5),
                txt(q["name"], 9.5, q["color"], ft.FontWeight.W_700),
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            on_click=lambda e: close_quadrant_zoom(), ink=True,
            padding=ft.padding.symmetric(horizontal=10, vertical=8),
            bgcolor=q["bg"], border_radius=12,
            border=ft.border.all(1, a(q["color"], 0.25)),
            width=INNER_W,
        )
        if items:
            body = ft.Column([build_row(it) for it in items],
                             spacing=7, scroll=ft.ScrollMode.AUTO,
                             expand=True, width=INNER_W)
        else:
            body = ft.Container(
                content=ft.Column([
                    ft.Icon(ft.icons.INBOX_OUTLINED, size=34, color=a(q["color"], 0.5)),
                    ft.Container(height=10),
                    txt("这一格还空着", 11, UI["text_sub"], ft.FontWeight.W_600),
                    ft.Container(height=4),
                    txt("点右上角 + 记一件", 9.5, UI["text_faint"]),
                ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                alignment=ft.alignment.center, expand=True, width=INNER_W)
        return ft.Column([back, ft.Container(height=9), body],
                         spacing=0, width=INNER_W, expand=True)

    def close_quadrant_zoom(e=None):
        view["q_zoom"] = None
        render_panel()

    def _tag_match(it):
        tid = view.get("tag")
        if not tid:
            return True
        return tid in (it.get("tagIds") or [])

    # ---- 批量操作（清单页多选模式）----
    def toggle_multi(e=None):
        view["multi"] = not view.get("multi", False)
        view["sel"] = set()
        render_panel()

    def batch_select_all(e=None):
        s = view.setdefault("sel", set())
        all_ids = {x.get("id") for x in state.items if _tag_match(x)}
        # 已全选则取消，否则全选
        view["sel"] = set() if s == all_ids else all_ids
        render_panel()

    def _selected_items():
        s = view.get("sel", set())
        return [x for x in state.items if x.get("id") in s]

    def batch_done(e=None):
        items = _selected_items()
        if not items:
            show_toast("先勾选要处理的事项")
            return
        target = not all(bool(x.get("done")) for x in items)
        for x in items:
            if x.get("type") in ("habit", "limit"):
                # 习惯/约束批量完成=打卡；取消完成=撤销当天打卡
                set_checkin(x, today_key(), bool(target))
                continue
            x["done"] = target
            if target:
                x["doneAt"] = int(time.time() * 1000)
            else:
                x.pop("doneAt", None)
        state.save()
        show_toast(f"已把 {len(items)} 件标记为{'完成' if target else '未完成'}")
        view["sel"] = set()
        render_panel()

    def batch_move_quadrant(qk):
        items = _selected_items()
        if not items:
            show_toast("先勾选要移动的事项")
            return
        q = QUADRANTS.get(qk, QUADRANTS["q2"])
        for x in items:
            x["important"] = q["important"]
            x["urgent"] = q["urgent"]
        state.save()
        show_toast(f"已移动 {len(items)} 件到「{q['name']}」")
        view["sel"] = set()
        close_sheet()
        render_panel()

    def batch_move_sheet(e=None):
        items = _selected_items()
        if not items:
            show_toast("先勾选要移动的事项")
            return
        rows_ = []
        for qk, q in QUADRANTS.items():
            rows_.append(ft.Container(
                content=ft.Row([
                    ft.Container(width=7, height=7, border_radius=4, bgcolor=q["color"]),
                    txt(q["name"], 11, UI["text"], expand=True),
                ], spacing=8),
                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                bgcolor="#F7FAF8", border_radius=10, ink=True,
                on_click=lambda e, _k=qk: batch_move_quadrant(_k),
            ))
        open_sheet("移动到象限", lambda: ft.Column([
            txt(f"把选中的 {len(items)} 件移到：", 10, UI["text_sub"]),
            ft.Container(height=8),
        ] + rows_ + [ft.Container(height=6)], spacing=6,
            scroll=ft.ScrollMode.AUTO, width=SHEET_INNER_W))

    def batch_copy(e=None):
        items = _selected_items()
        if not items:
            show_toast("先勾选要复制的事项")
            return
        for x in items:
            cp = dict(x)
            cp["id"] = uid()
            cp["done"] = False
            cp["pinned"] = False
            cp["createdAt"] = int(time.time() * 1000)
            cp["title"] = (x.get("title", "") + "（副本）")[:40]
            state.items.insert(0, cp)
        state.save()
        show_toast(f"已复制 {len(items)} 件")
        view["sel"] = set()
        render_panel()

    def batch_delete(e=None):
        items = _selected_items()
        if not items:
            show_toast("先勾选要删除的事项")
            return
        def do():
            ids = {x.get("id") for x in items}
            keep = []
            for x in state.items:
                if x.get("id") in ids:
                    y = dict(x)
                    y["deletedAt"] = int(time.time() * 1000)
                    state.trash.insert(0, y)
                else:
                    keep.append(x)
            state.items = keep
            del state.trash[TRASH_LIMIT:]
            state.save()
            view["sel"] = set()
            render_panel()
            show_toast(f"已把 {len(items)} 件放进回收站")
        confirm("批量删除", f"把选中的 {len(items)} 件放进回收站？之后可以在回收站恢复。", do)

    def build_batch_bar():
        s = view.get("sel", set())
        all_ids = {x.get("id") for x in state.items if _tag_match(x)}
        all_on = bool(all_ids) and s == all_ids
        btn = lambda ic, tx, fn, clr=None: ft.Container(
            content=ft.Row([ft.Icon(ic, size=12, color=clr or UI["text_sub"]),
                            txt(tx, 9, clr or UI["text_sub"])], spacing=3),
            padding=ft.padding.symmetric(horizontal=8, vertical=5),
            bgcolor=a(clr or UI["shadow"], 0.08), border_radius=10,
            on_click=fn, ink=True,
        )
        return ft.Container(
            content=ft.Row([
                btn(ft.icons.SELECT_ALL, "取消全选" if all_on else "全选", batch_select_all),
                ft.Container(width=5),
                btn(ft.icons.CHECK, "完成", batch_done, UI["primary"]),
                ft.Container(width=5),
                btn(ft.icons.MOVE_DOWN, "移动", batch_move_sheet),
                ft.Container(width=5),
                btn(ft.icons.COPY_ALL, "复制", batch_copy),
                ft.Container(width=5),
                btn(ft.icons.DELETE_OUTLINE, "删除", batch_delete, UI["danger"]),
            ], spacing=0, scroll=ft.ScrollMode.AUTO,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=INNER_W,
        )

    def render_panel():
        tab = view["tab"]
        prog = ft.Container(height=0)
        if tab == "today":
            z = view.get("q_zoom")
            if z and z in QUADRANTS:
                qz = QUADRANTS[z]
                head = panel_header("今天", f"{qz['name']} · 全部任务")
                # 放大视图不重复进度条/标签条，把空间留给任务列表
                prog = ft.Container(height=0)
                body = build_quadrant_zoom(z)
            else:
                pending = [x for x in state.items if not x.get("done")]
                head = panel_header("今天", f"四象限 · {len(pending)} 件待办")
                prog = ft.Container(content=build_progress(),
                                    padding=ft.padding.only(top=6))
                body = build_quadrant_matrix()
        elif tab == "all":
            items = [x for x in state.items if _tag_match(x)]
            items.sort(key=lambda x: (bool(x.get("done")),
                                      not x.get("pinned", False),
                                      -x.get("createdAt", 0)))
            head = panel_header("全部", f"{len(items)} 件")
            multi_on = view.get("multi", False)
            sel_n = len(view.get("sel", set()))
            multi_btn = ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.CLOSE if multi_on else ft.icons.SELECT_ALL,
                            size=11, color=UI["primary"] if multi_on else UI["text_sub"]),
                    txt("退出" if multi_on else "多选", 9,
                        UI["primary"] if multi_on else UI["text_sub"]),
                ], spacing=3),
                on_click=toggle_multi, ink=True,
            )
            # 把多选按钮塞进标题行右侧（加号按钮左边）
            head.controls.insert(-1, multi_btn)
            head.controls.insert(-1, ft.Container(width=8))
            extra = []
            if multi_on:
                extra = [ft.Container(height=6), build_batch_bar(),
                         ft.Container(height=4),
                         txt(f"已选 {sel_n} 件", 8.5, UI["text_faint"])]
            prog = ft.Container(content=ft.Column([
                build_progress(),
                ft.Container(height=6),
                build_tag_filter(),
            ] + extra, spacing=0, width=INNER_W), padding=ft.padding.only(top=6))
            if items:
                body = ft.Column([build_row(it) for it in items], spacing=7,
                                 scroll=ft.ScrollMode.AUTO, expand=True,
                                 width=INNER_W)
            else:
                body = build_empty()
        elif tab == "goals":
            head = panel_header("目标", "习惯与约束", False)
            body = build_goals()
        elif tab == "focus":
            head = panel_header("专注", "番茄钟 · 一次一件事", False)
            body = build_focus()
        elif tab == "course":
            head = panel_header("课表", "一周课程安排", False)
            body = build_schedule()
        else:
            head = panel_header("统计", "一点点累积", False)
            body = build_stats()

        p = refs.get("panel")
        if p is not None:
            if PORTRAIT:
                p.left, p.top = 4, P_NAV_H + 2
                p.width, p.height = PANEL_W + 8, PANEL_H
            else:
                p.left, p.top, p.width, p.height = SIDE_W, 2, PANEL_W, PANEL_H
            p.content = ft.Column([head, prog, ft.Container(height=8), body],
                                  spacing=0, expand=True)
        m = refs.get("mascot")
        if m is not None:
            m.left, m.top = WIN_W - 84, BODY_H - 102
            # 竖屏空间窄，吉祥物收起；横屏按原来的显示规则
            m.visible = (not PORTRAIT) and (
                (tab in ("goals", "stats", "focus", "course")) or bool(
                    [x for x in state.items if tab == "all" or not x.get("done")]))
        try:
            # 气泡右边缘止于右下角徽章左侧（徽章宽 72 + 右移 58），留 8px 间距
            speech_host.left = max(4, BODY_W - 72 - 58 - 146 - 8)
            speech_host.top = (BODY_H - P_DOCK_H - 96) if PORTRAIT else (BODY_H - 96)
        except Exception:
            pass
        style_nav()
        safe_update()

    def switch_tab(key):
        view["tab"] = key
        # 离开今日页时退出象限放大态，下次回来从宫格开始
        if key != "today":
            view["q_zoom"] = None
        else:
            view["tag"] = None  # 今日按四象限，不沿用清单页的标签筛选
        # 切页时清掉标签筛选与多选态，避免跨页残留
        if key != "all":
            view["multi"] = False
            view["sel"] = set()
        if key in ("goals", "stats"):
            view["tag"] = None
        if PORTRAIT:
            # 竖屏横排导航选中态是画进控件的，需要重建整块 body 才会刷新
            body_host.controls.clear()
            body_host.controls.append(build_portrait_body())
        render_panel()

    # ============================================================
    # 右侧圆钮 + 吉祥物
    # ============================================================
    def dock_click(k):
        """右侧圆钮：按类型分流，各自预设默认值后打开编辑器。"""
        if k in ("todo", "habit", "limit", "contest", "anniversary"):
            quick_add(k)

    def build_dock():
        # 统一一套圆形按钮：默认浅底 + 主色线性图标；尺寸/间距/阴影完全一致
        circles = []
        for k, icon, tip in DOCK_SPEC:
            cs = sc(32)
            circles.append(ft.Container(
                content=ft.Icon(icon, size=sc(16), color=UI["primary_deep"]),
                width=cs, height=cs, border_radius=cs // 2, bgcolor=UI["primary_soft"],
                border=ft.border.all(1, a(UI["primary"], 0.14)),
                alignment=ft.alignment.center, tooltip=tip,
                shadow=ft.BoxShadow(blur_radius=9, color=a(UI["primary"], 0.16),
                                    offset=ft.Offset(0, 3)),
                on_click=lambda e, _k=k: dock_click(_k), ink=True,
            ))
        return ft.Container(
            content=ft.Column(circles, spacing=sc(9)),
            left=WIN_W - sc(16) - DOCK_W, top=sc(58),
            width=DOCK_W, height=DOCK_H,
            padding=ft.padding.symmetric(vertical=sc(9), horizontal=sc(5)),
            bgcolor=a("#FFFFFF", 0.82), border_radius=22,
            border=ft.border.all(1, a(UI["shadow"], 0.05)),
            shadow=ft.BoxShadow(blur_radius=20, color=a(UI["shadow"], 0.09),
                                spread_radius=-2, offset=ft.Offset(0, 6)),
        )

    def mascot_xy():
        """按角落算吉祥物坐标（拖拽结束时也用它吸回角落）。"""
        pad_x, pad_y = 8, 8
        pos = state.mascot_pos
        x = pad_x if pos in ("bl", "tl") else WIN_W - 84 - pad_x
        y = pad_y if pos in ("tr", "tl") else BODY_H - 102 - pad_y
        return x, y

    def mascot_src_now():
        """当前该显示哪张图：无桌宠/隐藏 > 爱莉希雅待机情绪 > 用户选的那张。"""
        if not state.mascot or state.mascot_hidden:
            return None
        if state.mascot in ELYSIAN_FILE_MAP:
            idle = time.time() - mascot_state.get("last_act", time.time())
            if mascot_state.get("sleeping") and idle > 480:
                return mascot_path("ely_15") or mascot_path(state.mascot)
            late = sum(1 for x in state.items
                       if not x.get("done") and
                       (parse_remind(x.get("remindAt")) or datetime.max) < datetime.now())
            if late >= 2:
                return mascot_path("ely_16") or mascot_path(state.mascot)
        return mascot_path(state.mascot)

    def mascot_visual(src):
        """桌宠视觉层：柔和主色底座 + 投影，把桌宠和界面融成一体。
        只负责长相，交互手势由外层 GestureDetector 原样承载。"""
        if not src:
            return ft.Container(width=0, height=0, ignore_interactions=True)
        return ft.Stack([
            # 底部光晕/互动底座：吸收品牌主色，替代原先“贴上去”的悬浮感
            ft.Container(
                width=52, height=12, border_radius=30,
                bgcolor=a(UI["primary"], 0.16),
                shadow=ft.BoxShadow(blur_radius=16, spread_radius=1,
                                    color=a(UI["primary"], 0.28),
                                    offset=ft.Offset(0, 4)),
                left=14, bottom=2,
            ),
            ft.Image(src=str(src), width=76, height=98, fit=ft.ImageFit.CONTAIN),
        ], width=80, height=100, alignment=ft.alignment.bottom_center)

    def refresh_mascot():
        """右下角静态吉祥物：用已验证可渲染的结构，去掉全部拖拽/手势。"""
        m = refs.get("mascot")
        if m is None:
            return
        x, y = mascot_xy()
        m.left, m.top = x, y
        src = mascot_src_now()
        m.visible = bool(src)
        m.content = ft.GestureDetector(content=mascot_visual(src))
        safe_update()

    def make_mascot():
        # 图标已由 static_pet_icon() 直接挂到 Stack 顶层；此处仅保留引用兼容旧调用
        return ft.Container(width=0, height=0)

    # ---- 吉祥物互动：点一下说话、长按摸头、完成事项时蹦一下 ----
    speech_text = ft.Text("", size=10, color=UI["text"], font_family=ff(),
                          max_lines=3)
    speech_host = ft.Container(
        content=ft.Container(
            content=speech_text,
            bgcolor="#FFFFFF", border_radius=12,
            padding=ft.padding.symmetric(horizontal=10, vertical=7),
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=14, color=a(UI["shadow"], 0.14),
                                offset=ft.Offset(0, 4)),
        ),
        left=WIN_W - 84 - 150, top=BODY_H - 96, width=146,
        alignment=ft.alignment.center_right,
        visible=False, ignore_interactions=True,
    )
    mascot_state = {"busy": False, "clicks": 0, "last_act": time.time(),
                    "last_nudge": time.time(), "sleeping": False, "drag": None,
                    "pending": False}

    def mascot_lines():
        h = datetime.now().hour
        done = sum(1 for x in state.items if x.get("done"))
        total = len(state.items)
        late = sum(1 for x in state.items
                   if not x.get("done") and (parse_remind(x.get("remindAt")) or datetime.max) < datetime.now())
        if total and done >= total:
            return "今天的都清空啦，好厉害"
        if late:
            return f"有 {late} 件过了点还没做哦"
        if h < 6:
            return "这么晚还不睡呀"
        if h < 11:
            return "早上好，今天也一起加油"
        if h < 14:
            return "中午啦，记得吃饭"
        if h < 18:
            return "下午了，喝口水吧"
        if h < 23:
            return "晚上好，还剩多少呀"
        return "该睡啦，明天再说"

    def mascot_talk(text=None):
        mascot_state["last_act"] = time.time()
        if not text:
            mascot_love_add()
        try:
            speech_text.value = text or mascot_lines()
            speech_host.left = max(4, BODY_W - 72 - 58 - 146 - 8)
            speech_host.top = BODY_H - 96
            speech_host.visible = True
            safe_update()
        except Exception:
            pass

        async def hide():
            await asyncio.sleep(3.2)
            speech_host.visible = False
            safe_update()

        page.run_task(hide)

    def mascot_react(name="happy", secs=1.8, say=None):
        """换一下表情再换回来，像模像样地反应一下。"""
        m = refs.get("mascot")
        if m is None:
            return
        # 三套方案各自的反馈表情映射，互动时绝不闪回别的桌宠
        if state.mascot in ELYSIAN_FILE_MAP and name in ELY_REACT_MAP:
            name = ELY_REACT_MAP[name]
        elif state.mascot in NAILONG_KEYS and name in NAILONG_REACT_MAP:
            name = NAILONG_REACT_MAP[name]
        src = mascot_path(name)
        if not src:
            return
        try:
            m.content = mascot_visual(src)
            safe_update()
        except Exception:
            return
        if say:
            mascot_talk(say)

        async def back():
            await asyncio.sleep(secs)
            base = mascot_path(state.mascot)
            try:
                m.content = mascot_visual(base)
                refresh_mascot()   # 回到带交互手势的完整层
            except Exception:
                pass

        page.run_task(back)

    def mascot_pat():
        """长按 = 撸一撸：连点计数，越撸越开心。"""
        mascot_state["clicks"] += 1
        n = mascot_state["clicks"]
        if n >= 5:
            mascot_state["clicks"] = 0
            mascot_react("pat", 2.0, "再摸摸就要收钱啦")
        elif n >= 3:
            mascot_react("cry", 1.6, "呜…被摸到头了")
        else:
            mascot_react("heart", 1.6, "嘻嘻，好痒")

    def mascot_tap():
        """单击：先等一小会儿，防止双击时又说又换。"""
        mascot_state["pending"] = True

        async def later():
            await asyncio.sleep(0.26)
            if mascot_state.get("pending"):
                mascot_state["pending"] = False
                mascot_talk()

        page.run_task(later)

    def mascot_double():
        mascot_state["pending"] = False
        mascot_next()

    def mascot_all_names():
        return list(MASCOT_NAMES)

    def mascot_next():
        """双击：在吉祥物里换一个。"""
        names = mascot_all_names()
        if not names:
            return
        try:
            i = names.index(state.mascot)
        except ValueError:
            i = -1
        state.mascot = names[(i + 1) % len(names)]
        if _sync_theme_for_mascot(state.mascot):
            apply_theme()
        state.save()
        mascot_state["last_act"] = time.time()
        refresh_mascot()
        mascot_talk("换成「%s」啦" % MASCOT_LABELS.get(state.mascot, "我的"))

    def mascot_hide(on):
        state.mascot_hidden = bool(on)
        state.save()
        refresh_mascot()
        try:
            rebuild_all()  # 静态徽章在 build_body 里，只 refresh 图片不会消失
        except Exception:
            pass
        if on:
            show_toast("先收起来了，想找它去「外观 → 吉祥物」打开")

    def mascot_menu_close():
        menu = refs.get("mascot_menu")
        if menu is not None:
            menu.visible = False
            menu.ignore_interactions = True
            safe_update()

    def mascot_menu_open():
        menu = refs.get("mascot_menu")
        if menu is None:
            return
        x, y = mascot_xy()
        menu.left = max(4, x - 96)
        menu.top = max(4, y - 120)
        menu.visible = True
        menu.ignore_interactions = False  # 弹出后恢复可点
        safe_update()

    def mascot_menu_row(text, on_click):
        return ft.Container(
            content=txt(text, 10, UI["text"]),
            height=26, padding=ft.padding.symmetric(horizontal=10),
            alignment=ft.alignment.center_left,
            on_click=on_click, ink=True,
        )

    def make_mascot_menu():
        menu = ft.Container(
            content=ft.Column([
                mascot_menu_row("说句话", lambda e: (mascot_menu_close(),
                                                    mascot_talk())),
                mascot_menu_row("换一个", lambda e: (mascot_menu_close(),
                                                    mascot_next())),
                mascot_menu_row("藏起来", lambda e: (mascot_menu_close(),
                                                    mascot_hide(True))),
                mascot_menu_row("打开皮肤", lambda e: (mascot_menu_close(),
                                                     open_sheet("外观", build_appearance_body))),
            ], spacing=0, width=94),
            width=94, bgcolor="#FFFFFF", border_radius=10, padding=ft.padding.symmetric(vertical=4),
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=16, color=a(UI["shadow"], 0.18),
                                offset=ft.Offset(0, 6)),
            visible=False,
            ignore_interactions=True,  # 未弹出时不吞下层点击；弹出后由 mascot_menu_open 统一关闭该标记
        )
        refs["mascot_menu"] = menu
        return menu

    def mascot_drag_start(e):
        m = refs.get("mascot")
        if m is not None:
            mascot_state["drag"] = (m.left or 0, m.top or 0)

    def mascot_drag_move(e):
        m = refs.get("mascot")
        if m is None:
            return
        m.left = (m.left or 0) + (e.delta_x or 0)
        m.top = (m.top or 0) + (e.delta_y or 0)
        safe_update()

    def mascot_drag_end(e):
        m = refs.get("mascot")
        if m is None:
            return
        cx = (m.left or 0) + 40
        cy = (m.top or 0) + 50
        left = cx < BODY_W / 2.0
        top = cy < BODY_H / 2.0
        state.mascot_pos = ("t" if top else "b") + ("l" if left else "r")
        state.save()
        refresh_mascot()

    def mascot_love_add():
        state.mascot_love = int(state.mascot_love or 0) + 1
        if state.mascot_love % 5 == 0:
            state.save()
        if state.mascot_love == 10:
            mascot_talk("我们好像熟起来了")
        elif state.mascot_love == 30:
            mascot_react("heart", 2.0, "三十次啦，奖励你一个比心")
        elif state.mascot_love == 60:
            mascot_talk("已经离不开我了吧")

    async def _mascot_loop():
        await asyncio.sleep(6)
        while True:
            await asyncio.sleep(30)
            try:
                idle = time.time() - mascot_state.get("last_act", time.time())
                was = mascot_state.get("sleeping")
                mascot_state["sleeping"] = idle > 480
                if was != mascot_state["sleeping"]:
                    refresh_mascot()
                if (state.mascot and not state.mascot_hidden and
                        time.time() - mascot_state.get("last_nudge", time.time()) > 2700):
                    mascot_state["last_nudge"] = time.time()
                    mascot_talk("起来动动，坐太久啦")
                    play_chime(1)
            except Exception as e:
                print(f"吉祥物循环出错: {e}")

    page.run_task(_mascot_loop)

    # 专注计时：每秒 tick + 启动恢复判定（重启后按 endAt 恢复/标中断）
    page.run_task(_focus_tick)
    # 应用管控：前台名单检测（约束黑名单拦截 / 专注违规提醒）
    page.run_task(_app_guard_tick)

    async def _focus_restore():
        await asyncio.sleep(0.6)
        try:
            sess = getattr(state, "focus_session", None)
            if not sess:
                return
            restored, expired = _focus.restore(sess)
            state.focus_session = restored
            if expired is not None:
                state.focus_records = _focus.append_record(state.focus_records, expired)
                show_toast("上次的专注已超时，记为中断")
            state.save()
            if view["tab"] == "focus":
                render_panel()
        except Exception as ex:
            print(f"专注恢复失败: {ex}")

    page.run_task(_focus_restore)

    pet = {"open": False, "w": 180, "h": 210, "ow": 250, "oh": 350}

    def _win_pos():
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(None, page.title)
            r = wt.RECT()
            u.GetWindowRect(hwnd, ctypes.byref(r))
            return r.left, r.top
        except Exception:
            return 0, 0

    def _screen_size():
        try:
            import ctypes
            u = ctypes.windll.user32
            u.SetProcessDPIAware()
            return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        except Exception:
            return 1920, 1080

    def _clamp_to_screens(x, y, w, h):
        """多显示器边界：窗口至少一半留在某块屏内，防止拖出屏幕外。"""
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32

            class RECT(ctypes.Structure):
                _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                            ("right", wt.LONG), ("bottom", wt.LONG)]

            cb = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC,
                                    ctypes.POINTER(RECT), wt.LPARAM)
            rects = []

            def each(hmon, hdc, lprc, data):
                r = lprc.contents
                rects.append((r.left, r.top, r.right, r.bottom))
                return 1

            u.EnumDisplayMonitors(0, 0, cb(each), 0)
        except Exception:
            rects = []
        if not rects:
            sw, sh = _screen_size()
            return max(0, min(x, sw - w)), max(0, min(y, sh - h))
        min_w, min_h = max(24, w // 2), max(24, h // 2)
        for (l, t, r, b) in rects:
            if (min(x + w, r) - max(x, l)) >= min_w and \
               (min(y + h, b) - max(y, t)) >= min_h:
                return x, y
        best, area, near = rects[0], -1, None
        cx, cy = x + w / 2, y + h / 2
        for rect in rects:
            l, t, r, b = rect
            a = max(0, min(x + w, r) - max(x, l)) * max(0, min(y + h, b) - max(y, t))
            dx = max(l - cx, 0, cx - r)
            dy = max(t - cy, 0, cy - b)
            dist = dx * dx + dy * dy
            if a > area or (a == area and (near is None or dist < near)):
                best, area, near = rect, a, dist
        l, t, r, b = best
        return max(l, min(x, r - w)), max(t, min(y, b - h))

    def pet_place_default():
        sw, sh = _screen_size()
        try:
            page.window.left = int(sw - pet["w"] - 60)
            page.window.top = int(sh - pet["h"] - 120)
        except Exception:
            pass

    def pet_restore_pos():
        if state.pet_x >= 0 and state.pet_y >= 0:
            try:
                gx, gy = _clamp_to_screens(int(state.pet_x), int(state.pet_y),
                                           pet["w"], pet["h"])
                page.window.left = int(gx)
                page.window.top = int(gy)
            except Exception:
                pass
        else:
            pet_place_default()

    def pet_drag_start(e):
        x, y = _win_pos()
        pet["from"] = (x, y)

    def pet_drag_move(e):
        x, y = _win_pos()
        try:
            gx, gy = _clamp_to_screens(int(x + (e.delta_x or 0)),
                                       int(y + (e.delta_y or 0)), pet["w"], pet["h"])
            page.window.left = int(gx)
            page.window.top = int(gy)
            safe_update()
        except Exception:
            pass

    def pet_drag_end(e):
        x, y = _win_pos()
        gx, gy = _clamp_to_screens(x, y, pet["w"], pet["h"])
        state.pet_x, state.pet_y = gx, gy
        state.save()

    def pet_toggle_panel(show=None):
        pet["open"] = (not pet["open"]) if show is None else bool(show)
        try:
            x, y = _win_pos()
            w = pet["ow"] if pet["open"] else pet["w"]
            h = pet["oh"] if pet["open"] else pet["h"]
            # 从右下往左上展开，并用多屏边界兜底，避免面板跑出屏幕
            nx, ny = _clamp_to_screens(int(x - (w - pet["w"])),
                                       int(y - (h - pet["h"])), w, h)
            page.window.left = int(nx)
            page.window.top = int(ny)
            page.window.width = int(w)
            page.window.height = int(h)
            safe_update()
        except Exception as e:
            print(f"桌宠尺寸切换失败: {e}")
        rebuild_all()

    def push_to_pet(e=None):
        """把主界面让给桌宠：拉起独立桌宠，然后关掉这个窗口。"""
        ok = False
        try:
            import subprocess
            if getattr(sys, "frozen", False):
                # 打包版：通过 --pet 参数分发，由 _dispatch_subprocess 处理
                cmd = [sys.executable, "--pet"]
            else:
                # 源码版：直接拉起 nailong_pet（新增）或 pet_app（兼容）
                pyw = Path(sys.executable).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else Path(sys.executable))
                # 优先用 nailong_pet（奶龙），找不到则用 pet_app 兼容
                nailong_path = Path(__file__).resolve().parent / "nailong_pet.py"
                if nailong_path.exists():
                    cmd = [runner, str(nailong_path)]
                else:
                    cmd = [runner, str(Path(__file__).resolve().parent / "pet_app.py")]
            base = (Path(sys.executable).parent if getattr(sys, "frozen", False)
                    else Path(__file__).resolve().parent.parent)
            # 桌宠必须脱离主进程树：切桌宠会紧接着 _really_close()，而关闭兜底
            # taskkill /T 会连子进程一起杀——不脱离的话桌宠刚起来就被误杀（表现为“卡退”）。
            # 桌宠进程脱离主进程树，关主程序时不被连带杀掉。
            # CREATE_NO_WINDOW 与 DETACHED_PROCESS 不能同时用；exe 已是 GUI
            # 子系统（console=False），不会再弹黑框，只用 DETACHED 即可。
            flags = getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen(cmd, cwd=str(base), close_fds=True, creationflags=flags)
            ok = True
        except Exception as e:
            print(f"启动桌宠失败: {e}")
        state.pet_mode = False
        state.save()
        if ok:
            _really_close(keep_children=True)

    def enter_pet():
        state.pet_mode = True
        state.save()
        pet["open"] = False
        try:
            page.window.always_on_top = True
            page.window.width = pet["w"] if not pet["open"] else pet["ow"]
            page.window.height = pet["h"] if not pet["open"] else pet["oh"]
            safe_update()
        except Exception as e:
            print(f"切桌宠失败: {e}")
        rebuild_all()
        mascot_talk("我下来啦，点我看看今天的事")

    def exit_pet():
        state.pet_mode = False
        state.save()
        try:
            page.window.always_on_top = bool(pinned.get("v"))
        except Exception:
            pass
        apply_ui_size()
        rebuild_all()

    def pet_row(it):
        t = TYPES.get(it.get("type", "todo"), TYPES["todo"])

        def done(e):
            it["done"] = True
            it["doneAt"] = int(time.time() * 1000)
            state.save()
            rebuild_all()
            mascot_react("happy", 1.6, "又搞定一件")

        return ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Icon(ft.icons.CHECK, size=10, color="#FFFFFF"),
                    width=16, height=16, border_radius=8,
                    bgcolor=t["color"], alignment=ft.alignment.center,
                    on_click=done, ink=True,
                ),
                ft.Container(width=7),
                txt(it.get("title", ""), 10.5, UI["text"], max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS, expand=True),
            ], spacing=0, width=178,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            height=28, padding=ft.padding.symmetric(horizontal=8),
            bgcolor="#FFFFFF", border_radius=8,
            on_click=lambda e, _it=it: open_editor(_it) if not pet["open"] else None,
            ink=True,
        )

    def build_pet_view():
        items = [x for x in state.items if not x.get("done")]
        items.sort(key=lambda x: (not x.get("pinned", False), -x.get("createdAt", 0)))
        total = len(state.items)
        done = sum(1 for x in state.items if x.get("done"))

        rows = [pet_row(it) for it in items[:4]]
        if not rows:
            rows = [txt("今天没有待办啦", 10, UI["text_faint"],
                        text_align=ft.TextAlign.CENTER, width=178)]

        card = ft.Container(
            content=ft.Column([
                ft.Row([
                    txt("今天", 11, UI["text"], ft.FontWeight.W_700),
                    ft.Container(width=6),
                    txt(f"{done}/{total}", 9, UI["text_faint"]),
                    ft.Container(expand=True),
                    ft.Container(
                        content=ft.Icon(ft.icons.OPEN_IN_FULL, size=12,
                                        color=UI["primary"]),
                        width=22, height=22, border_radius=11,
                        bgcolor=UI["primary_soft"], alignment=ft.alignment.center,
                        tooltip="打开主界面", on_click=lambda e: exit_pet(), ink=True,
                    ),
                ], spacing=0, width=214,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=6),
                ft.Column(rows, spacing=4, width=214),
                ft.Container(height=6),
                ft.ProgressBar(value=(done / total) if total else 0, bar_height=3,
                               color=UI["primary"], bgcolor=a(UI["primary"], 0.15),
                               border_radius=2, width=214),
            ], spacing=0),
            width=230, padding=ft.padding.all(10),
            bgcolor=a("#FFFFFF", 0.97), border_radius=14,
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=18, color=a(UI["shadow"], 0.16),
                                offset=ft.Offset(0, 6)),
            visible=pet["open"],
        )

        src = mascot_path(state.mascot)
        mascot = ft.GestureDetector(
            content=ft.Image(src=flet_src(src), width=96, height=118,
                             fit=ft.ImageFit.CONTAIN) if src else ft.Container(width=0, height=0),
            on_tap=lambda e: pet_toggle_panel(),
            on_double_tap=lambda e: exit_pet(),
            on_secondary_tap=lambda e: exit_pet(),
            on_pan_start=pet_drag_start,
            on_pan_update=pet_drag_move,
            on_pan_end=pet_drag_end,
        )

        return ft.Container(
            content=ft.Column([
                card,
                ft.Container(expand=True),
                ft.Container(content=mascot, alignment=ft.alignment.center),
            ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=pet["ow"] if pet["open"] else pet["w"],
            height=pet["oh"] if pet["open"] else pet["h"],
            padding=ft.padding.symmetric(vertical=4),
            gradient=ft.LinearGradient(
                begin=ft.alignment.top_left, end=ft.alignment.bottom_right,
                colors=[a(UI["primary_soft"], 0.45), a("#FFFFFF", 0.0),
                        a(UI["primary"], 0.10)],
            ),
            border_radius=18,
        )

    def build_glow():
        # 竖屏窄窗里若还按横屏坐标(left=WIN_W-200, width=260)画光晕，
        # 这个大半透明色块会压在顶部「轻记」标题/导航上，看起来像左侧图标
        # 把一大段文字盖住。竖屏改为贴在面板背后的柔和底色，不越过导航条。
        if PORTRAIT:
            return ft.Container(
                left=0, top=P_NAV_H, width=BODY_W, height=max(0, BODY_H - P_NAV_H),
                gradient=ft.RadialGradient(
                    colors=[a(UI["primary"], 0.10), a(UI["primary"], 0.0)],
                    stops=[0.0, 1.0], radius=1.0,
                    center=ft.alignment.top_center,
                ),
                ignore_interactions=True,
            )
        return ft.Container(
            left=WIN_W - sc(200), top=sc(30),
            width=sc(260), height=sc(300),
            gradient=ft.RadialGradient(
                colors=[a(UI["primary"], 0.16), a(UI["primary"], 0.0)],
                stops=[0.0, 1.0], radius=1.0,
                center=ft.alignment.center,
            ),
            ignore_interactions=True,
        )

    # ============================================================
    # 抽屉（新建 / 编辑 / 设置 / 外观 / 回收站）
    # ============================================================
    backdrop = ft.Container(
        left=0, top=0, width=WIN_W, height=WIN_H,
        bgcolor=a("#0A1712", 0.26), opacity=0, visible=False,
        animate_opacity=ft.Animation(160, ft.AnimationCurve.EASE_OUT),
        on_click=lambda e: close_sheet(),
    )
    sheet_title = txt("", 13.5, UI["text"], ft.FontWeight.W_600)
    sheet_body = ft.Container(expand=True, width=SHEET_INNER_W)
    sheet_close = ft.Container(
        content=ft.Icon(ft.icons.CLOSE, size=14, color=UI["text_sub"]),
        width=26, height=26, border_radius=13, bgcolor=UI["primary_soft"],
        alignment=ft.alignment.center,
        on_click=lambda e: close_sheet(), ink=True,
    )
    visual_hosts["sheet_close"] = sheet_close
    sheet_hdr = ft.Row([
        sheet_title,
        ft.Container(expand=True),
        sheet_close,
    ], spacing=0, width=SHEET_INNER_W,
        vertical_alignment=ft.CrossAxisAlignment.CENTER)

    sheet = ft.Container(
        left=0, top=SHEET_TOP, width=SHEET_W, height=SHEET_H,
        bgcolor=UI["card"],
        border_radius=ft.border_radius.only(top_left=20, top_right=20),
        padding=ft.padding.only(left=16, right=16, top=12, bottom=10),
        offset=ft.Offset(0, 1), visible=False,
        animate_offset=ft.Animation(220, ft.AnimationCurve.EASE_OUT),
        shadow=ft.BoxShadow(blur_radius=30, color=a("#0E3B2A", 0.18), offset=ft.Offset(0, -6)),
        content=ft.Column([sheet_hdr, ft.Container(height=10), sheet_body],
                          spacing=0, expand=True),
    )
    visual_hosts["sheet"] = sheet

    def _is_fullscreen():
        try:
            return bool(getattr(page.window, "full_screen", False))
        except Exception:
            return False

    def apply_sheet_geom():
        """按全屏状态摆抽屉：全屏=右侧滑出的窄抽屉；普通窗=底部全宽抽屉。

        全屏时窗口可达 1600 宽，若沿用底部全宽抽屉，弹窗会扁平地盖满整屏，
        输入框被拉到极宽、非常难用。改成右侧固定宽度抽屉，从右滑入。
        """
        global SHEET_INNER_W
        fs = _is_fullscreen()
        if fs:
            dw = min(sc(460), max(360, WIN_W - sc(40)))
            sheet.left = WIN_W - dw
            sheet.top = STRIP_H
            sheet.width = dw
            sheet.height = max(160, WIN_H - STRIP_H)
            SHEET_INNER_W = dw - sc(32)
        else:
            sheet.left = 0
            sheet.top = SHEET_TOP
            sheet.width = SHEET_W
            sheet.height = SHEET_H
            SHEET_INNER_W = SHEET_W - sc(32)
        sheet_hdr.width = SHEET_INNER_W
        sheet_body.width = SHEET_INNER_W
        return fs

    def open_sheet(title, body_builder):
        fs = apply_sheet_geom()
        enter = ft.Offset(1, 0) if fs else ft.Offset(0, 1)  # 全屏从右滑入
        sheet.offset = enter
        sheet_title.value = title
        sheet_title.font_family = ff()
        sheet_body.content = body_builder()
        sheet.visible = True
        backdrop.visible = True
        backdrop.opacity = 0
        safe_update()

        async def anim():
            await asyncio.sleep(0.01)
            sheet.offset = ft.Offset(0, 0)
            backdrop.opacity = 1
            safe_update()

        page.run_task(anim)

    def close_sheet():
        leave = ft.Offset(1, 0) if _is_fullscreen() else ft.Offset(0, 1)
        sheet.offset = leave
        backdrop.opacity = 0
        safe_update()

        async def hide():
            await asyncio.sleep(0.24)
            sheet.visible = False
            backdrop.visible = False
            safe_update()

        page.run_task(hide)

    # ============================================================
    # 编辑器
    # ============================================================
    form = {"id": None, "type": "todo", "prio": "q2",
            "limitPeriod": "month", "limitCount": 1, "show_opt": False,
            "tagIds": [], "repeatYearly": False}

    f_title = ft.TextField(
        hint_text="想做什么呢…", max_length=40, border_radius=10, width=SHEET_INNER_W,
        bgcolor="#F7FAF8", border_color="#E8EFEB", focused_border_color=UI["primary"],
        text_size=12, height=40,
        content_padding=ft.padding.symmetric(horizontal=10, vertical=8),
        hint_style=ft.TextStyle(size=12, color=UI["text_faint"]),
    )
    f_reminder = ft.TextField(
        hint_text="08:00", width=90, border_radius=10,
        bgcolor="#F7FAF8", border_color="#E8EFEB", focused_border_color=UI["primary"],
        text_size=12, height=40,
        content_padding=ft.padding.symmetric(horizontal=10, vertical=8),
        hint_style=ft.TextStyle(size=12, color=UI["text_faint"]),
    )
    f_num = ft.TextField(
        value="1", width=52, text_align=ft.TextAlign.CENTER, border_radius=10,
        bgcolor="#F7FAF8", border_color="#E8EFEB", focused_border_color=UI["primary"],
        text_size=12, height=40,
        content_padding=ft.padding.symmetric(horizontal=8, vertical=8),
    )
    f_rdate = ft.TextField(
        hint_text="2026-11-18", width=140, border_radius=10,
        bgcolor="#F7FAF8", border_color="#E8EFEB", focused_border_color=UI["primary"],
        text_size=11.5, height=36,
        content_padding=ft.padding.symmetric(horizontal=10, vertical=6),
        hint_style=ft.TextStyle(size=11.5, color=UI["text_faint"]),
    )
    f_rtime = ft.TextField(
        hint_text="14:30", width=84, border_radius=10,
        bgcolor="#F7FAF8", border_color="#E8EFEB", focused_border_color=UI["primary"],
        text_size=11.5, height=36,
        content_padding=ft.padding.symmetric(horizontal=10, vertical=6),
        hint_style=ft.TextStyle(size=11.5, color=UI["text_faint"]),
    )

    type_row = ft.Row(spacing=6, wrap=True, width=SHEET_INNER_W)
    prio_row = ft.Row(spacing=6, wrap=True, width=SHEET_INNER_W)
    unit_row = ft.Row(spacing=5)
    weekday_row = ft.Row(spacing=5)
    period_row = ft.Row(spacing=6, wrap=True, width=SHEET_INNER_W)
    count_row = ft.Row(spacing=6, wrap=True, width=SHEET_INNER_W)
    opt_host = ft.Container(visible=False)

    def chip(label, active, color, on_click, w=None, size=10.5):
        # 字号走 btxt()：受「按钮字号」设置控制；默认常规字重，选中才加粗。
        return ft.Container(
            content=btxt(label, size,
                         color if active else UI["text_sub"],
                         ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
            padding=ft.padding.symmetric(horizontal=9, vertical=5),
            bgcolor=a(color, 0.13) if active else "#F5F8F6",
            border=ft.border.all(1, color if active else "#E8EFEB"),
            border_radius=8, width=w, on_click=on_click, ink=True,
        )

    def refresh_type():
        type_row.controls.clear()
        for k, v in TYPES.items():
            type_row.controls.append(
                chip(v["name"], form["type"] == k, v["color"],
                     lambda e, _k=k: pick_type(_k)))

    def pick_type(k):
        form["type"] = k
        refresh_type()
        rebuild_editor()

    def refresh_prio():
        prio_row.controls.clear()
        for k in QUADRANT_ORDER:
            q = QUADRANTS[k]
            prio_row.controls.append(
                chip(q["name"], form["prio"] == k, q["color"],
                     lambda e, _k=k: pick_prio(_k)))

    def pick_prio(k):
        form["prio"] = k
        refresh_prio()
        safe_update()

    def refresh_unit():
        unit_row.controls.clear()
        for k, name in UNITS.items():
            unit_row.controls.append(
                chip(name, form.get("unit", "day") == k, UI["primary"],
                     lambda e, _k=k: pick_unit(_k)))

    def pick_unit(k):
        form["unit"] = k
        refresh_unit()
        safe_update()

    def refresh_weekday():
        weekday_row.controls.clear()
        for i in range(1, 8):
            on = i in form.get("weekdays", [])
            weekday_row.controls.append(
                chip(WSHORT[i], on, UI["primary"], lambda e, _i=i: toggle_wd(_i), w=34))

    def toggle_wd(i):
        wds = form.setdefault("weekdays", [])
        if i in wds:
            wds.remove(i)
        else:
            wds.append(i)
        wds.sort()
        refresh_weekday()
        safe_update()

    def refresh_period():
        period_row.controls.clear()
        for k, v in LIMIT_PERIODS.items():
            period_row.controls.append(
                chip(v["name"], form["limitPeriod"] == k, TYPES["limit"]["color"],
                     lambda e, _k=k: pick_period(_k)))

    def pick_period(k):
        form["limitPeriod"] = k
        refresh_period()
        safe_update()

    def refresh_count():
        count_row.controls.clear()
        for n in LIMIT_QUICK:
            label = "完全不做" if n == 0 else f"{n} 次"
            count_row.controls.append(
                chip(label, form["limitCount"] == n, TYPES["limit"]["color"],
                     lambda e, _n=n: pick_count(_n)))

    def pick_count(n):
        form["limitCount"] = n
        refresh_count()
        safe_update()

    def label(t):
        return ft.Text(t, size=10, color=UI["text_faint"],
                       weight=ft.FontWeight.W_500, font_family=ff())

    def remind_quick(kind):
        """提醒时间的快捷填法。"""
        now = datetime.now()
        if kind == "clear":
            f_rdate.value = ""
            f_rtime.value = ""
        elif kind == "today":
            f_rdate.value = now.strftime("%Y-%m-%d")
            if not (f_rtime.value or "").strip():
                f_rtime.value = (now + timedelta(minutes=30)).strftime("%H:%M")
        elif kind == "tomorrow":
            f_rdate.value = (now + timedelta(days=1)).strftime("%Y-%m-%d")
            if not (f_rtime.value or "").strip():
                f_rtime.value = "09:00"
        elif kind == "hour":
            nxt = now + timedelta(hours=1)
            f_rdate.value = nxt.strftime("%Y-%m-%d")
            f_rtime.value = nxt.strftime("%H:%M")
        safe_update()

    def _toggle_repeat_yearly():
        form["repeatYearly"] = not form.get("repeatYearly", False)
        rebuild_editor()

    def build_editor_body():
        refresh_type()
        refresh_prio()
        refresh_unit()
        refresh_weekday()
        refresh_period()
        refresh_count()

        t = form["type"]
        now = datetime.now()

        def sec(title, hint=""):
            """分区小标题：主色短竖条 + 标题 + 浅色提示，比裸文字更有层次。"""
            return ft.Row([
                ft.Container(width=3, height=12, border_radius=2, bgcolor=UI["primary"]),
                ft.Container(width=7),
                btxt(title, 10, UI["text"], ft.FontWeight.W_600),
                ft.Container(width=6),
                btxt(hint, 8.5, UI["text_faint"]),
            ], spacing=0, width=SHEET_INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.CENTER)

        def gap(h=10):
            return ft.Container(height=h)

        # ---------- 名称 ----------
        blocks = [sec("要做什么"), gap(2), f_title]

        # ---------- 类型 ----------
        blocks += [gap(12), sec("类型"), gap(2), type_row]

        if t == "habit":
            blocks += [gap(12), sec("每天几点提醒", "留空则只打卡不提醒"), gap(2), f_reminder]
        elif t == "course":
            blocks += [gap(12), sec("星期"), gap(2), weekday_row,
                       gap(12), sec("上课时间", "可选，到点提醒"), gap(2), f_reminder]
        elif t == "limit":
            blocks += [gap(12), sec("周期"), gap(2), period_row,
                       gap(12), sec("这个周期最多几次"), gap(2), count_row,
                       gap(12), sec("每天打卡时间", "可选"), gap(2), f_reminder]
        else:
            blocks += [
                gap(12),
                sec("什么时候提醒", f"现在 {now:%m-%d %H:%M}"),
                gap(2),
                ft.Row([f_rdate, ft.Container(width=8), f_rtime],
                       spacing=0, width=SHEET_INNER_W,
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                gap(8),
                ft.Row([
                    chip("今天", False, UI["primary"],
                         lambda e: remind_quick("today")),
                    chip("明天", False, UI["primary"],
                         lambda e: remind_quick("tomorrow")),
                    chip("1 小时后", False, UI["primary"],
                         lambda e: remind_quick("hour")),
                    chip("不提醒", False, UI["text_faint"],
                         lambda e: remind_quick("clear")),
                ], spacing=6, width=SHEET_INNER_W),
            ]

        def toggle_opt(e):
            form["show_opt"] = not form["show_opt"]
            rebuild_editor()

        # 可选设置里加：标签 + 年度循环（纪念日/比赛）
        def toggle_tag(tid):
            ids = form.setdefault("tagIds", [])
            if tid in ids:
                ids.remove(tid)
            else:
                ids.append(tid)
            rebuild_editor()

        tag_picks = []
        for tg in state.tags:
            on = tg["id"] in form.get("tagIds", [])
            tag_picks.append(ft.Container(
                content=btxt(("✓ " if on else "") + tg["name"], 9.5,
                             tg["color"] if on else UI["text_sub"],
                             ft.FontWeight.W_600 if on else ft.FontWeight.W_400),
                padding=ft.padding.symmetric(horizontal=10, vertical=5),
                bgcolor=a(tg["color"], 0.12) if on else a("#FFFFFF", 0.01),
                border=ft.border.all(1, a(tg["color"], 0.35) if on else a(UI["shadow"], 0.12)),
                border_radius=12, on_click=lambda e, _t=tg["id"]: toggle_tag(_t), ink=True,
            ))
        opt_blocks = [sec("优先级"), gap(2), prio_row]
        if tag_picks:
            opt_blocks += [gap(12), sec("标签", "可多选"),
                           gap(2), ft.Row(tag_picks, spacing=5, wrap=True,
                                          width=SHEET_INNER_W - 20)]
        if t in ("anniversary", "contest"):
            opt_blocks += [gap(12), sec("重复"),
                           ft.Row([ft.Container(
                               content=ft.Row([
                                   ft.Icon(ft.icons.CHECK if form.get("repeatYearly")
                                           else ft.icons.CHECK_BOX_OUTLINE_BLANK,
                                           size=12, color=UI["primary"]),
                                   ft.Container(width=5),
                                   txt("每年重复", 9.5, UI["text"]),
                               ], spacing=0),
                               padding=ft.padding.symmetric(horizontal=10, vertical=5),
                               bgcolor=a(UI["primary"], 0.08) if form.get("repeatYearly")
                               else a("#FFFFFF", 0.01),
                               border=ft.border.all(1, a(UI["primary"], 0.3) if form.get("repeatYearly")
                                                    else a(UI["shadow"], 0.12)),
                               border_radius=12,
                               on_click=lambda e: _toggle_repeat_yearly(), ink=True,
                           )], spacing=5)]

        opt_host.visible = form["show_opt"]
        opt_host.content = ft.Column(opt_blocks, spacing=8)

        # ---------- 可选设置折叠条 ----------
        blocks += [
            gap(14),
            ft.Container(
                content=ft.Row([
                    ft.Container(
                        content=ft.Icon(ft.icons.TUNE, size=11, color=UI["primary"]),
                        width=22, height=22, border_radius=11,
                        bgcolor=a(UI["primary"], 0.10),
                        alignment=ft.alignment.center),
                    ft.Container(width=8),
                    btxt("更多设置", 10, UI["text"]),
                    btxt("优先级 · 标签", 8.5, UI["text_faint"]),
                    ft.Container(expand=True),
                    ft.Icon(ft.icons.EXPAND_LESS if form["show_opt"]
                            else ft.icons.EXPAND_MORE, size=15,
                            color=UI["text_faint"]),
                ], spacing=0, width=SHEET_INNER_W - 24,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=10, vertical=7),
                width=SHEET_INNER_W,
                bgcolor="#F7FAF8", border_radius=11,
                border=ft.border.all(1, a(UI["shadow"], 0.05)),
                on_click=toggle_opt, ink=True,
            ),
            opt_host,
            gap(16),
        ]

        # ---------- 底部操作区 ----------
        save_btn = ft.Container(
            content=ft.Row([
                ft.Icon(ft.icons.CHECK_ROUNDED, size=15, color="#FFFFFF"),
                ft.Container(width=5),
                btxt("保存", 11.5, "#FFFFFF", ft.FontWeight.W_600),
            ], spacing=0, alignment=ft.MainAxisAlignment.CENTER),
            height=42, border_radius=13, expand=True,
            bgcolor=UI["primary"], alignment=ft.alignment.center,
            shadow=ft.BoxShadow(blur_radius=12, color=a(UI["primary"], 0.30),
                                offset=ft.Offset(0, 5)),
            on_click=lambda e: save_form(), ink=True,
        )
        cancel_btn = ft.Container(
            content=btxt("取消", 11, UI["text_sub"], ft.FontWeight.W_400),
            height=42, border_radius=13, width=94,
            bgcolor="#F2F5F3", alignment=ft.alignment.center,
            on_click=lambda e: close_sheet(), ink=True,
        )
        if form["id"]:
            del_btn = ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.DELETE_OUTLINE, size=14, color="#D9636B"),
                    ft.Container(width=4),
                    btxt("删除", 10.5, "#D9636B", ft.FontWeight.W_400),
                ], spacing=0, alignment=ft.MainAxisAlignment.CENTER),
                height=42, border_radius=13, width=94,
                bgcolor="#FDF1F2", alignment=ft.alignment.center,
                on_click=lambda e: delete_item(), ink=True,
            )
            blocks.append(ft.Row([del_btn, ft.Container(width=8), save_btn],
                                 spacing=0, width=SHEET_INNER_W))
        else:
            blocks.append(ft.Row([cancel_btn, ft.Container(width=8), save_btn],
                                 spacing=0, width=SHEET_INNER_W))
        blocks.append(gap(8))

        return ft.Column(blocks, spacing=3, scroll=ft.ScrollMode.AUTO, expand=True,
                         width=SHEET_INNER_W)

    def rebuild_editor():
        sheet_body.content = build_editor_body()
        safe_update()

    def quick_add(type_key):
        """按类型分流：不同按钮预设不同的默认字段。"""
        reset_form()
        now = datetime.now()
        form["type"] = type_key
        if type_key == "todo":
            # 待办：30分钟后提醒
            form["prio"] = "q2"
            form["repeatYearly"] = False
            f_rdate.value = now.strftime("%Y-%m-%d")
            f_rtime.value = (now + timedelta(minutes=30)).strftime("%H:%M")
            f_reminder.value = ""
        elif type_key == "habit":
            # 习惯：今天开始，每天固定时间提醒
            form["limitPeriod"] = "month"
            form["limitCount"] = 1
            form["repeatYearly"] = False
            f_rdate.value = ""
            f_rtime.value = ""
            f_reminder.value = "08:00"
        elif type_key == "limit":
            # 约束：每月限制次数
            form["limitPeriod"] = "month"
            form["limitCount"] = 5
            form["repeatYearly"] = False
            f_rdate.value = ""
            f_rtime.value = ""
            f_reminder.value = "22:00"
        elif type_key == "contest":
            # 比赛：每年重复，日期设为30天后
            form["repeatYearly"] = True
            f_rdate.value = (now + timedelta(days=30)).strftime("%Y-%m-%d")
            f_rtime.value = "09:00"
            f_reminder.value = ""
        elif type_key == "anniversary":
            # 纪念日：每年重复，日期设为今天
            form["repeatYearly"] = True
            f_rdate.value = now.strftime("%Y-%m-%d")
            f_rtime.value = "00:00"
            f_reminder.value = ""
        # 不走 open_editor（会reset），直接打开sheet并重建editor
        open_sheet(f"新建{form['type']}" if type_key != "todo" else "新建待办", build_editor_body)

    def reset_form():
        form.update({
            "id": None, "type": "todo", "prio": "q2",
            "limitPeriod": "month", "limitCount": 1, "show_opt": False,
            "unit": "day", "weekdays": [], "tagIds": [], "repeatYearly": False,
        })
        f_title.value = ""
        f_reminder.value = ""
        f_rdate.value = ""
        f_rtime.value = ""
        f_num.value = "1"

    def open_editor(item=None):
        reset_form()
        if item:
            form["id"] = item.get("id")
            form["type"] = item.get("type", "todo")
            form["prio"] = quadrant_of(item)
            form["limitPeriod"] = item.get("limitPeriod", "month")
            form["limitCount"] = int(item.get("limitCount", 1) or 0)
            form["unit"] = item.get("durationUnit", "day") or "day"
            form["weekdays"] = list(item.get("weekdays", []))
            form["tagIds"] = list(item.get("tagIds", []))
            form["repeatYearly"] = bool(item.get("repeatYearly", False))
            f_title.value = item.get("title", "")
            f_reminder.value = item.get("reminderTime", "")
            f_num.value = str(item.get("durationNum", 1))
            ra = str(item.get("remindAt") or "").strip()
            if ra:
                parts = ra.split()
                if len(parts) >= 2:
                    f_rdate.value = parts[0]
                    f_rtime.value = " ".join(parts[1:])
                else:
                    # 只存了时间（HH:MM）时别把日期和时间都置空，
                    # 日期留空，保存时按今天/明天补齐。
                    f_rdate.value = ""
                    f_rtime.value = parts[0]
        else:
            # 新建时日期默认今天，用户只要补个时间；时间留空就按 9:00 算
            f_rdate.value = datetime.now().strftime("%Y-%m-%d")
        open_sheet("修改事项" if item else "新建事项", build_editor_body)

    def save_form():
        title = (f_title.value or "").strip()
        if not title:
            show_toast("先给这件事起个名字")
            return
        pq = QUADRANTS.get(form["prio"], QUADRANTS["q2"])
        data = {
            "title": title,
            "type": form["type"],
            "important": pq["important"],
            "urgent": pq["urgent"],
            "tagIds": list(form.get("tagIds", [])),
            "repeatYearly": bool(form.get("repeatYearly", False)),
        }
        t = form["type"]
        if t in ("habit", "course", "limit"):
            hm = (f_reminder.value or "").strip()
            if hm:
                # 校验 HH:MM，避免存进一个永远不触发的坏时间
                import re as _re
                if not _re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hm):
                    show_toast("提醒时间要写成 08:00 这样（0-23 时）")
                    return
        if t == "habit":
            data["reminderTime"] = (f_reminder.value or "").strip()
        elif t == "course":
            data["weekdays"] = list(form.get("weekdays", []))
            data["reminderTime"] = (f_reminder.value or "").strip()
        elif t == "limit":
            data["limitPeriod"] = form["limitPeriod"]
            data["limitCount"] = form["limitCount"]
            data["reminderTime"] = (f_reminder.value or "").strip()
            # 全新约束初始化额度表；编辑时保留原记录
            existing = None
            if form.get("id"):
                for _it in state.items:
                    if _it.get("id") == form["id"]:
                        existing = _it.get("limitUsages")
                        break
            data["limitUsages"] = existing if isinstance(existing, dict) else {}
        else:
            try:
                n = max(1, int(f_num.value or 1))
            except ValueError:
                n = 1
            data["durationNum"] = n
            data["durationUnit"] = form.get("unit", "day")

        # 一次性提醒：日期 + 时间（只填了日期就按当天 9:00；只填时间就按今天）
        if t not in ("habit", "course", "limit"):
            ds = (f_rdate.value or "").strip()
            ts = (f_rtime.value or "").strip()
            if ds and not ts:
                ts = "09:00"
            if ts and not ds:
                ds = datetime.now().strftime("%Y-%m-%d")
            if ds or ts:
                ra = parse_remind(f"{ds} {ts}".strip())
                if not ra:
                    show_toast("提醒时间对不上，例如 2026-11-18 与 14:30")
                    return
                data["remindAt"] = ra.strftime("%Y-%m-%d %H:%M")
                data["firedAt"] = ""
            else:
                data["remindAt"] = ""

        if form["id"]:
            for it in state.items:
                if it["id"] == form["id"]:
                    it.update(data)
                    break
            msg = "已保存"
        else:
            new_item = {"id": uid(), "done": False, "pinned": False,
                        "createdAt": int(time.time() * 1000)}
            new_item.update(data)
            state.items.insert(0, new_item)
            msg = "已添加"
        state.save()
        close_sheet()
        render_panel()
        show_toast(msg)

    def delete_item():
        if not form["id"]:
            return
        for it in list(state.items):
            if it["id"] == form["id"]:
                state.items.remove(it)
                it["deletedAt"] = int(time.time() * 1000)
                state.trash.insert(0, it)
                del state.trash[TRASH_LIMIT:]
                break
        state.save()
        close_sheet()
        render_panel()
        show_toast("已放进回收站")

    # ============================================================
    # 设置 / 外观（皮肤）/ 回收站
    # ============================================================
    def refresh_appearance():
        """换完颜色/字体/吉祥物后，把外观页本身也重画一遍。"""
        sheet_body.content = build_appearance_body()
        safe_update()

    def skin_card(key, skin):
        t = THEMES.get(skin["theme"], THEMES["paper_ink"])
        active = (state.theme == skin["theme"] and state.font == skin["font"]
                  and state.mascot == skin["mascot"])
        return ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Container(width=10, height=10, border_radius=5, bgcolor=t["primary"]),
                    ft.Container(width=10, height=10, border_radius=5,
                                 bgcolor=t["primary2"]),
                    ft.Container(width=10, height=10, border_radius=5,
                                 bgcolor=a(t["primary"], 0.18)),
                ], spacing=4, width=54),
                txt(skin["name"], 9, UI["text_sub"]),
            ], spacing=5),
            width=88, height=50,
            padding=ft.padding.symmetric(horizontal=9, vertical=7),
            bgcolor=t["accent_soft"], border_radius=11,
            border=ft.border.all(1.6, t["primary"] if active else a("#26332D", 0.06)),
            on_click=lambda e, _k=key: apply_skin(_k), ink=True,
        )

    def font_chip(k, name):
        active = state.font == k
        fam = FONT_PRESETS.get(k, {}).get("family")
        return ft.Container(
            content=btxt(name, 11,
                         UI["primary"] if active else UI["text"],
                         ft.FontWeight.W_600 if active else ft.FontWeight.W_400,
                         font_family=fam or ff()),
            padding=ft.padding.symmetric(horizontal=11, vertical=6),
            bgcolor=a(UI["primary"], 0.12) if active else "#F6F9F7",
            border=ft.border.all(1, UI["primary"] if active else "#E8EFEB"),
            border_radius=9,
            on_click=lambda e, _k=k: pick_font(_k), ink=True,
        )

    def mascot_chip(k, name):
        active = state.mascot == k
        src = mascot_path(k)
        return ft.Container(
            content=ft.Column([
                ft.Image(src=flet_src(src), width=28, height=32, fit=ft.ImageFit.CONTAIN)
                if src else ft.Container(width=28, height=32),
                txt(name, 8, UI["primary"] if active else UI["text_faint"]),
            ], spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=44, height=50,
            padding=ft.padding.symmetric(vertical=3),
            bgcolor=a(UI["primary"], 0.10) if active else "#F7FAF8",
            border=ft.border.all(1.4, UI["primary"] if active else a("#26332D", 0.05)),
            border_radius=10,
            on_click=lambda e, _k=k: pick_mascot(_k), ink=True,
        )

    app_tab = {"v": "skin"}
    # 吉祥物两级选择：先选方案（爱莉希雅/奶龙/不显示），再选具体形象
    mascot_group = {"v": None}   # None=显示方案入口；elysian/nailong=方案详情

    def app_tab_chip(key, name):
        active = app_tab["v"] == key
        return ft.Container(
            content=btxt(name, 10.5,
                         "#FFFFFF" if active else UI["text_sub"],
                         ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
            padding=ft.padding.symmetric(horizontal=12, vertical=5),
            bgcolor=UI["primary"] if active else "#F5F8F6",
            border=ft.border.all(1, UI["primary"] if active else "#E8EFEB"),
            border_radius=9,
            on_click=lambda e, _k=key: set_app_tab(_k), ink=True,
        )

    def set_app_tab(k):
        app_tab["v"] = k
        mascot_group["v"] = None   # 进入外观页时先显示方案入口
        refresh_appearance()

    def _open_mascot_group(k):
        """吉祥物两级选择：进入某个方案 / 返回方案入口。"""
        mascot_group["v"] = k
        if k == "elysian" and state.mascot not in ELYSIAN_FILE_MAP:
            pick_mascot("ely_01")
        elif k == "nailong" and state.mascot not in NAILONG_KEYS:
            pick_mascot("normal")
        elif k == "none":
            pick_mascot("")
        else:
            refresh_appearance()

    def opt_chip(text, active, on_click, w=None, size=10.5):
        return ft.Container(
            content=btxt(text, size, "#FFFFFF" if active else UI["text_sub"],
                         ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
            padding=ft.padding.symmetric(horizontal=11, vertical=5),
            bgcolor=UI["primary"] if active else "#F6F9F7",
            border=ft.border.all(1, UI["primary"] if active else "#E8EFEB"),
            border_radius=9, width=w, on_click=on_click, ink=True,
        )

    def pick_bubble(field, value):
        setattr(state, field, value)
        state.save()
        sync_visuals()
        refresh_appearance()

    def preview_bubble(e=None):
        sync_visuals()
        show_bubble("预览：这就是提醒浮窗的样子", "现在", mascot_path(state.mascot),
                    "preview", accent=BUBBLE_CFG.get("accent") or UI["primary"])

    def build_bubble_settings():
        pos_row = ft.Row([
            opt_chip("右下", state.bubble_pos == "br",
                     lambda e: pick_bubble("bubble_pos", "br")),
            opt_chip("左下", state.bubble_pos == "bl",
                     lambda e: pick_bubble("bubble_pos", "bl")),
            opt_chip("右上", state.bubble_pos == "tr",
                     lambda e: pick_bubble("bubble_pos", "tr")),
            opt_chip("左上", state.bubble_pos == "tl",
                     lambda e: pick_bubble("bubble_pos", "tl")),
        ], spacing=6, width=SHEET_INNER_W)

        size_row = ft.Row([
            opt_chip("小", state.bubble_size == "s",
                     lambda e: pick_bubble("bubble_size", "s")),
            opt_chip("中", state.bubble_size == "m",
                     lambda e: pick_bubble("bubble_size", "m")),
            opt_chip("大", state.bubble_size == "l",
                     lambda e: pick_bubble("bubble_size", "l")),
        ], spacing=6, width=SHEET_INNER_W)

        m_row = ft.Row([
            opt_chip("不显示", state.bubble_mascot == "off",
                     lambda e: pick_bubble("bubble_mascot", "off")),
            opt_chip("小", state.bubble_mascot == "s",
                     lambda e: pick_bubble("bubble_mascot", "s")),
            opt_chip("中", state.bubble_mascot == "m",
                     lambda e: pick_bubble("bubble_mascot", "m")),
            opt_chip("大", state.bubble_mascot == "l",
                     lambda e: pick_bubble("bubble_mascot", "l")),
        ], spacing=6, width=SHEET_INNER_W)

        keep_row = ft.Row([
            opt_chip(f"{n} 秒", int(state.bubble_keep) == n,
                     lambda e, _n=n: pick_bubble("bubble_keep", _n))
            for n in (15, 30, 60, 120)
        ], spacing=6, width=SHEET_INNER_W)

        ui_row = ft.Row([
            opt_chip("小", state.ui_size == "s",
                     lambda e: pick_ui_size("s")),
            opt_chip("中", state.ui_size == "m",
                     lambda e: pick_ui_size("m")),
            opt_chip("大", state.ui_size == "l",
                     lambda e: pick_ui_size("l")),
        ], spacing=6, width=SHEET_INNER_W)

        return ft.Column([
            label("主界面大小"),
            ui_row,
            ft.Container(height=6),
            label("浮窗位置"),
            pos_row,
            ft.Container(height=6),
            label("浮窗大小"),
            size_row,
            ft.Container(height=6),
            label("浮窗里的吉祥物"),
            m_row,
            ft.Container(height=6),
            label("停留时间（超时自动消失）"),
            keep_row,
            ft.Container(height=10),
            ft.Container(
                content=txt("弹一个试试", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                width=SHEET_INNER_W, height=32, border_radius=10,
                bgcolor=UI["primary"], alignment=ft.alignment.center,
                on_click=preview_bubble, ink=True,
            ),
        ], spacing=0, width=SHEET_INNER_W)

    def build_appearance_body():
        tab = app_tab["v"]
        color_field = ft.TextField(value=state.custom_color or "",
                                   hint_text="#7C5CFF", width=96, height=30,
                                   text_size=11, border_radius=8,
                                   bgcolor="#F7FAF8", border_color="#E8EFEB",
                                   focused_border_color=UI["primary"],
                                   content_padding=ft.padding.symmetric(
                                       horizontal=8, vertical=4),
                                   on_submit=lambda e: set_custom_color(e.control.value))
        tabs = ft.Row([
            app_tab_chip("skin", "皮肤"),
            app_tab_chip("font", "字体"),
            app_tab_chip("mascot", "吉祥物"),
            app_tab_chip("bubble", "浮窗"),
        ], spacing=5, width=SHEET_INNER_W)

        if tab == "font":
            fam = ff()
            custom_btn = ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.UPLOAD_FILE, size=12, color=UI["primary"]),
                    ft.Container(width=4),
                    txt("加载字体文件（ttf / otf）", 10, UI["primary"]),
                ], spacing=0),
                height=30, padding=ft.padding.symmetric(horizontal=10),
                bgcolor=UI["primary_soft"], border_radius=9,
                on_click=lambda e: pick_font_file(), ink=True,
            )
            mine = ft.Column([], spacing=4)
            if state.font_name:
                mine.controls.append(font_chip("custom", state.font_name))
            content = ft.Column([
                ft.Row([font_chip(k, v["name"]) for k, v in FONT_PRESETS.items()],
                       spacing=6, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=8),
                custom_btn,
                ft.Container(height=6),
                mine,
                ft.Container(height=8),
                ft.Container(
                    content=ft.Column([
                        ft.Text("把要做的事，轻轻放下", size=13, font_family=fam,
                                color=UI["text"]),
                        ft.Container(height=3),
                        ft.Text("今天 · 8 件 · 进度 3/8", size=9.5, font_family=fam,
                                color=UI["text_faint"]),
                    ], spacing=0),
                    padding=ft.padding.symmetric(horizontal=12, vertical=10),
                    bgcolor="#F8FBF9", border_radius=10,
                    width=SHEET_INNER_W,
                ),
            ], spacing=0, width=SHEET_INNER_W)

        elif tab == "mascot":
            # ---- 两级选择：先方案（爱莉希雅 / 我的），再具体形象 ----
            _ely_keys = list(ELYSIAN_FILE_MAP.keys())
            _my = list(state.my_mascots or [])
            group = mascot_group["v"]

            def _group_card(key, label, sub, preview):
                active = group == key or (
                    group is None and (
                        (key == "none" and not state.mascot) or
                        (key == "elysian" and state.mascot in _ely_keys) or
                        (key == "nailong" and state.mascot in NAILONG_KEYS)))
                src = mascot_path(preview)
                return ft.Container(
                    content=ft.Column([
                        ft.Image(src=flet_src(src), width=52, height=52,
                                 fit=ft.ImageFit.CONTAIN)
                        if src else ft.Container(width=52, height=52),
                        ft.Container(height=2),
                        ft.Text(label, size=11.5,
                                color=UI["primary"] if active else UI["text"],
                                weight=ft.FontWeight.W_600, font_family=ff()),
                        ft.Text(sub, size=8.5, color=UI["text_faint"],
                                font_family=ff()),
                    ], spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    width=(SHEET_INNER_W - 30) // 4, padding=ft.padding.symmetric(vertical=10),
                    bgcolor=a(UI["primary"], 0.10) if active else "#F7FAF8",
                    border=ft.border.all(1.4, UI["primary"] if active else "#E8EFEB"),
                    border_radius=12,
                    on_click=lambda e, _k=key: _open_mascot_group(_k), ink=True,
                )

            if group is None:
                # 第一级：不显示 / 爱莉希雅 / 奶龙
                cards = [
                    _group_card("none", "不显示", "默认无桌宠", ""),
                    _group_card("elysian", "爱莉希雅", "17 款动态", "ely_01"),
                    _group_card("nailong", "奶龙", "10 款表情", "normal"),
                ]
                content = ft.Column([
                    txt("选一个桌宠方案", 10, UI["text_sub"]),
                    ft.Container(height=8),
                    ft.Row(cards, spacing=8, wrap=True, width=SHEET_INNER_W),
                    ft.Container(height=14),
                    switch_row("显示在主界面", "选了爱莉或奶龙后，在这里开关",
                               bool(state.mascot) and not state.mascot_hidden,
                               lambda e: mascot_hide(not e.control.value)
                               if state.mascot else show_toast("先选爱莉希雅或奶龙")),
                    ft.Container(height=6),
                    txt("只保留爱莉希雅与奶龙两套桌宠，默认不显示", 8.5, UI["text_faint"]),
                ], spacing=0, width=SHEET_INNER_W)
            else:
                # 第二级：该方案下的具体形象动作
                if group == "elysian":
                    keys = _ely_keys
                elif group == "nailong":
                    keys = NAILONG_KEYS
                else:
                    keys = [m.get("name") for m in _my]
                chips = [mascot_chip(k, MASCOT_LABELS.get(k, k)) for k in keys]
                back = ft.Container(
                    content=ft.Row([
                        ft.Icon(ft.icons.ARROW_BACK, size=13, color=UI["primary"]),
                        ft.Text("返回方案选择", size=10, color=UI["primary"],
                                font_family=ff()),
                    ], spacing=4),
                    height=28, padding=ft.padding.symmetric(horizontal=9),
                    bgcolor=UI["primary_soft"], border_radius=9,
                    on_click=lambda e: _open_mascot_group(None), ink=True,
                )
                controls = [back, ft.Container(height=10),
                            ft.Row(chips, spacing=8, wrap=True, width=SHEET_INNER_W)]
                content = ft.Column(controls, spacing=0, width=SHEET_INNER_W)

        elif tab == "bubble":
            content = build_bubble_settings()

        else:
            # 完整主题 = 配色 + 字体 + 桌宠 + 提示弹窗 + 完成弹窗，放最上面
            bundle_cards = []
            for k, b in THEME_BUNDLES.items():
                t = THEMES.get(b["theme"], THEMES["paper_ink"])
                active = (not state.active_theme_id and not state.custom_color
                          and state.theme == b["theme"]
                          and state.font == b["font"])
                bundle_cards.append(ft.Container(
                    content=ft.Column([
                        ft.Container(width=30, height=30, border_radius=15,
                                     bgcolor=t["primary"],
                                     border=ft.border.all(3, a("#FFFFFF", 0.9))
                                     if active else None),
                        txt(b["name"], 9.5, UI["text"],
                            ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
                        txt(b["desc"], 8, UI["text_faint"]),
                    ], spacing=3, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    width=(SHEET_INNER_W - 20) // 3,
                    padding=ft.padding.symmetric(vertical=9),
                    bgcolor=a(t["primary"], 0.10) if active else "#F9FBFA",
                    border_radius=12,
                    border=ft.border.all(1.6, t["primary"] if active else "#EDF2EF"),
                    on_click=lambda e, _k=k: apply_theme_bundle(_k), ink=True,
                ))

            my_cards = []
            for t in (state.my_themes or []):
                active = state.active_theme_id == t.get("id")
                primary = t.get("primary") if _is_hex(t.get("primary", "")) else UI["primary"]
                my_cards.append(ft.Container(
                    content=ft.Column([
                        ft.Row([
                            ft.Container(width=12, height=12, border_radius=6, bgcolor=primary),
                            ft.Container(width=12, height=12, border_radius=6,
                                         bgcolor=t.get("bg") or "#FFFFFF"),
                            ft.Container(width=12, height=12, border_radius=6,
                                         bgcolor=t.get("popup_accent") or primary),
                        ], spacing=4),
                        txt(t.get("name", "我的主题"), 9.5, UI["text"],
                            ft.FontWeight.W_600 if active else ft.FontWeight.W_400),
                        txt("桌宠：%s" % MASCOT_LABELS.get(t.get("mascot", ""), "已选"),
                            8, UI["text_faint"]),
                        ft.Row([
                            opt_chip("应用", active,
                                     lambda e, _id=t.get("id"): apply_custom_theme(_id), w=58),
                            opt_chip("删除", False,
                                     lambda e, _id=t.get("id"): delete_custom_theme(_id), w=58),
                        ], spacing=5),
                    ], spacing=2),
                    width=(SHEET_INNER_W - 16) // 2, padding=ft.padding.all(8),
                    bgcolor=a(primary, 0.10) if active else "#F7FAF8",
                    border_radius=11,
                    border=ft.border.all(1.4, primary if active else "#E8EFEB"),
                ))
            if not my_cards:
                my_cards = [txt("还没有自己的主题，点「新建主题」按导引做一套",
                                8.5, UI["text_faint"])]

            cards = []
            for k, v in THEMES.items():
                active = (not state.custom_color and not state.active_theme_id) and state.theme == k
                cards.append(ft.Container(
                    content=ft.Column([
                        ft.Container(width=24, height=24, border_radius=12,
                                     bgcolor=v["primary"],
                                     border=ft.border.all(3, a("#FFFFFF", 0.9))
                                     if active else None),
                        ft.Text(v["name"], size=8.5, color=UI["text_sub"],
                                font_family=ff()),
                    ], spacing=3, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                    width=52, padding=ft.padding.symmetric(vertical=6),
                    bgcolor="#F9FBFA", border_radius=10,
                    border=ft.border.all(1.5, v["primary"] if active else "#EDF2EF"),
                    on_click=lambda e, _k=k: switch_theme(_k), ink=True,
                ))
            content = ft.Column([
                label("完整主题 · 一键换全套"),
                txt("同时改变按钮/界面颜色、桌宠形象、提示与完成弹窗",
                    8.5, UI["text_faint"]),
                ft.Container(height=7),
                ft.Row(bundle_cards, spacing=8, width=SHEET_INNER_W),
                ft.Container(height=12),
                ft.Row([
                    txt("我的主题", 10.5, UI["text"], ft.FontWeight.W_600, expand=True),
                    opt_chip("＋ 新建主题", True, open_theme_editor, w=110),
                ], spacing=0, width=SHEET_INNER_W,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=6),
                ft.Row(my_cards, spacing=8, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=12),
                label("快捷皮肤"),
                ft.Row([skin_card(k, v) for k, v in SKINS.items()],
                       spacing=8, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=8),
                label("配色"),
                ft.Row(cards, spacing=6, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=8),
                ft.Row([
                    txt("自定义主色", 10, UI["text_sub"]),
                    ft.Container(width=6),
                    color_field,
                    ft.Container(width=6),
                    opt_chip("用这个色", False,
                             lambda e: set_custom_color(color_field.value)),
                    ft.Container(width=4),
                    opt_chip("清掉", False, lambda e: set_custom_color("")),
                ], spacing=0, width=SHEET_INNER_W),
            ], spacing=0, width=SHEET_INNER_W)

        return ft.Column([tabs, ft.Container(height=10), content],
                         spacing=0, scroll=ft.ScrollMode.AUTO, width=SHEET_INNER_W)

    def switch_theme(k):
        state.theme = k
        state.custom_color = ""
        state.active_theme_id = ""   # 选内置配色 = 退出自定义主题
        state.theme_before_nailong = None  # 手动选主题后不再自动还原
        state.custom_color_before_nailong = ""
        state.active_theme_before_nailong = ""
        _clear_visual_overrides()
        state.save()
        apply_theme()
        rebuild_all()
        refresh_appearance()
        show_toast(f"已换成「{THEMES[k]['name']}」")

    def set_custom_color(value):
        v = _norm_hex(value)
        if not v:
            state.custom_color = ""
            state.active_theme_id = ""
            state.theme_before_nailong = None
            state.custom_color_before_nailong = ""
            _clear_visual_overrides()
            state.save()
            apply_theme()
            rebuild_all()
            refresh_appearance()
            show_toast("已清掉自定义颜色")
            return
        state.custom_color = v
        state.active_theme_id = ""
        state.theme_before_nailong = None
        state.custom_color_before_nailong = ""
        state.active_theme_before_nailong = ""
        _clear_visual_overrides()
        state.save()
        apply_theme()
        rebuild_all()
        refresh_appearance()
        show_toast(f"主色换成 {v}")

    def pick_font_file():
        try:
            capture["pick"] = "font"
            file_picker.pick_files(allow_multiple=False,
                                   allowed_extensions=["ttf", "otf", "ttc"])
        except Exception as e:
            show_toast(f"打开文件框失败：{e}")

    def on_font_picked(path):
        try:
            src = Path(path)
            if not src.exists():
                return
            CUSTOM_FONT_DIR.mkdir(parents=True, exist_ok=True)
            dst = CUSTOM_FONT_DIR / ("myfont" + src.suffix.lower())
            dst.write_bytes(src.read_bytes())
            state.font_path = str(dst)
            state.font_name = src.stem[:12]
            state.font = "custom"
            state.save()
            register_custom_font()
            rebuild_all()
            refresh_appearance()
            show_toast(f"字体已加载：{state.font_name}")
        except Exception as e:
            show_toast(f"加载字体失败：{e}")

    def pick_mascot_file():
        show_toast("只保留爱莉希雅与奶龙，不再支持上传桌宠")

    def on_mascot_picked(path):
        return

    def on_file_pick(e):
        try:
            files = e.files or []
        except Exception:
            files = []
        if not files:
            return
        path = files[0].path
        kind = capture.get("pick")
        capture["pick"] = ""
        if kind == "font":
            on_font_picked(path)
        elif kind == "restore":
            restore_from_file(path)
        elif kind == "course_excel":
            on_course_excel_picked(path)
        else:
            on_mascot_picked(path)

    def pick_ui_size(k):
        state.ui_size = k
        state.save()
        apply_ui_size()

    def pick_btn_scale(k):
        """按钮 / 胶囊字号档位：立即生效并重画界面与当前的设置抽屉。"""
        if k not in BTN_SCALE_PRESETS:
            return
        state.btn_scale = k
        BTN_SCALE_REF["v"] = BTN_SCALE_PRESETS[k]
        state.save()
        rebuild_all()
        try:
            sheet_body.content = build_settings_body()
        except Exception:
            pass
        safe_update()
        show_toast(f"按钮字号：{BTN_SCALE_LABELS.get(k, k)}")

    def btn_scale_row():
        return ft.Row([
            opt_chip(name, getattr(state, "btn_scale", "m") == k,
                     lambda e, _k=k: pick_btn_scale(_k))
            for k, name in BTN_SCALE_LABELS.items()
        ], spacing=6, width=SHEET_INNER_W - 20)

    def apply_ui_size():
        """主界面尺寸：按预设改窗口大小（跟着 DPI 走，内容自适应）。"""
        base = {"s": (560, 330), "m": (620, 360), "l": (720, 420)}
        w, h = base.get(state.ui_size, (620, 360))
        try:
            # Flet 的窗口尺寸是逻辑像素，系统会自己乘 DPI，这里不要再乘
            page.window.width = int(w)
            page.window.height = int(h)
            safe_update()
        except Exception as e:
            print(f"调整主界面尺寸失败: {e}")

    def pick_font(k):
        if k == "custom":
            # 自定义字体不在预设表里，之前直接取 FONT_PRESETS["custom"] 会 KeyError
            if not state.font_path:
                show_toast("先点「加载字体文件」选一个 ttf / otf")
                return
            state.font = "custom"
            state.save()
            register_custom_font()
            rebuild_all()
            refresh_appearance()
            show_toast(f"字体：{state.font_name or '自定义字体'}")
            return
        if k not in FONT_PRESETS:
            return
        state.font = k
        state.save()
        rebuild_all()
        refresh_appearance()
        show_toast(f"字体：{FONT_PRESETS[k]['name']}")

    def _sync_pet_mascot(k):
        """外观页选完形象后同步给独立桌宠进程（重启桌宠生效）。"""
        local = os.environ.get("LOCALAPPDATA")
        if not local:
            return
        stamp = int(time.time() * 1000)
        # 两套桌宠实现读不同文件：主实现读「奶龙桌宠.json」，
        # 兜底实现读「轻记桌宠.json」，两边都写才不会漏。
        for name in ("奶龙桌宠.json", "轻记桌宠.json"):
            p = Path(local) / name
            try:
                d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
            except Exception:
                d = {}
            d["mascot"] = k
            # 告诉桌宠这是主程序外部写入的新形象，保存时不要被内存旧值覆盖
            d["mascot_from_main"] = stamp
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

    def pick_mascot(k):
        if k and k not in MASCOT_NAMES:
            return
        state.mascot = k
        state.mascot_hidden = not bool(k)
        state.save()
        if k:
            _sync_pet_mascot(k)
        rebuild_all()
        refresh_appearance()
        show_toast("桌面桌宠已关闭" if not k else
                   f"吉祥物：{MASCOT_LABELS.get(k, k)}（桌宠重启后同步）")

    def apply_skin(key):
        skin = SKINS.get(key)
        if not skin:
            return
        state.theme = skin["theme"]
        state.font = skin["font"]
        state.mascot = skin["mascot"]
        state.active_theme_id = ""
        state.custom_color = ""
        state.theme_before_nailong = None  # 皮肤自带主题，清掉联动记忆
        state.custom_color_before_nailong = ""
        state.active_theme_before_nailong = ""
        _clear_visual_overrides()
        state.save()
        if state.mascot:
            _sync_pet_mascot(state.mascot)
        apply_theme()
        rebuild_all()
        refresh_appearance()
        show_toast(f"已套用「{skin['name']}」")

    # ---------------- 完整主题 / 自定义主题 ----------------
    def _finish_theme_change(msg):
        state.save()
        if state.mascot:
            _sync_pet_mascot(state.mascot)
        apply_theme()
        rebuild_all()
        refresh_appearance()
        show_toast(msg)

    def apply_theme_bundle(key):
        """一键套用完整主题：只改配色/字体/弹窗，不再自动改桌宠。"""
        b = THEME_BUNDLES.get(key)
        if not b:
            return
        state.theme = b["theme"]
        state.custom_color = ""
        state.active_theme_id = ""
        state.font = b.get("font", "system")
        state.popup_accent = b.get("popup_accent", "")
        state.popup_title = b.get("popup_title", "")
        state.popup_bg = ""
        state.bubble_accent = b.get("bubble_accent", "")
        state.bubble_bg = ""
        _finish_theme_change(f"已换成完整主题「{b['name']}」")

    def apply_custom_theme(tid):
        t = next((x for x in (state.my_themes or [])
                  if x.get("id") == tid), None)
        if not t:
            return
        state.active_theme_id = tid
        state.theme = t.get("theme") if t.get("theme") in THEMES else state.theme
        state.custom_color = ""
        state.font = t.get("font") or state.font
        _apply_theme_visuals(t)
        state.theme_before_nailong = None
        state.custom_color_before_nailong = ""
        state.active_theme_before_nailong = ""
        _finish_theme_change(f"已套用我的主题「{t.get('name', '')}」")

    def delete_custom_theme(tid):
        t = next((x for x in (state.my_themes or [])
                  if x.get("id") == tid), None)
        if not t:
            return
        state.my_themes = [x for x in (state.my_themes or [])
                           if x.get("id") != tid]
        if state.active_theme_id == tid:
            state.active_theme_id = ""
            state.active_theme_before_nailong = ""
            _clear_visual_overrides()  # 弹窗样式不能留在已删除的主题上
        _finish_theme_change(f"已删除主题「{t.get('name', '')}」")

    def open_theme_editor(e=None):
        open_sheet("新建我的主题", build_theme_editor)

    def build_theme_editor():
        """四步导引式主题编辑器：颜色 → 桌宠 → 完成弹窗 → 提示弹窗。"""
        def _tf(value, hint="", w=None):
            return ft.TextField(
                value=value or "", hint_text=hint,
                width=w or (SHEET_INNER_W - 24), height=32, text_size=10.5,
                border_color="#E8EFEB", focused_border_color=UI["primary"],
                content_padding=ft.padding.symmetric(horizontal=8, vertical=4))

        f_name = _tf("我的主题", "给主题起个名字")
        f_primary = _tf(UI["primary"], "#2B2B2B", w=140)
        f_bg = _tf(UI["bg"], "#FAFAFA", w=140)
        f_deep = _tf(UI["primary_deep"], "#1A1A1A", w=140)
        f_pop_accent = _tf(POPUP_CFG.get("accent") or UI["primary"], "#2B2B2B", w=140)
        f_pop_title = _tf(POPUP_CFG.get("title") or "任务完成", "弹窗顶部小字")
        f_bub_accent = _tf(BUBBLE_CFG.get("accent") or UI["primary"], "#2B2B2B", w=140)

        def _fill_current(e=None):
            f_primary.value = UI["primary"]
            f_bg.value = UI["bg"]
            f_deep.value = UI["primary_deep"]
            f_pop_accent.value = POPUP_CFG.get("accent") or UI["primary"]
            f_bub_accent.value = BUBBLE_CFG.get("accent") or UI["primary"]
            safe_update()
            show_toast("已填入当前主题的颜色")

        def _pick_mascot(e=None):
            set_app_tab("mascot")
            show_toast("先选桌宠，再回来保存主题")

        def _save(e=None):
            name = str(f_name.value or "").strip()[:16] or "我的主题"
            def _hex(field, fallback):
                v = _norm_hex(field.value)
                return v if v else (fallback if _is_hex(fallback or "") else "")
            t = {
                "id": "t" + str(int(time.time() * 1000)),
                "name": name,
                "theme": state.theme,
                "primary": _hex(f_primary, UI["primary"]),
                "bg": _hex(f_bg, UI["bg"]),
                "deep": _hex(f_deep, UI["primary_deep"]),
                "soft": _mix_white(_hex(f_primary, UI["primary"]), 0.88),
                "mascot": state.mascot,
                "font": state.font,
                "popup_accent": _hex(f_pop_accent, POPUP_CFG.get("accent")),
                "popup_title": str(f_pop_title.value or "")[:24],
                "popup_bg": "",
                "bubble_accent": _hex(f_bub_accent, BUBBLE_CFG.get("accent")),
                "bubble_bg": "",
            }
            state.my_themes = (state.my_themes or []) + [t]
            state.active_theme_id = t["id"]
            state.mascot = t["mascot"]
            state.font = t["font"]
            _finish_theme_change(f"主题「{name}」已保存并启用")

        src = mascot_path(state.mascot)
        guide = ft.Container(
            content=ft.Column([
                txt("按 4 步做出自己的主题", 10.5, UI["text"], ft.FontWeight.W_700),
                ft.Container(height=5),
                txt("① 填颜色：主色管按钮/高亮，底色管界面，深色管强调", 9, UI["text_sub"]),
                txt("② 桌宠独立选择：当前「%s」，到吉祥物页可换" %
                    (MASCOT_LABELS.get(state.mascot, "") if state.mascot else "不显示"),
                    9, UI["text_sub"]),
                txt("③ 调完成弹窗：颜色和顶部小字都会跟着主题走", 9, UI["text_sub"]),
                txt("④ 调提示弹窗：提醒浮窗的边条与按钮颜色", 9, UI["text_sub"]),
                ft.Container(height=4),
                txt("保存后在「外观 → 皮肤 → 我的主题」一键切换。", 8.5, UI["text_faint"]),
            ], spacing=2),
            width=SHEET_INNER_W, padding=ft.padding.symmetric(horizontal=10, vertical=9),
            bgcolor=UI["primary_soft"], border_radius=11,
        )
        return ft.Column([
            guide,
            ft.Container(height=9),
            label("① 主题名称"),
            f_name,
            ft.Container(height=8),
            label("② 界面颜色"),
            ft.Row([txt("主色", 9.5, UI["text_sub"], width=42), f_primary,
                    txt("底色", 9.5, UI["text_sub"], width=42), f_bg],
                   spacing=4, width=SHEET_INNER_W),
            ft.Container(height=4),
            ft.Row([txt("深色", 9.5, UI["text_sub"], width=42), f_deep],
                   spacing=4, width=SHEET_INNER_W),
            ft.Container(height=3),
            opt_chip("填入当前主题颜色", False, _fill_current),
            ft.Container(height=8),
            label("③ 桌宠形象"),
            ft.Row([
                ft.Image(src=flet_src(src), width=38, height=38,
                         fit=ft.ImageFit.CONTAIN) if src else ft.Container(width=38, height=38),
                ft.Container(width=8),
                txt(MASCOT_LABELS.get(state.mascot, "") if state.mascot else "不显示桌宠", 10, UI["text_sub"]),
                ft.Container(width=8),
                opt_chip("去选桌宠", False, _pick_mascot),
            ], spacing=0, width=SHEET_INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=8),
            label("④ 完成弹窗"),
            ft.Row([txt("颜色", 9.5, UI["text_sub"], width=42), f_pop_accent],
                   spacing=4, width=SHEET_INNER_W),
            ft.Container(height=3),
            f_pop_title,
            ft.Container(height=8),
            label("⑤ 提示弹窗"),
            ft.Row([txt("颜色", 9.5, UI["text_sub"], width=42), f_bub_accent],
                   spacing=4, width=SHEET_INNER_W),
            ft.Container(height=12),
            ft.Row([
                opt_chip("保存并启用主题", True, _save),
                ft.Container(width=8),
                opt_chip("返回外观", False, lambda e: set_app_tab("skin")),
            ], spacing=0, width=SHEET_INNER_W),
        ], spacing=0, scroll=ft.ScrollMode.AUTO, width=SHEET_INNER_W)

    def switch_row(title, sub, value, on_change):
        return ft.Container(
            content=ft.Row([
                ft.Column([
                    txt(title, 10.5, UI["text"]),
                    txt(sub, 8.5, UI["text_faint"], max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS, width=SHEET_INNER_W - 110),
                ], spacing=1, width=SHEET_INNER_W - 110),
                ft.Container(width=8),
                ft.Switch(value=value, on_change=on_change, scale=0.75),
            ], spacing=0, width=SHEET_INNER_W - 20,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            width=SHEET_INNER_W, padding=ft.padding.symmetric(horizontal=10, vertical=5),
            bgcolor="#F8FBF9", border_radius=10,
        )

    def toggle_autostart(e):
        on = bool(e.control.value)
        ok = set_autostart(on)
        if not ok:
            e.control.value = is_autostart()
            show_toast("开机自启设置失败，请检查权限或安全软件")
        else:
            show_toast("开机自启已开启" if on else "已关闭开机自启")
        safe_update()

    def toggle_sys_toast(e):
        on = bool(e.control.value)
        state.sys_toast = on
        state.save()
        if on and not system_toast_allowed():
            # 系统通知总开关关着的话，顺带打开它（只改当前用户这一个值）
            set_system_toast(True)

    capture = {"action": None, "pick": ""}     # 等按键的快捷键 / 等文件的类型

    def _norm_key(k):
        k = (k or "").strip()
        low = k.lower()
        table = {"enter": "enter", " ": "space", "spacebar": "space", "esc": "esc",
                 "escape": "esc", "tab": "tab", "backspace": "backspace",
                 "delete": "delete", "insert": "insert", "home": "home", "end": "end",
                 "page up": "pageup", "page down": "pagedown",
                 "arrowleft": "left", "arrowright": "right",
                 "arrowup": "up", "arrowdown": "down", "meta": "", "win": ""}
        if low in table:
            return table[low]
        if len(k) == 1 and k.isprintable():
            return low
        if low.startswith("f") and low[1:].isdigit():
            return low
        return low

    def combo_display(c):
        parts = [p for p in str(c or "").split("+") if p]
        names = {"shift": "Shift", "ctrl": "Ctrl", "alt": "Alt"}
        out = [names.get(p, p.capitalize()) for p in parts[:-1]]
        if parts:
            last = parts[-1]
            out.append(last.upper() if len(last) == 1 else names.get(last, last.upper()))
        return " + ".join(out)

    def start_capture(action):
        capture["action"] = action
        rebuild_settings()
        show_toast("现在按下要用的键（可以带 Shift / Ctrl / Alt）")

    def rebuild_settings():
        try:
            sheet_body.content = build_settings_body()
            safe_update()
        except Exception:
            pass

    def on_key_event(e):
        act = capture.get("action")
        if not act:
            return
        key = e.key or ""
        low = key.lower()
        if low in ("shift", "control", "ctrl", "alt", "meta", "win", "capslock"):
            return
        norm = _norm_key(key)
        if not norm:
            return
        mods = []
        if getattr(e, "ctrl", False):
            mods.append("ctrl")
        if getattr(e, "alt", False):
            mods.append("alt")
        if getattr(e, "shift", False) and len(norm) > 1:
            mods.append("shift")
        elif getattr(e, "shift", False) and norm.isalpha():
            mods.append("shift")
        combo = "+".join(mods + [norm])
        state.bubble_keys[act] = combo
        state.save()
        sync_visuals()
        capture["action"] = None
        rebuild_settings()
        show_toast(f"记下了：{combo_display(combo)}")

    page.on_keyboard_event = on_key_event

    def key_box(action, title):
        cur = str((state.bubble_keys or {}).get(action, ""))
        active = capture["action"] == action
        label = "按一个键…" if active else combo_display(cur)
        return ft.Row([
            txt(title, 10, UI["text_sub"]),
            ft.Container(width=6),
            ft.Container(
                content=txt(label, 10 if not active else 9.5,
                            UI["primary"] if active else UI["text"],
                            ft.FontWeight.W_600),
                width=78, height=26, border_radius=8,
                bgcolor=UI["primary_soft"] if active else "#FFFFFF",
                border=ft.border.all(1, UI["primary"] if active else "#E8EFEB"),
                alignment=ft.alignment.center,
                on_click=lambda e, _a=action: start_capture(_a), ink=True,
            ),
        ], spacing=0, width=150, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def backup_now():
        try:
            src = DATA_FILE
            dst = DATA_DIR / ("backup-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            show_toast(f"已备份：{dst.name}")
        except Exception as e:
            show_toast(f"备份失败：{str(e)[:40]}")

    def restore_backup_pick():
        try:
            capture["pick"] = "restore"
            file_picker.pick_files(allow_multiple=False, allowed_extensions=["json"])
        except Exception as e:
            show_toast(f"打开文件框失败：{e}")

    def restore_from_file(path):
        d = confirm("用这个备份覆盖当前数据？", "当前数据会先自动备份一份。",
                    lambda: _do_restore(path))

    def _do_restore(path):
        try:
            text = Path(path).read_text(encoding="utf-8")
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("不是轻记的备份文件")
            try:
                (DATA_DIR / "before-restore.json").write_text(
                    DATA_FILE.read_text(encoding="utf-8"), encoding="utf-8")
            except Exception:
                pass
            DATA_FILE.write_text(text, encoding="utf-8")
            loaded2 = load_state()
            state.from_dict(loaded2 or {})
            apply_theme()
            sync_visuals()
            close_sheet()
            rebuild_all()
            show_toast("已从备份恢复")
        except Exception as e:
            show_toast(f"恢复失败：{str(e)[:40]}")

    # ---------- 通用确认弹窗 ----------
    confirm_host = ft.Container(visible=False, left=0, top=0, width=WIN_W, height=WIN_H,
                                bgcolor=a("#0A1712", 0.30),
                                alignment=ft.alignment.center)

    def confirm(title, body, on_ok):
        def ok(e):
            confirm_host.visible = False
            safe_update()
            try:
                on_ok()
            except Exception as ex:
                print(f"确认动作失败: {ex}")

        def no(e):
            confirm_host.visible = False
            safe_update()

        confirm_host.content = ft.Container(
            content=ft.Column([
                txt(title, 12.5, UI["text"], ft.FontWeight.W_700),
                ft.Container(height=6),
                txt(body, 10, UI["text_sub"], max_lines=3),
                ft.Container(height=14),
                ft.Row([
                    ft.Container(
                        content=txt("取消", 10.5, UI["text_sub"]),
                        width=100, height=32, border_radius=10, bgcolor="#F4F8F6",
                        alignment=ft.alignment.center, on_click=no, ink=True),
                    ft.Container(width=8),
                    ft.Container(
                        content=txt("确定", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                        width=100, height=32, border_radius=10,
                        bgcolor=UI["primary"], alignment=ft.alignment.center,
                        on_click=ok, ink=True),
                ], spacing=0, width=208),
            ], spacing=0, width=240),
            padding=ft.padding.all(16), bgcolor="#FFFFFF", border_radius=16,
            shadow=ft.BoxShadow(blur_radius=26, color=a("#0E3B2A", 0.26),
                                offset=ft.Offset(0, 10)),
        )
        confirm_host.visible = True
        safe_update()

    # ---------- 红灯关闭选择弹窗：直接退出 / 最小化 ----------
    close_choice_host = ft.Container(visible=False, left=0, top=0,
                                     width=WIN_W, height=WIN_H,
                                     bgcolor=a("#0A1712", 0.34),
                                     alignment=ft.alignment.center)

    def ask_close_action(e=None):
        """点红灯：让用户选「直接退出」还是「最小化到托盘」。"""
        # 适配全屏下的弹窗尺寸
        fs = _is_fullscreen()
        card_w = 320 if fs else 248
        card_h = 300 if fs else None

        def do_exit(_e):
            close_choice_host.visible = False
            safe_update()
            _really_close()

        def do_minimize(_e):
            close_choice_host.visible = False
            safe_update()
            win_close()

        def do_cancel(_e):
            close_choice_host.visible = False
            safe_update()

        card = ft.Container(
            content=ft.Column([
                ft.Container(
                    content=ft.Icon(ft.icons.CLOSE, size=sc(22),
                                    color="#FF5F57"),
                    width=sc(40), height=sc(40), border_radius=sc(20),
                    bgcolor=a("#FF5F57", 0.12), alignment=ft.alignment.center),
                ft.Container(height=sc(10)),
                txt("要怎么离开轻记？", 13, UI["text"], ft.FontWeight.W_700),
                ft.Container(height=sc(5)),
                txt("直接退出会关闭所有提醒；最小化则留在托盘继续提醒。",
                    9.5, UI["text_sub"], max_lines=3,
                    width=card_w - 32, text_align=ft.TextAlign.CENTER),
                ft.Container(height=sc(16)),
                ft.Container(
                    content=txt("直接退出", 11, "#FFFFFF", ft.FontWeight.W_600),
                    width=card_w - 32, height=sc(38), border_radius=sc(11),
                    bgcolor="#FF5F57", alignment=ft.alignment.center,
                    on_click=do_exit, ink=True),
                ft.Container(height=sc(8)),
                ft.Container(
                    content=txt("最小化到托盘", 11, UI["text"], ft.FontWeight.W_600),
                    width=card_w - 32, height=sc(38), border_radius=sc(11),
                    bgcolor="#F0F5F2", alignment=ft.alignment.center,
                    on_click=do_minimize, ink=True),
                ft.Container(height=sc(6)),
                ft.Container(
                    content=txt("取消", 9.5, UI["text_faint"]),
                    width=card_w - 32, height=sc(26), alignment=ft.alignment.center,
                    on_click=do_cancel, ink=True),
            ], spacing=0, width=card_w,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=16, vertical=18),
            bgcolor="#FFFFFF", border_radius=18,
            shadow=ft.BoxShadow(blur_radius=30, color=a("#0E3B2A", 0.3),
                                offset=ft.Offset(0, 12)),
        )
        close_choice_host.content = card
        close_choice_host.visible = True
        safe_update()

    def build_onboarding():
        steps = [
            ("1", "按四象限记下来", "在「今日」里切换重要 / 紧急，点右边圆钮或 + 新建"),
            ("2", "给它一个提醒", "填日期和时间，到点会弹浮窗，按 A 直接完成"),
            ("3", "让它在桌面陪你", "点右上角爪印切到桌宠，双击桌宠回到这里"),
        ]
        rows = []
        for num, title, desc in steps:
            rows.append(ft.Row([
                ft.Container(
                    content=txt(num, 9, "#FFFFFF", ft.FontWeight.W_700),
                    width=18, height=18, border_radius=9, bgcolor=UI["primary"],
                    alignment=ft.alignment.center),
                ft.Container(width=8),
                ft.Column([
                    txt(title, 10.5, UI["text"], ft.FontWeight.W_600),
                    txt(desc, 9, UI["text_faint"], width=SHEET_INNER_W - 70),
                ], spacing=1),
            ], spacing=0, width=SHEET_INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.START))
            rows.append(ft.Container(height=8))

        def dismiss(e):
            state.onboarded = True
            state.save()
            close_sheet()

        return ft.Column([
            ft.Container(
                content=ft.Row([
                    ft.Image(src=flet_src(mascot_path(state.mascot)),
                             width=54, height=64, fit=ft.ImageFit.CONTAIN)
                    if mascot_path(state.mascot) else ft.Container(width=54, height=64),
                    ft.Container(width=10),
                    ft.Column([
                        txt("欢迎来到轻记", 13, UI["text"], ft.FontWeight.W_700),
                        ft.Container(height=2),
                        txt("三步就能开始用", 9.5, UI["text_faint"]),
                    ], spacing=0),
                ], spacing=0, width=SHEET_INNER_W - 20,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                bgcolor="#F8FBF9", border_radius=12, width=SHEET_INNER_W),
            ft.Container(height=12),
            ft.Column(rows, spacing=0, width=SHEET_INNER_W),
            ft.Container(height=10),
            ft.Container(
                content=txt("开始使用", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                width=SHEET_INNER_W, height=34, border_radius=10,
                bgcolor=UI["primary"], alignment=ft.alignment.center,
                on_click=dismiss, ink=True),
        ], spacing=0, width=SHEET_INNER_W)

    # ---------- 全局搜索 ----------
    search_q = ft.TextField(
        hint_text="搜索事项…", width=SHEET_INNER_W - 40, height=34, text_size=11,
        border_radius=10, bgcolor="#F7FAF8", border_color="#E8EFEB",
        focused_border_color=UI["primary"],
        content_padding=ft.padding.symmetric(horizontal=10, vertical=6),
        hint_style=ft.TextStyle(size=11, color=UI["text_faint"]),
        on_change=lambda e: search_refresh())
    search_list = ft.Column(spacing=6, width=SHEET_INNER_W,
                            scroll=ft.ScrollMode.AUTO, expand=True)

    def search_refresh():
        kw = (search_q.value or "").strip()
        search_list.controls.clear()
        if not kw:
            search_list.controls.append(txt("输入关键词，标题和类型都会被搜到", 9.5,
                                            UI["text_faint"]))
        else:
            q = kw.lower()
            hit = [x for x in state.items
                   if q in str(x.get("title", "")).lower()
                   or q in TYPES.get(x.get("type", "todo"), {}).get("name", "").lower()]
            if not hit:
                search_list.controls.append(txt(f"没有找到「{kw}」", 9.5,
                                                UI["text_faint"]))
            for it in hit[:30]:
                t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
                search_list.controls.append(ft.Container(
                    content=ft.Row([
                        ft.Container(width=7, height=7, border_radius=4,
                                     bgcolor=t["color"]),
                        ft.Container(width=7),
                        txt(it.get("title", ""), 10.5,
                            UI["text_faint"] if it.get("done") else UI["text"],
                            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True),
                        txt(t["name"], 8.5, t["color"]),
                    ], spacing=0, width=SHEET_INNER_W - 20,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    height=32, padding=ft.padding.symmetric(horizontal=8),
                    bgcolor="#F8FBF9", border_radius=9,
                    on_click=lambda e, _it=it: (close_sheet(), open_editor(_it)),
                    ink=True,
                ))
        safe_update()

    def open_search(e=None):
        search_q.value = ""
        search_refresh()
        open_sheet("搜索", lambda: ft.Column([
            search_q, ft.Container(height=8), search_list,
        ], spacing=0, width=SHEET_INNER_W))

    tag_new_input = ft.TextField(
        hint_text="新标签名", width=SHEET_INNER_W - 92, height=34, text_size=11,
        border_radius=9, bgcolor="#F7FAF8", border_color="#E8EFEB",
        focused_border_color=UI["primary"], max_length=6,
        content_padding=ft.padding.symmetric(horizontal=10, vertical=6))

    def add_tag(e=None):
        name = (tag_new_input.value or "").strip()
        if not name:
            show_toast("先写个标签名")
            return
        if any(t["name"] == name for t in state.tags):
            show_toast("已经有同名标签了")
            return
        color = TAG_COLORS[len(state.tags) % len(TAG_COLORS)]
        state.tags.append({"id": uid(), "name": name, "color": color})
        state.save()
        tag_new_input.value = ""
        rebuild_settings()
        show_toast("标签已添加")

    def del_tag(tid, name):
        def do():
            state.tags = [t for t in state.tags if t["id"] != tid]
            # 清理所有事项上的该标签引用
            for it in state.items:
                if tid in (it.get("tagIds") or []):
                    it["tagIds"] = [x for x in it["tagIds"] if x != tid]
            if view.get("tag") == tid:
                view["tag"] = None
            state.save()
            rebuild_settings()
            show_toast(f"已删除标签「{name}」")
        confirm("删除标签", f"删除「{name}」？事项本身不会删除，只会移除这个标签。", do)

    def open_ai_setup_panel(e=None):
        """统一 AI 接入面板：预设 + 自填 Key + 测试 + 插件 + 桌宠同步 + 功能开关。"""
        import ai_providers as _prov

        cur = getattr(state, "ai_preset", "") or ""
        preset_names = list(_prov.PRESETS.keys())
        dd_preset = ft.Dropdown(
            value=cur if cur in preset_names else (preset_names[0] if preset_names else None),
            options=[ft.dropdown.Option(n) for n in preset_names],
            width=SHEET_INNER_W - 32, text_size=11, border_color="#E8EFEB",
            focused_border_color=UI["primary"], hint_text="选择服务商（可自定义）",
        )
        tf_base = ft.TextField(
            value=getattr(state, "ai_base_url", ""),
            label="接口地址 base_url", hint_text="https://api.deepseek.com",
            width=SHEET_INNER_W - 32, text_size=11, border_color="#E8EFEB",
            focused_border_color=UI["primary"])
        tf_key = ft.TextField(
            value=getattr(state, "ai_api_key", ""),
            label="API Key（只存本机）", hint_text="sk-...（留空则关闭 AI 功能）",
            password=True, can_reveal_password=True,
            width=SHEET_INNER_W - 32, text_size=11, border_color="#E8EFEB",
            focused_border_color=UI["primary"])
        tf_model = ft.TextField(
            value=getattr(state, "ai_model", "") or "deepseek-chat",
            label="模型名", hint_text="deepseek-chat",
            width=SHEET_INNER_W - 32, text_size=11, border_color="#E8EFEB",
            focused_border_color=UI["primary"])

        def apply_preset(e=None):
            p = _prov.PRESETS.get(dd_preset.value)
            if not p:
                return
            url, model = p[0], p[1]
            tf_base.value = url
            tf_model.value = model
            state.ai_preset = dd_preset.value
            safe_update()
            show_toast(f"已填入 {dd_preset.value} 预设，填 Key 后保存")

        dd_preset.on_change = apply_preset

        def save_cfg(e=None):
            state.ai_preset = dd_preset.value or ""
            state.ai_base_url = (tf_base.value or "").strip()
            state.ai_api_key = (tf_key.value or "").strip()
            state.ai_model = (tf_model.value or "").strip() or "deepseek-chat"
            state.save()
            show_toast("AI 配置已保存" if state.ai_api_key
                       else "已保存（未填 Key，AI 功能关闭）")

        def test_conn(e=None):
            save_cfg()
            if not _ai.is_configured(state):
                show_toast("请先填 API Key")
                return
            show_toast("正在连接 AI…")

            async def _do():
                t, err = _ai.chat(state, "你是轻记助手。", "只回复两个字：可用",
                                  timeout=15, max_tokens=20)
                if not err:
                    show_toast(f"AI 连接成功：{(t or '')[:20]}")
                else:
                    show_toast(f"AI 连接失败：{str(err)[:60]}")

            try:
                page.run_task(_do)
            except Exception:
                show_toast("测试启动失败")

        plugins = _prov.list_plugins()
        plugin_txt = ("已装插件：\n" + "\n".join("• " + p for p in plugins)) if plugins \
            else "plugins 目录暂无插件。可放入 *.py 扩展 AI 能力。"

        def open_plugins_dir(e=None):
            try:
                d = _prov.plugins_dir()
                d.mkdir(parents=True, exist_ok=True)
                os.startfile(str(d))
            except Exception as ex:
                show_toast(f"打开插件目录失败：{ex}")

        body = ft.Column([
            ft.Row([
                ft.Icon(ft.icons.AUTO_AWESOME, size=16, color=UI["primary"]),
                txt("统一 AI 接入", 12, UI["text"], ft.FontWeight.W_700, expand=True),
            ], spacing=6),
            ft.Container(height=4),
            txt("选预设快速填好地址与模型，填 Key 即可用；Key 只存本机，不上传。",
                8.5, UI["text_faint"], max_lines=2),
            ft.Container(height=8),
            label("① 选择服务商 / 预设"),
            dd_preset,
            ft.Container(height=8),
            label("② 填入接口信息（自定义服务商可手填）"),
            tf_base,
            ft.Container(height=6), tf_key,
            ft.Container(height=6), tf_model,
            ft.Container(height=10),
            ft.Row([
                ft.Container(content=ft.Row([
                    ft.Icon(ft.icons.SAVE_OUTLINED, size=13, color="#FFFFFF"),
                    txt("保存配置", 10, "#FFFFFF", ft.FontWeight.W_600),
                ], spacing=5), expand=True, height=34, border_radius=9,
                    bgcolor=UI["primary"], alignment=ft.alignment.center,
                    ink=True, on_click=save_cfg),
                ft.Container(width=8),
                ft.Container(content=ft.Row([
                    ft.Icon(ft.icons.NETWORK_CHECK, size=13, color=UI["primary_deep"]),
                    txt("测试连接", 10, UI["primary_deep"], ft.FontWeight.W_600),
                ], spacing=5), expand=True, height=34, border_radius=9,
                    bgcolor=UI["primary_soft"], alignment=ft.alignment.center,
                    ink=True, on_click=test_conn),
            ], spacing=0),
            ft.Container(height=6),
            txt("接入后可用于：AI 监督分心 / 复盘、名单推荐、课表识别、桌宠对话。",
                8, UI["text_faint"], max_lines=2),
            ft.Container(height=10),
            label("插件（DeepSeek / 其他 AI 软件扩展）"),
            ft.Container(
                content=ft.Column([
                    txt(plugin_txt, 8.5, UI["text_sub"], max_lines=6, selectable=True),
                    ft.Container(height=6),
                    ft.Row([
                        opt_chip("打开插件目录", False, open_plugins_dir),
                    ], spacing=0),
                ], spacing=0),
                bgcolor="#F7FAF8", border_radius=10,
                padding=ft.padding.all(10), width=SHEET_INNER_W - 24),
            ft.Container(height=10),
            txt("提示：桌宠双击即可发起 AI 对话，自动读取这里的配置。",
                8, UI["text_faint"], max_lines=2),
        ], spacing=0, width=SHEET_INNER_W, scroll=ft.ScrollMode.AUTO)
        open_sheet("AI 接入", lambda: body)

    def build_settings_body():
        tag_list = ft.Column(spacing=5)
        for t in state.tags:
            tag_list.controls.append(ft.Row([
                ft.Container(width=8, height=8, border_radius=4, bgcolor=t["color"]),
                txt(t["name"], 10.5, UI["text"], expand=True),
                ft.Container(
                    content=ft.Icon(ft.icons.CLOSE, size=11, color=UI["text_faint"]),
                    width=20, height=20, border_radius=10, alignment=ft.alignment.center,
                    tooltip="删除标签", ink=True,
                    on_click=lambda e, _id=t["id"], _n=t["name"]: del_tag(_id, _n),
                ),
            ], spacing=7, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        if not state.tags:
            tag_list.controls.append(txt("还没有标签，在下面加一个", 9.5, UI["text_faint"]))
        tag_add_row = ft.Row([
            tag_new_input,
            ft.Container(
                content=ft.Icon(ft.icons.ADD, size=15, color="#FFFFFF"),
                width=34, height=34, border_radius=9, bgcolor=UI["primary"],
                alignment=ft.alignment.center, tooltip="添加标签",
                on_click=add_tag, ink=True,
            ),
        ], spacing=6, width=SHEET_INNER_W,
            vertical_alignment=ft.CrossAxisAlignment.CENTER)

        toast_note = "顺带弹一条 Windows 通知（可选）"
        if not system_toast_allowed():
            toast_note = "系统通知开关是关的，打开这里会一并开启"

        def _toggle_portrait(e):
            on = bool(e.control.value)
            _set_portrait(on)
            if getattr(state, "portrait", False) != on:
                e.control.value = not on   # 切换失败时把开关弹回

        def _toggle_killfeed(e):
            state.killfeed = bool(e.control.value)
            state.save()

        def _toggle_killfeed_sound(e):
            state.killfeed_sound = bool(e.control.value)
            state.save()

        def _toggle_focus_sound(e):
            state.focus_sound = bool(e.control.value)
            state.save()

        # 专注时长输入：1-240 分钟，失焦/回车保存，下次开始生效
        f_focus_min = ft.TextField(
            value=str(state.focus_min), width=62, height=34,
            text_size=11, keyboard_type=ft.KeyboardType.NUMBER,
            border_color="#E8EFEB", focused_border_color=UI["primary"],
        )
        f_break_min = ft.TextField(
            value=str(state.break_min), width=62, height=34,
            text_size=11, keyboard_type=ft.KeyboardType.NUMBER,
            border_color="#E8EFEB", focused_border_color=UI["primary"],
        )

        def _save_focus_dur(e=None):
            changed = False
            for fld, attr, default in ((f_focus_min, "focus_min", 25),
                                       (f_break_min, "break_min", 5)):
                try:
                    v = max(1, min(240, int(str(fld.value).strip())))
                except Exception:
                    v = default
                fld.value = str(v)
                if getattr(state, attr) != v:
                    setattr(state, attr, v)
                    changed = True
            state.save()
            safe_update()
            show_toast("专注时长已保存，下次开始生效" if changed else "专注时长未变化")

        f_focus_min.on_blur = _save_focus_dur
        f_break_min.on_blur = _save_focus_dur

        # ---- AI 接口配置（OpenAI 兼容；Key 只存本地）----
        f_ai_base = ft.TextField(
            value=state.ai_base_url, width=SHEET_INNER_W - 20, height=36,
            text_size=10.5, border_color="#E8EFEB",
            focused_border_color=UI["primary"], hint_text="https://api.deepseek.com",
        )
        f_ai_key = ft.TextField(
            value=state.ai_api_key, width=SHEET_INNER_W - 20, height=36,
            text_size=10.5, password=True, can_reveal_password=True,
            border_color="#E8EFEB", focused_border_color=UI["primary"],
            hint_text="sk-...（留空则关闭 AI 功能）",
        )
        f_ai_model = ft.TextField(
            value=state.ai_model, width=SHEET_INNER_W - 20, height=36,
            text_size=10.5, border_color="#E8EFEB",
            focused_border_color=UI["primary"], hint_text="deepseek-chat",
        )

        def _save_ai_cfg(e=None):
            state.ai_base_url = (f_ai_base.value or "").strip() or "https://api.deepseek.com"
            state.ai_api_key = (f_ai_key.value or "").strip()
            state.ai_model = (f_ai_model.value or "").strip() or "deepseek-chat"
            state.save()
            show_toast("AI 配置已保存到本地" if state.ai_api_key else "AI 配置已保存（未填 Key，AI 功能关闭）")

        def _test_ai(e=None):
            _save_ai_cfg()
            if not _ai.is_configured(state):
                show_toast("请先填 API Key")
                return
            show_toast("正在连接 AI…")

            async def _do():
                txt_, err = _ai.chat(
                    state, "你是轻记助手。", "只回复两个字：可用",
                    timeout=15, max_tokens=20)
                show_toast(f"AI 连接成功：{txt_[:20]}" if not err
                           else f"AI 连接失败：{err[:60]}")

            try:
                page.run_task(_do)
            except Exception:
                show_toast("AI 测试启动失败")

        f_ai_base.on_blur = _save_ai_cfg
        f_ai_key.on_blur = _save_ai_cfg
        f_ai_model.on_blur = _save_ai_cfg

        def _toggle_ai_supervise(e):
            want = bool(e.control.value)
            if want and not _ai.is_configured(state):
                # 必须把内存态也回滚并落盘，否则界面关了、重启又偷偷打开
                state.ai_supervise = False
                e.control.value = False
                state.save()
                show_toast("请先在下面填 API Key")
            else:
                state.ai_supervise = want
                state.save()
                show_toast("AI 监督已开启" if want else "AI 监督已关闭")

        def _toggle_ai_review(e):
            want = bool(e.control.value)
            if want and not _ai.is_configured(state):
                state.ai_review = False
                e.control.value = False
                state.save()
                show_toast("请先在下面填 API Key")
            else:
                state.ai_review = want
                state.save()
                show_toast("AI 复盘已开启" if want else "AI 复盘已关闭")

        return ft.Column([
            label("提醒"),
            switch_row("开机自动启动", "不打开程序也能收到提醒",
                       is_autostart(), toggle_autostart),
            ft.Container(height=4),
            switch_row("系统通知", toast_note,
                       bool(state.sys_toast), toggle_sys_toast),
            ft.Container(height=8),
            label("界面"),
            ft.Container(
                content=ft.Column([
                    ft.Row([
                        txt("按钮字号", 10.5, UI["text"]),
                        ft.Container(width=8),
                        txt("胶囊 / 按钮上的文字大小", 8.5, UI["text_faint"]),
                    ], spacing=0, width=SHEET_INNER_W - 30),
                    ft.Container(height=6),
                    btn_scale_row(),
                ], spacing=0),
                width=SHEET_INNER_W,
                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                bgcolor="#F8FBF9", border_radius=10,
            ),
            ft.Container(height=4),
            switch_row("竖屏贴边模式", "像 QQ 贴左边，鼠标移到左边缘唤出（横屏不受影响）",
                       bool(getattr(state, "portrait", False)), _toggle_portrait),
            ft.Container(height=4),
            switch_row("完成击杀反馈", "双击事项完成时，屏幕下方闪一次反馈（不抢焦点）",
                       bool(getattr(state, "killfeed", True)), _toggle_killfeed),
            ft.Container(height=4),
            switch_row("反馈音效", "完成反馈配一声短促击杀音",
                       bool(getattr(state, "killfeed_sound", True)), _toggle_killfeed_sound),
            ft.Container(height=8),
            label("专注模式"),
            ft.Row([
                txt("专注", 10.5, UI["text_sub"]), f_focus_min, txt("分钟", 9.5, UI["text_faint"]),
                ft.Container(width=10),
                txt("休息", 10.5, UI["text_sub"]), f_break_min, txt("分钟", 9.5, UI["text_faint"]),
            ], spacing=4, width=INNER_W, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=4),
            switch_row("结束提示音", "专注/休息结束时播一声提示",
                       bool(getattr(state, "focus_sound", True)), _toggle_focus_sound),
            ft.Container(height=4),
            txt("断网选项已移到「专注」页；启动应用本身不会断网。", 8.5, UI["text_faint"]),
            ft.Container(height=4),
            switch_row("AI 监督分心", "专注/约束时抓窗口标题交 AI 判断是否偏离目标",
                       bool(getattr(state, "ai_supervise", False)), _toggle_ai_supervise),
            ft.Container(height=4),
            switch_row("AI 结束复盘", "专注结束生成简短点评（在专注页显示）",
                       bool(getattr(state, "ai_review", False)), _toggle_ai_review),
            ft.Container(height=4),
            opt_chip("⚡ 一键接入 AI（预设/插件/桌宠）", True, open_ai_setup_panel),
            ft.Container(height=8),
            label("浮窗快捷键（浮窗弹出时按一下）"),
            ft.Container(
                content=ft.Row([
                    key_box("done", "完成"),
                    key_box("snooze", "稍后"),
                    key_box("dismiss", "知道了"),
                ], spacing=8, width=SHEET_INNER_W - 20),
                width=SHEET_INNER_W,
                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                bgcolor="#F8FBF9", border_radius=10,
            ),
            ft.Container(height=8),
            label("数据"),
            ft.Container(
                content=ft.Row([
                    opt_chip("立即备份", False, lambda e: backup_now()),
                    ft.Container(width=6),
                    opt_chip("从备份恢复", False, lambda e: restore_backup_pick()),
                ], spacing=0, width=SHEET_INNER_W - 20),
                width=SHEET_INNER_W,
                padding=ft.padding.symmetric(horizontal=10, vertical=7),
                bgcolor="#F8FBF9", border_radius=10,
            ),
            ft.Container(height=4),
            txt(f"自动备份：{DATA_DIR / 'backup.json'}（每次保存保留上一版）",
                8.5, UI["text_faint"]),
            ft.Container(height=8),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.FOLDER_OUTLINED, size=13, color=UI["primary"]),
                    txt("数据存储位置", 10.5, UI["text"]),
                ], spacing=7),
                padding=ft.padding.symmetric(horizontal=10, vertical=7),
                bgcolor="#F7FAF8", border_radius=9,
            ),
            ft.Text(str(DATA_FILE), size=9, color=UI["text_faint"],
                    font_family=ff(), selectable=True, width=SHEET_INNER_W),
            ft.Container(height=8),
            label("我的标签"),
            tag_list,
            ft.Container(height=6),
            tag_add_row,
            ft.Container(height=10),
            label("关于"),
            txt("轻记 · 把要做的事，轻轻放下", 9.5, UI["text_faint"]),
        ], spacing=6, scroll=ft.ScrollMode.AUTO, width=SHEET_INNER_W)

    def build_trash_body():
        if not state.trash:
            return empty_hint("回收站是空的")
        sel = refs.setdefault("trash_sel", set())
        rows = []
        for it in state.trash:
            checked = it.get("id") in sel

            def toggle(e, _it=it):
                if _it.get("id") in sel:
                    sel.discard(_it.get("id"))
                else:
                    sel.add(_it.get("id"))
                sheet_body.content = build_trash_body()
                safe_update()

            rows.append(ft.Container(
                content=ft.Row([
                    ft.Container(
                        content=ft.Icon(ft.icons.CHECK, size=10, color="#FFFFFF")
                        if checked else None,
                        width=16, height=16, border_radius=4,
                        bgcolor=UI["primary"] if checked else "#FFFFFF",
                        border=ft.border.all(1.2, UI["primary"] if checked else "#DCE5E0"),
                        alignment=ft.alignment.center, on_click=toggle, ink=True),
                    ft.Container(width=7),
                    txt(it.get("title", ""), 11, UI["text"], expand=True, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Container(
                        content=txt("恢复", 9.5, UI["primary"]),
                        padding=ft.padding.symmetric(horizontal=9, vertical=4),
                        bgcolor=UI["primary_soft"], border_radius=7,
                        on_click=lambda e, _it=it: restore(_it), ink=True,
                    ),
                ], spacing=0, width=SHEET_INNER_W,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(vertical=7),
                border=ft.border.only(bottom=ft.BorderSide(1, UI["divider"])),
            ))

        def bulk_restore(e):
            ids = list(refs.get("trash_sel") or [])
            if not ids:
                show_toast("先勾选要恢复的")
                return
            for it in list(state.trash):
                if it.get("id") in ids:
                    state.trash.remove(it)
                    it["createdAt"] = int(time.time() * 1000)
                    state.items.insert(0, it)
            refs["trash_sel"] = set()
            state.save()
            sheet_body.content = build_trash_body()
            render_panel()
            show_toast(f"已恢复 {len(ids)} 项")

        def bulk_delete(e):
            ids = list(refs.get("trash_sel") or [])
            if not ids:
                show_toast("先勾选要删除的")
                return

            def do():
                state.trash[:] = [x for x in state.trash if x.get("id") not in ids]
                refs["trash_sel"] = set()
                state.save()
                sheet_body.content = build_trash_body()
                render_panel()
                show_toast(f"已彻底删除 {len(ids)} 项")

            confirm("彻底删除这些事项？", "删除后无法恢复。", do)

        bar = ft.Row([
            opt_chip("全选", False, lambda e: _select_all_trash()),
            ft.Container(width=6),
            opt_chip("恢复选中", False, bulk_restore),
            ft.Container(width=6),
            opt_chip("清空已选", False, bulk_delete),
        ], spacing=0, width=SHEET_INNER_W)

        return ft.Column([
            bar, ft.Container(height=8),
            ft.Column(rows, spacing=0, scroll=ft.ScrollMode.AUTO,
                      width=SHEET_INNER_W, expand=True),
            ft.Container(height=4),
            txt(f"超过 {TRASH_TTL_DAYS} 天会自动清理 · 最多保留 {TRASH_LIMIT} 项",
                8.5, UI["text_faint"]),
        ], spacing=0, width=SHEET_INNER_W)

    def _select_all_trash():
        refs["trash_sel"] = {x.get("id") for x in state.trash}
        sheet_body.content = build_trash_body()
        safe_update()

    def restore(item):
        state.trash.remove(item)
        item["createdAt"] = int(time.time() * 1000)
        state.items.insert(0, item)
        state.save()
        close_sheet()
        render_panel()
        show_toast("已恢复")

    # ============================================================
    # 组装
    # ============================================================
    strip_host = ft.Container(width=WIN_W, height=STRIP_H)
    body_host = ft.Stack([], width=BODY_W, height=BODY_H)

    def build_portrait_nav():
        """竖屏顶部横排导航：今日/清单/目标/统计 平分一行。"""
        n = len(NAV_SPEC)
        cell = max(60, (BODY_W - 12) // n)
        cells = []
        for k, label, icon, color in NAV_SPEC:
            active = view["tab"] == k
            cells.append(ft.Container(
                content=ft.Column([
                    ft.Icon(icon, size=15,
                            color=UI["primary_deep"] if active else UI["text_faint"]),
                    txt(label, 9.5,
                        UI["text"] if active else UI["text_sub"],
                        ft.FontWeight.W_700 if active else ft.FontWeight.W_400),
                ], spacing=1, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER),
                width=cell, height=P_NAV_H - 8, border_radius=10,
                bgcolor=UI["primary_soft"] if active else a(UI["primary"], 0.05),
                alignment=ft.alignment.center, ink=True,
                on_click=lambda e, _k=k: switch_tab(_k),
            ))
        return ft.Container(
            content=ft.Row(cells, spacing=2, alignment=ft.MainAxisAlignment.SPACE_EVENLY),
            left=2, top=2, width=BODY_W - 4, height=P_NAV_H,
        )

    def build_portrait_dock():
        """竖屏底部横排快捷圆钮。"""
        circles = []
        for k, icon, tip in DOCK_SPEC:
            circles.append(ft.Container(
                content=ft.Icon(icon, size=17, color=UI["primary_deep"]),
                width=38, height=38, border_radius=19, bgcolor=UI["primary_soft"],
                border=ft.border.all(1, a(UI["primary"], 0.14)),
                alignment=ft.alignment.center, tooltip=tip,
                shadow=ft.BoxShadow(blur_radius=9, color=a(UI["primary"], 0.16),
                                    offset=ft.Offset(0, 3)),
                on_click=lambda e, _k=k: dock_click(_k), ink=True,
            ))
        return ft.Container(
            content=ft.Row(circles, spacing=14, alignment=ft.MainAxisAlignment.CENTER),
            left=0, top=BODY_H - P_DOCK_H, width=BODY_W, height=P_DOCK_H,
            bgcolor=a(UI["card"], 0.86),
            border=ft.border.only(top=ft.border.BorderSide(1, a(UI["shadow"], 0.06))),
        )

    def build_portrait_body():
        """竖屏纵向布局：横排导航 + 全宽面板 + 底部圆钮（吉祥物收起）。"""
        return ft.Stack([
            build_glow(),
            build_portrait_nav(),
            make_panel(),
            build_portrait_dock(),
            speech_host,
        ], width=BODY_W, height=BODY_H)

    def static_pet_icon():
        """右下角静态吉祥物：圆形头像徽章，Stack 顶层一次性构建，不可拖动。

        注意：无桌宠/无素材时必须返回 0 尺寸且 ignore_interactions=True 的空壳。
        否则这个控件会铺满整个 Stack 并盖在最上层，吞掉导航、圆钮、面板的全部点击。
        """
        if not state.mascot or state.mascot_hidden:
            return ft.Container(width=0, height=0, ignore_interactions=True)
        _src = mascot_path(state.mascot)
        if not _src:
            return ft.Container(width=0, height=0, ignore_interactions=True)
        _size = 72
        return ft.Container(
            content=ft.Image(src=str(_src), width=_size - 8, height=_size - 8,
                             fit=ft.ImageFit.CONTAIN),
            left=BODY_W - _size - 58, top=BODY_H - _size - 30,
            width=_size, height=_size,
            border_radius=_size // 2,
            bgcolor=UI["card"],
            border=ft.border.all(2, a(UI["primary"], 0.22)),
            shadow=ft.BoxShadow(blur_radius=14, spread_radius=-1,
                                color=a(UI["shadow"], 0.22), offset=ft.Offset(0, 3)),
            alignment=ft.alignment.center,
            ignore_interactions=True,  # 纯展示徽章，不遮挡下层列表点击
        )

    def build_body():
        if PORTRAIT:
            return build_portrait_body()
        return ft.Stack([
            build_glow(),
            build_sidebar(),
            make_panel(),
            build_dock(),
            make_mascot_menu(),
            speech_host,
            static_pet_icon(),
        ], width=BODY_W, height=BODY_H)

    def rebuild_all():
        if state.pet_mode:
            strip_host.width, strip_host.height = 0, 0
            strip_host.content = None
            body_host.width, body_host.height = pet["w"], pet["h"]
            body_host.controls.clear()
            body_host.controls.append(build_pet_view())
            return
        strip_host.width, strip_host.height = WIN_W, STRIP_H
        strip_host.content = build_strip()
        body_host.width, body_host.height = BODY_W, BODY_H
        body_host.controls.clear()
        body_host.controls.append(build_body())
        render_panel()

    col = ft.Column([strip_host, body_host], spacing=0, width=WIN_W, height=WIN_H)
    # 轻提示挂在 root 的 Stack 上（只挂一次，避免重建时被反复换父节点）
    # confirm_host 走 page.overlay，才能盖在 sheet 之上（它常从抽屉内部触发）
    root_stack = ft.Stack([col, toast_host], width=WIN_W, height=WIN_H)
    root = ft.Container(
        content=root_stack,
        width=WIN_W, height=WIN_H,
        bgcolor=UI["bg"],
        # 渐变只在浅灰之间过渡：黑白主题下不再出现纯白尖角（竖屏贴边时的“白边”）
        gradient=ft.LinearGradient(
            begin=ft.alignment.top_left, end=ft.alignment.bottom_right,
            colors=[UI["bg"], UI["bg2"], UI["primary_soft"]],
        ),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
    )
    visual_hosts["root"] = root

    def apply_geometry():
        """把 fit() 之后的新尺寸套到常驻控件上（窗口变化时用）。"""
        root.width, root.height = WIN_W, WIN_H
        root_stack.width, root_stack.height = WIN_W, WIN_H
        col.width, col.height = WIN_W, WIN_H
        backdrop.width, backdrop.height = WIN_W, WIN_H
        confirm_host.width, confirm_host.height = WIN_W, WIN_H
        close_choice_host.width, close_choice_host.height = WIN_W, WIN_H
        try:
            apply_sheet_geom()
        except Exception:
            sheet.left, sheet.top = 0, SHEET_TOP
            sheet.width, sheet.height = SHEET_W, SHEET_H
        toast_host.top = WIN_H - 62
        toast_host.width = WIN_W
        sheet_hdr.width = SHEET_INNER_W
        sheet_body.width = SHEET_INNER_W
        # 弹窗居中适配全屏
        try:
            if _is_fullscreen():
                close_choice_host.left = (WIN_W - 320) // 2
                close_choice_host.top = (WIN_H - 380) // 2
                close_choice_host.width = 320
                close_choice_host.height = 380
                close_choice_host.alignment = ft.alignment.center
            else:
                close_choice_host.left = 0
                close_choice_host.top = 0
                close_choice_host.width = WIN_W
                close_choice_host.height = WIN_H
                close_choice_host.alignment = ft.alignment.center
        except Exception:
            pass
        f_title.width = SHEET_INNER_W
        for r in (type_row, prio_row, period_row, count_row):
            r.width = SHEET_INNER_W
        rebuild_all()

    file_picker = ft.FilePicker(on_result=on_file_pick)
    page.overlay.append(backdrop)
    page.overlay.append(sheet)
    page.overlay.append(confirm_host)   # 确认弹窗盖在抽屉之上
    page.overlay.append(close_choice_host)  # 红灯关闭选择弹窗，盖在最上层
    page.overlay.append(file_picker)

    page.add(root)
    # 常驻控件此时才存在，再同步一次主题底色，避免沿用启动时的旧粉色渐变
    apply_theme()
    rebuild_all()

    # 首帧构建完成：通知开屏动画淡出；同时预热击杀反馈常驻进程
    _splash_ready()
    try:
        import threading as _threading
        _threading.Thread(target=_start_killfeed_daemon, daemon=True).start()
    except Exception:
        pass
    start_tray()

    # 关窗即驻留：拦截原生 X / Alt+F4 的 CLOSE 事件，改成收进托盘。
    # 真正退出只走托盘菜单的「退出」或桌宠接管（它们会先解除 prevent_close）。
    try:
        page.window.prevent_close = True
        page.window.on_event = _on_window_event
    except Exception as e:
        print(f"[轻记] 关闭拦截未生效: {e}")

    async def _pet_boot():
        await asyncio.sleep(0.8)
        if state.pet_mode:
            try:
                page.window.always_on_top = True
                page.window.width = pet["w"] if not pet["open"] else pet["ow"]
                page.window.height = pet["h"] if not pet["open"] else pet["oh"]
                safe_update()
                await asyncio.sleep(0.35)
            except Exception:
                pass
            pet_restore_pos()
            safe_update()

    page.run_task(_pet_boot)

    async def _apply_size_later():
        await asyncio.sleep(1.2)
        if PORTRAIT:   # 竖屏模式由 _portrait_boot 接管尺寸，别改回横屏
            return
        apply_ui_size()

    page.run_task(_apply_size_later)

    def _win_metrics():
        """真实窗口的客户区像素尺寸与 DPI 缩放（不走 Flet，避免单位歧义）。"""
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(None, page.title)
            if not hwnd:
                return None
            r = wt.RECT()
            if not u.GetClientRect(hwnd, ctypes.byref(r)):
                return None
            w, h = r.right - r.left, r.bottom - r.top
            try:
                dpi = u.GetDpiForWindow(hwnd) or 96
            except Exception:
                dpi = 96
            return w, h, max(1.0, dpi / 96.0)
        except Exception:
            return None

    # ============================================================
    # 竖屏贴边模式：Win32 直接移窗 + 全局鼠标轮询（与 Flet 布局解耦）
    # ============================================================
    def _set_win_pos(x, y):
        """用 Win32 移动窗口左上角（物理像素；不动尺寸，避免触发 resize）。"""
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(None, page.title)
            if not hwnd:
                return False
            # SWP_NOSIZE|SWP_NOZORDER|SWP_NOACTIVATE：不改尺寸、不改层级、不抢焦点
            u.SetWindowPos(hwnd, 0, int(x), int(y), 0, 0, 0x0001 | 0x0004 | 0x0010)
            return True
        except Exception:
            return False

    def _cursor_pos():
        try:
            import ctypes
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y
        except Exception:
            return None, None

    def _edge_slide(show, anim=True):
        """滑入/收起到屏幕左缘。show=True 完全显示，False 只露 P_PEEK 一条边。"""
        sw, _sh = _screen_size()
        # 用实测客户区物理宽度定位，避免 Flet width 单位歧义造成“收起后仍露大白边/盖不住”
        wpx = int(WIN_W)
        try:
            m = _win_metrics()
            if m and m[0] > 120:
                wpx = int(m[0])          # 实测物理客户区宽度最准
        except Exception:
            pass
        hidden_x = -(wpx - P_PEEK)      # 收起：仅露一条边在屏幕左缘
        show_x = 0
        target = show_x if show else hidden_x
        if anim:
            # 分几步移动，做出顺滑滑入效果（不阻塞主循环）
            cur_x = target + (hidden_x - show_x if show else show_x - hidden_x)
            steps = 6
            for i in range(1, steps + 1):
                x = int(cur_x + (target - cur_x) * i / steps)
                _set_win_pos(x, 0)
                import time as _t
                _t.sleep(0.018)
        else:
            _set_win_pos(target, 0)
        edge["shown"] = bool(show)
        edge["last_out"] = 0.0

    def _start_edge_watch():
        """启动贴边轮询线程（判重，避免竖屏切换时重复启动造成抖动）。"""
        import threading
        t = edge.get("thread")
        if t is not None and t.is_alive():
            return
        edge["watch"] = True
        t = threading.Thread(target=_edge_tick, daemon=True)
        edge["thread"] = t
        t.start()

    def _edge_tick():
        """后台轮询：鼠标靠近左缘触发带→滑出；离开窗口一段时间→自动收起。"""
        import time as _t
        while edge["watch"]:
            try:
                mx, my = _cursor_pos()
                if mx is None:
                    _t.sleep(0.06)
                    continue
                if not edge["shown"]:
                    # 收起态：鼠标进入左缘触发带（x 很小且 y 在窗口纵向范围内）→滑出
                    if 0 <= mx <= P_WAKE and 0 <= my <= max(P_WAKE_Y, _screen_size()[1] - 40):
                        _edge_slide(True)
                else:
                    # 展开态：鼠标离开窗口区域后延时收起（给交互留出时间）
                    # 鼠标是物理像素，直接用实测客户区物理宽高，最准且不受 DPI 单位歧义影响
                    try:
                        _m = _win_metrics()
                        if not _m:
                            continue
                        _pw, _ph = int(_m[0]), int(_m[1])
                    except Exception:
                        continue
                    inside = (0 <= mx <= _pw and 0 <= my <= _ph)
                    if inside:
                        edge["last_out"] = 0.0
                    else:
                        now = _t.time()
                        if not edge["last_out"]:
                            edge["last_out"] = now
                        elif now - edge["last_out"] > 1.6:
                            _edge_slide(False)
                            edge["last_out"] = 0.0
            except Exception:
                pass
            _t.sleep(0.07)

    def _set_portrait(on):
        """切换竖屏贴边模式（设置页开关调用）。on=True 竖屏，False 横屏。"""
        global PORTRAIT
        on = bool(on)
        if on == PORTRAIT:
            return
        try:
            if on:
                PORTRAIT = True
                state.portrait = True
                sw, sh = _screen_size()
                fit(360, max(560, sh - 40))
                # 先把窗口设成竖屏尺寸并落到左侧，再重排布局
                try:
                    page.window.width = int(WIN_W)
                    page.window.height = int(WIN_H)
                    page.window.always_on_top = True
                except Exception:
                    pass
                safe_update()
                apply_geometry()
                import time as _t
                _t.sleep(0.15)
                edge["shown"] = True
                _edge_slide(False, anim=False)   # 默认隐藏，只露一条边
                _start_edge_watch()
                show_toast("竖屏贴边已开启 · 鼠标移到左边唤出")
            else:
                state.portrait = False
                edge["watch"] = False            # 先停轮询，避免收起/展开干扰
                edge["shown"] = True
                import time as _t
                _t.sleep(0.25)                   # 等正在跑的轮询线程彻底退出，防止它再把窗移回左缘
                PORTRAIT = False
                try:
                    page.window.always_on_top = bool(pinned["v"])
                except Exception:
                    pass
                base = {"s": (560, 330), "m": (620, 360), "l": (720, 420)}
                w, h = base.get(state.ui_size, (620, 360))
                try:
                    page.window.width = int(w)
                    page.window.height = int(h)
                except Exception:
                    pass
                fit(w, h)
                apply_geometry()
                safe_update()
                # 回到屏幕居中偏上的正常位置。注意坐标是物理像素，
                # 而 w/h 是逻辑像素，必须先乘 DPI，否则高 DPI 屏上位置偏右下。
                sw, sh = _screen_size()
                dpr = 1.0
                _m = _win_metrics()
                if _m:
                    dpr = _m[2]
                _t.sleep(0.12)   # 等 Flet 的窗口尺寸变更生效后再定位
                pw, ph = int(w * dpr), int(h * dpr)
                _set_win_pos(max(0, (sw - pw) // 2), max(0, (sh - ph) // 3))
                show_toast("已切回横屏窗口")
            state.save()
        except Exception as ex:
            print(f"[轻记] 切换竖屏模式失败: {ex}")
            show_toast("切换显示模式失败")

    async def _portrait_boot():
        """启动时若上次是竖屏模式，恢复贴边状态。"""
        await asyncio.sleep(2.2)   # 等主窗口几何校准完成后再接管位置
        if not PORTRAIT:
            return
        try:
            sw, sh = _screen_size()
            fit(360, max(560, sh - 40))
            try:
                page.window.width = int(WIN_W)
                page.window.height = int(WIN_H)
                page.window.always_on_top = True
            except Exception:
                pass
            safe_update()
            edge["shown"] = True
            _edge_slide(False, anim=False)
            _start_edge_watch()
        except Exception as ex:
            print(f"[轻记] 竖屏模式恢复失败: {ex}")

    page.run_task(_portrait_boot)

    async def _calibrate():
        """按真实窗口校准：先把窗口调成 620×360 逻辑像素，再按视口重排。

        Flet 的 page.window.width 与 page.width 在不同环境里单位不一致
        （物理像素 / 逻辑像素），所以这里直接量 Win32 客户区。
        """
        m = None
        for _ in range(40):
            await asyncio.sleep(0.1)
            m = _win_metrics()
            if m and m[0] > 120:
                break
        if m:
            wpx, hpx, dpr = m
            if abs(wpx - WIN_W) <= 2:
                # 说明这个环境里 Flet 的窗口尺寸就是物理像素
                try:
                    page.window.width = int(round(WIN_W * dpr))
                    page.window.height = int(round(WIN_H * dpr))
                    safe_update()
                except Exception as e:
                    print(f"校准窗口失败: {e}")
                await asyncio.sleep(0.4)
                m = _win_metrics() or m
        if m:
            fit(int(round(m[0] / m[2])), int(round(m[1] / m[2])))
        else:
            fit(int(page.width or WIN_W), int(page.height or WIN_H))
        apply_geometry()

    page.run_task(_calibrate)

    async def _on_resize(e=None):
        await asyncio.sleep(0.18)      # 拖拽时会连续触发，等停下来再重排
        if PORTRAIT:                   # 竖屏尺寸固定，不跟随窗口 resize 重排
            return
        m = _win_metrics()
        if m and m[0] > 120 and m[1] > 80:
            lw, lh = int(round(m[0] / m[2])), int(round(m[1] / m[2]))
            if lw == WIN_W and lh == WIN_H:
                return
            fit(lw, lh)
            apply_geometry()

    page.on_resize = _on_resize

    async def _restore_mirror():
        if file_existed:
            return
        try:
            raw = await page.client_storage.get_async(MIRROR_KEY)
        except Exception:
            return
        if not raw:
            return
        try:
            state.from_dict(json.loads(raw))
        except Exception:
            return
        state.save()
        render_panel()

    page.run_task(_restore_mirror)

    async def _first_run():
        await asyncio.sleep(0.9)
        if not state.onboarded:
            try:
                open_sheet("新手引导", build_onboarding)
            except Exception as e:
                print(f"新手引导失败: {e}")

    # 这两个 run_task 原先被误缩进到 load_pet_config 的 return 之后，
    # 成为永远不可达的死代码，导致新手引导与桌宠自动启动从未真正运行。
    async def _net_boot_check():
        """启动时绝不主动断网；只清理上次遗留的断网状态。"""
        await asyncio.sleep(1.6)
        if netctl is None or not netctl.is_disconnected():
            return
        if netctl.is_admin():
            _auto_restore("启动恢复")
        else:
            show_toast("轻记启动时不会断网；上次遗留的断网状态可在专注页恢复")

    page.run_task(_first_run)
    page.run_task(_auto_launch_pet)
    page.run_task(_net_boot_check)

_splash_done_sig = _app_dir() / ".qingji_data" / "splash_done"
_splash_launched = False


def _pet_state_path():
    """读取桌宠 state 文件路径（与桌宠实际写入位置一致）。

    桌宠主实现 nailong_pet.py 写的是 LOCALAPPDATA/奶龙桌宠.json，
    旧兜底 pet_app.py 写的是 LOCALAPPDATA/轻记桌宠.json。
    这里按存在性与修改时间挑选真实在用的那份。
    """
    candidates = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "奶龙桌宠.json")
        candidates.append(Path(local) / "轻记桌宠.json")
    best, best_mt = None, -1.0
    for p in candidates:
        try:
            if p.exists():
                mt = p.stat().st_mtime
                if mt > best_mt:
                    best, best_mt = p, mt
        except Exception:
            continue
    return best


def load_pet_config():
    """读取桌宠状态文件，返回 dict；不存在则返回空 dict。"""
    p = _pet_state_path()
    if p is None or not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _pet_already_running():
    """桌宠是否已在运行（避免主程序每次启动都多拉起一个）。

    优先查桌宠进程持有的命名互斥体；旧实现用窗口标题猜，而桌宠窗口是
    overrideredirect 且从未 set title，导致每次启动都误判为没在跑。
    """
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenMutexW.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_wchar_p]
        k.OpenMutexW.restype = ctypes.c_void_p
        h = k.OpenMutexW(0x100000, False, "Local\\QingJiPetSingleInstance")
        if h:
            k.CloseHandle(h)
            return True
    except Exception:
        pass
    # 兜底：窗口标题里带「桌宠」也算在跑（兼容旧版本桌宠没有互斥体的情况）
    try:
        import ctypes
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
        def _cb(hwnd, _l):
            n = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
            if n <= 0:
                return True
            buf = ctypes.create_unicode_buffer(n + 1)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, n + 1)
            if "桌宠" in buf.value:
                found.append(buf.value)
            return True

        ctypes.windll.user32.EnumWindows(_cb, None)
        return bool(found)
    except Exception:
        return False


async def _auto_launch_pet():
    """首次启动时自动拉起桌宠，让用户第一眼就看到小轻。"""
    await asyncio.sleep(1.2)
    try:
        pet_cfg = load_pet_config()
        auto_launch = bool(pet_cfg.get("auto_launch_pet", True))
        if not auto_launch:
            return
        if _pet_already_running():
            return
        import subprocess
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--pet"]
        else:
            pyw = Path(sys.executable).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else Path(sys.executable))
            nailong_path = Path(__file__).resolve().parent / "nailong_pet.py"
            if nailong_path.exists():
                cmd = [runner, str(nailong_path)]
            else:
                cmd = [runner, str(Path(__file__).resolve().parent / "pet_app.py")]
        base = (Path(sys.executable).parent if getattr(sys, "frozen", False)
                else Path(__file__).resolve().parent.parent)
        # 桌宠进程脱离主进程树，关主程序时不被连带杀掉。
        # exe 已是 GUI 子系统（console=False），不会再弹黑框，只用 DETACHED。
        flags = getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(cmd, cwd=str(base), close_fds=True, creationflags=flags)
    except Exception as e:
        print(f"自动启动桌宠失败: {e}")
# ==================== UI BLOCK END ====================


def _get_app():
    """不同 flet 版本里 app 的落点不一样：
    0.24 -> flet_runtime.app / 1.x -> flet.app；打包后 flet 可能是 1.x 外壳。"""
    for mod_name in ("flet", "flet_runtime"):
        mod = sys.modules.get(mod_name)
        app = getattr(mod, "app", None) if mod else None
        if callable(app):
            return app
    try:
        from flet import app as flet_app  # type: ignore
        return flet_app
    except Exception:
        pass
    try:
        from flet_runtime import app as runtime_app  # type: ignore
        return runtime_app
    except Exception:
        pass
    raise RuntimeError("找不到 flet 的 app 入口（flet 版本不匹配）")


if __name__ == "__main__":
    try:
        logging.info("轻记启动，数据目录: %s，日志: %s", DATA_DIR, _CRASH_LOG)
        _get_app()(target=main)
    except Exception:
        logging.exception("启动失败")
        # 窗口模式下至少弹一个对话框，别让用户以为「点了没反应」
        try:
            import tkinter.messagebox as mb
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            mb.showerror("轻记启动失败", traceback.format_exc()[-1500:])
        except Exception:
            pass
        raise
