# -*- coding: utf-8 -*-
"""轻记 · 桌面整理模式（DeskBox 启发的 Python 实现）

独立运行：python src/desk_mode.py
也可由轻记主程序从「设置 → 桌面整理」拉起。

"轻量复刻" DeskBox 的核心子集（Windows 原生 + tkinter/PIL，无需 C#/WebView）：
  1. 桌面格子：把真实文件夹映射成桌面上的半透明卡片，显示文件图标，
     单击选中、双击打开、右键菜单、拖动移动、折叠成胶囊。
  2. 自动整理：扫描桌面散落文件，按扩展名规则分流到对应格子文件夹
     （先复制后校验，不自动删源——沿用 DeskBox 的稳妥策略）。
  3. 待办组件：只读展示轻记的今日/逾期待办（缝合点）。
  4. 胶囊模式：格子单独收起为胶囊，点一下展开。
  5. 系统托盘 + 全局热键（F7 显示/隐藏、Ctrl+Alt+S 整理）。
  6. 基础多屏记忆：按当前分辨率拓扑记住格子位置（不是硬件 ID 级记忆）。

v3.6 补齐 DeskBox 精髓：
  · Explorer 文件直接拖进格子（WM_DROPFILES，纯 ctypes）
  · Win11 原生圆角（DWM）+ 宫格 / 列表双视图
  · 整理前规则预览确认，整理历史可撤销（托盘「撤销上次整理」）
  · Glance 日期卡片（日期 / 星期 / 节日倒计时，可拖动）

明确未复刻：全局搜索、剪贴板历史、天气/音乐组件、Widget Studio、
QuickJS 沙盒、MCP 桥接、标签分组、原生 QuickLook、Everything 对接、云备份等。

配色走 Win11 Fluent（复用 fluent_theme.py 的设计令牌，找不到则内置兜底），
解决“主界面美工不好”的诉求：1px 描边 + Mica 浅底 + 圆角 + 克制的强调色。

数据落在轻记同目录 .qingji_data/desk_mode_config.json，不动主数据。
"""
import ctypes
import ctypes.wintypes
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import weakref
import zipfile
from dataclasses import dataclass, field, asdict
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog

from PIL import Image, ImageDraw, ImageFont

# Fluent 设计令牌（DeepSeek 已做的文件）；找不到就用兜底，保证单文件也能跑
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import fluent_theme as F
except Exception:
    F = None

APP_NAME = "轻记 · 桌面整理"
CFG_NAME = "desk_mode_config.json"


def _tok(name, fallback):
    return getattr(F, name, fallback) if F else fallback


# ---------------------------------------------------------------- 配色（Fluent）
ACCENT = _tok("ACCENT", "#005FB8")
# fluent_theme 的 ACCENT_SOFT 是 Flet 用的 #AARRGGBB，tkinter 不认；
# 这里单独给 Tk 一份不透明浅色。
ACCENT_SOFT = "#E7F0FA"
CARD = _tok("CARD", "#F7F8FA")
CARD_SOLID = _tok("CARD_SOLID", "#FFFFFF")
TEXT = _tok("TEXT", "#1A1A1A")
TEXT_SUB = _tok("TEXT_SUB", "#5C5C5C")
TEXT_FAINT = _tok("TEXT_FAINT", "#8A8A8A")
STROKE = _tok("STROKE_CARD", "#0F000000")
RADIUS = _tok("RADIUS_CARD", 8)


# ---------------------------------------------------------------- 路径
def app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir():
    """与轻记一致：便携目录优先，其次 LOCALAPPDATA。"""
    local = app_dir() / ".qingji_data"
    try:
        local.mkdir(parents=True, exist_ok=True)
        return local
    except Exception:
        pass
    env = os.environ.get("LOCALAPPDATA")
    if env:
        # 与 main.py._pick_data_dir() 的只读目录兜底保持一致
        p = Path(env) / "轻记" / "data"
        p.mkdir(parents=True, exist_ok=True)
        return p
    return local


CFG_PATH = data_dir() / CFG_NAME
QINGJI_DATA = data_dir() / "qingji_data.json"


def desktop_dirs():
    """当前用户桌面 + 公共桌面 + OneDrive/注册表重定向桌面。"""
    out = []
    env = os.environ.get("USERPROFILE")
    if env:
        out.append(Path(env) / "Desktop")
    pub = os.environ.get("PUBLIC")
    if pub:
        out.append(Path(pub) / "Desktop")
    if env:
        out.append(Path(env) / "OneDrive" / "Desktop")
    # 注册表里的真实桌面路径（有人把桌面重定向到 D 盘）
    try:
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            v, _ = winreg.QueryValueEx(k, "Desktop")
            out.append(Path(os.path.expandvars(str(v))))
    except Exception:
        pass
    seen, res = set(), []
    for p in out:
        k = str(p).lower()
        if k not in seen and p.exists():
            seen.add(k)
            res.append(p)
    return res


# ---------------------------------------------------------------- 文件分类规则
# 顺序即优先级；一个文件只落到第一个命中的分类
CATEGORIES = [
    ("图片",   {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg", ".ico", ".tif", ".tiff"}, "#4FB98A"),
    ("文档",   {".doc", ".docx", ".pdf", ".txt", ".md", ".rtf", ".wps", ".xls", ".xlsx", ".ppt", ".pptx", ".csv"}, "#6E9DD1"),
    ("视频",   {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"}, "#D9869F"),
    ("音乐",   {".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".wma"}, "#9884C7"),
    ("压缩包", {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"}, "#D59A5C"),
    ("程序",   {".exe", ".msi", ".bat", ".cmd", ".ps1", ".appx", ".msix", ".lnk"}, "#4AAFA6"),
    ("代码",   {".py", ".js", ".ts", ".html", ".css", ".java", ".cpp", ".c", ".go", ".rs",
                ".json", ".toml", ".yaml", ".yml", ".sql", ".sh", ".ipynb"}, "#34B892"),
    ("其它",   set(), "#93A2AB"),
]

# 旧配置文件可能用中文 display name 作为类别；改名后仍按 category 字段分流。
def safe_name(name, used=()):
    """把用户输入变成安全且唯一的格子名。"""
    s = str(name or "").strip().replace("\\", "_").replace("/", "_")
    s = s.replace(":", "_").replace("*", "_").replace("?", "_")
    s = s.replace('"', "_").replace("<", "_").replace(">", "_").replace("|", "_")
    s = s[:24] or "新格子"
    base, i = s, 2
    while s in used:
        s = f"{base}{i}"
        i += 1
    return s


def screen_key():
    """简单拓扑 key：主屏分辨率。硬件 ID 级记忆不在 Python 轻量版范围内。"""
    try:
        u = ctypes.windll.user32
        return f"{u.GetSystemMetrics(0)}x{u.GetSystemMetrics(1)}"
    except Exception:
        return "unknown"


def unique_path(dst):
    """避免导入/整理时静默覆盖同名文件。"""
    p = Path(dst)
    if not p.exists():
        return p
    stem, suff, i = p.stem, p.suffix, 2
    while True:
        q = p.with_name(f"{stem} ({i}){suff}")
        if not q.exists():
            return q
        i += 1


# ----------------------------------------------- 拖放接收 / Win11 圆角
WM_DROPFILES = 0x0233
GWLP_WNDPROC = -4
_LRESULT = ctypes.c_ssize_t
_WNDPROC = ctypes.WINFUNCTYPE(_LRESULT, ctypes.c_void_p, ctypes.c_uint,
                              ctypes.c_size_t, ctypes.c_ssize_t)
_DROP_HOOKS = {}   # hwnd -> (old_proc, callback, fence_weakref)


def _set_win32_signatures():
    user32 = ctypes.windll.user32
    shell32 = ctypes.windll.shell32
    try:
        user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.GetWindowLongPtrW.restype = ctypes.c_void_p
        user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                           ctypes.c_uint, ctypes.c_size_t,
                                           ctypes.c_ssize_t]
        user32.CallWindowProcW.restype = _LRESULT
    except Exception:
        pass
    try:
        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint,
                                           ctypes.c_wchar_p, ctypes.c_uint]
        shell32.DragQueryFileW.restype = ctypes.c_uint
        shell32.DragFinish.argtypes = [ctypes.c_void_p]
        shell32.DragAcceptFiles.argtypes = [ctypes.c_void_p, ctypes.c_int]
    except Exception:
        pass


_set_win32_signatures()


def round_win(win):
    """Win11 原生圆角（DWM）；Win10 上静默忽略。"""
    try:
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(win.winfo_id()), 33, ctypes.byref(pref), 4)
    except Exception:
        pass


def _handle_drop(app, fence, paths):
    """Explorer 拖入的文件进格子文件夹；按设置复制或移动，历史可撤销。"""
    move = getattr(app.cfg, "drop_action", "copy") == "move"
    dst_dir = Path(fence.folder)
    dst_dir.mkdir(parents=True, exist_ok=True)
    ops, fails = [], 0
    for s in paths:
        src = Path(s)
        if not src.exists():
            fails += 1
            continue
        dst = unique_path(dst_dir / src.name)
        try:
            if move:
                shutil.move(str(src), str(dst))
            elif src.is_dir():
                shutil.copytree(str(src), str(dst))
            else:
                shutil.copy2(str(src), str(dst))
                if dst.stat().st_size != src.stat().st_size:
                    dst.unlink(missing_ok=True)
                    fails += 1
                    continue
            ops.append({"src": str(src), "dst": str(dst), "moved": move})
        except Exception:
            fails += 1
    if ops:
        app.cfg.history.insert(0, {"time": time.strftime("%Y-%m-%d %H:%M:%S"),
                                   "ops": ops})
        del app.cfg.history[5:]
        app.cfg.last_report = (f"拖入 {len(ops)} 项 → {fence.name}"
                               + (f"，失败 {fails} 项" if fails else ""))
        app.cfg.save()
    try:
        fence.refresh()
    except Exception:
        pass


def _make_drop_proc(app, fence_ref):
    def proc(hwnd, msg, wparam, lparam):
        entry = _DROP_HOOKS.get(hwnd)
        old = entry[0] if entry else None
        if msg == WM_DROPFILES:
            files = []
            try:
                hdrop = wparam
                shell32 = ctypes.windll.shell32
                n = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                buf = ctypes.create_unicode_buffer(2048)
                for i in range(n):
                    shell32.DragQueryFileW(hdrop, i, buf, 2048)
                    files.append(buf.value)
                shell32.DragFinish(hdrop)
            except Exception:
                pass
            f = fence_ref() if files else None
            if f is not None:
                try:
                    app.root.after(0, lambda fs=list(files): _handle_drop(app, f, fs))
                except Exception:
                    pass
            return 0
        if old is None:
            return 0
        return ctypes.windll.user32.CallWindowProcW(old, hwnd, msg, wparam, lparam)
    return _WNDPROC(proc)


def category_of(path):
    ext = Path(path).suffix.lower()
    for name, exts, _color in CATEGORIES:
        if ext in exts:
            return name
    return "其它"


def category_color(name):
    for n, _e, c in CATEGORIES:
        if n == name:
            return c
    return "#93A2AB"


# ---------------------------------------------------------------- 配置模型
@dataclass
class Fence:
    name: str
    folder: str
    x: int = 60
    y: int = 80
    w: int = 280
    h: int = 260
    collapsed: bool = False
    color: str = "#6E9DD1"
    show: bool = True
    # category 不随显示名变化，重命名后自动整理仍能正确分流
    category: str = ""
    # 收起时保存展开高度，避免展开后变成 44px
    full_h: int = 0
    # 文件展示方式：list（列表）/ grid（宫格，DeskBox 风格）
    view: str = "list"


@dataclass
class Config:
    fences: list = field(default_factory=lambda: Config.default_fences())
    # 显示器拓扑 -> 各 fence 位置（key: "1920x1080"）
    screens: dict = field(default_factory=dict)
    topmost: bool = True
    opacity: float = 0.94
    show_todo: bool = True
    auto_organize_new: bool = False
    last_organize: str = ""
    last_report: str = ""
    sort_by: str = "name"  # name / time / type
    # 拖入文件模式：copy（先复制不删源，DeskBox 稳妥策略）/ move
    drop_action: str = "copy"
    show_glance: bool = True
    glance_pos: list = field(default_factory=lambda: [24, 90])
    # 整理/拖入历史（最多 5 条），供撤销
    history: list = field(default_factory=list)

    @staticmethod
    def load():
        cfg = Config()
        try:
            d = json.loads(CFG_PATH.read_text(encoding="utf-8"))
            cfg.fences = [Fence(**x) for x in d.get("fences", []) if isinstance(x, dict)]
            cfg.screens = d.get("screens", {})
            for k in ("topmost", "show_todo", "auto_organize_new"):
                setattr(cfg, k, bool(d.get(k, getattr(cfg, k))))
            cfg.opacity = float(d.get("opacity", cfg.opacity))
            cfg.last_organize = str(d.get("last_organize", ""))
            cfg.last_report = str(d.get("last_report", ""))
            cfg.sort_by = d.get("sort_by", "name") if d.get("sort_by") in (
                "name", "time", "type") else "name"
            cfg.drop_action = (d.get("drop_action", "copy")
                               if d.get("drop_action") in ("copy", "move") else "copy")
            cfg.show_glance = bool(d.get("show_glance", True))
            gp = d.get("glance_pos")
            if isinstance(gp, list) and len(gp) >= 2:
                try:
                    cfg.glance_pos = [int(gp[0]), int(gp[1])]
                except Exception:
                    pass
            cfg.history = [h for h in (d.get("history") or [])
                           if isinstance(h, dict) and isinstance(h.get("ops"), list)][:5]
        except Exception:
            pass
        if not cfg.fences:
            cfg.fences = Config.default_fences()
        for f in cfg.fences:
            if not getattr(f, "category", ""):
                f.category = f.name
            if not getattr(f, "full_h", 0):
                f.full_h = f.h or 260
        return cfg

    def save(self):
        try:
            CFG_PATH.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(asdict(self), ensure_ascii=False, indent=2)
            tmp = CFG_PATH.with_name(CFG_PATH.name + ".tmp")
            tmp.write_text(payload, encoding="utf-8")
            # 原子替换 + 一份备份，避免半写配置
            if CFG_PATH.exists():
                try:
                    shutil.copy2(CFG_PATH, CFG_PATH.with_name(CFG_PATH.name + ".bak"))
                except Exception:
                    pass
            os.replace(tmp, CFG_PATH)
        except Exception as e:
            print("[desk] 保存配置失败", e)

    @staticmethod
    def default_fences():
        root = app_dir() / "桌面格子"
        groups = {}
        for name, exts, color in CATEGORIES:
            folder = root / name
            folder.mkdir(parents=True, exist_ok=True)
            groups[name] = Fence(name=name, folder=str(folder), color=color,
                                 category=name, full_h=260)
        # 默认布局：两列
        out = []
        for i, f in enumerate(groups.values()):
            f.x = 40 + (i % 2) * 300
            f.y = 60 + (i // 2) * 280
            out.append(f)
        return out


# ---------------------------------------------------------------- 轻记数据读取（缝合点）
def load_qingji_items():
    """读轻记待办；只用只读方式，不写主数据，避免与主程序内存态冲突。"""
    path = QINGJI_DATA
    if not path.exists():
        return []
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    today = _dt.date.today()
    items = []
    for x in (d.get("items") or []):
        if not isinstance(x, dict) or x.get("done"):
            continue
        raw = str(x.get("remindAt") or x.get("dueAt") or x.get("deadline") or "")
        day = None
        if raw:
            try:
                day = _dt.datetime.strptime(raw[:10], "%Y-%m-%d").date()
            except Exception:
                day = None
        # 今日、逾期、无日期的待办都展示；纯未来任务不占桌面组件
        if day is not None and day > today:
            continue
        items.append(x)
    imp_order = {"q1": 0, "q2": 1, "q3": 2, "q4": 3}
    def key(x):
        return (not bool(x.get("pinned", False)),
                imp_order.get(quadrant_of(x), 9),
                -int(x.get("createdAt", 0) or 0))
    items.sort(key=key)
    return items


def quadrant_of(x):
    imp, urg = bool(x.get("important", True)), bool(x.get("urgent", False))
    return {(True, True): "q1", (True, False): "q2",
            (False, True): "q3", (False, False): "q4"}.get((imp, urg), "q2")


QUAD_COLORS = {"q1": "#D86A63", "q2": "#005FB8", "q3": "#D59A5C", "q4": "#93A2AB"}


# ---------------------------------------------------------------- 图标
_ICON_CACHE = {}


def file_icon(path, size=28):
    """用 PIL 画一个扩展名色块图标（纯 Python，无 pywin32 依赖）。"""
    p = Path(str(path))
    ext = p.suffix.lower().lstrip(":").lstrip(".")[:4].upper()
    key = (ext, size)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    cat = category_of(p) if not p.is_dir() else "文件夹"
    color = "#5B9FE8" if p.is_dir() else category_color(cat)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = max(3, size // 6)
    d.rounded_rectangle((1, 1, size - 2, size - 2), radius=r,
                        fill=color, outline="#0F000000", width=1)
    label = ext or ("DIR" if p.is_dir() else "·")
    try:
        font = ImageFont.truetype("arial.ttf", max(7, size // 3))
    except Exception:
        font = ImageFont.load_default()
    bb = d.textbbox((0, 0), label, font=font)
    d.text(((size - (bb[2] - bb[0])) / 2, (size - (bb[3] - bb[1])) / 2 - 1),
           label, fill="white", font=font)
    _ICON_CACHE[key] = img
    return img


def _tk_icon(img):
    from PIL import ImageTk
    return ImageTk.PhotoImage(img)


# ---------------------------------------------------------------- 自动整理
def recycle_path(path):
    """Windows 回收站删除；失败退回格子内 .回收 目录。"""
    p = Path(path)
    try:
        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [
                ("hwnd", ctypes.c_void_p),
                ("wFunc", ctypes.c_uint),
                ("pFrom", ctypes.c_wchar_p),
                ("pTo", ctypes.c_wchar_p),
                ("fFlags", ctypes.c_ushort),
                ("fAnyOperationsAborted", ctypes.c_int),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", ctypes.c_wchar_p),
            ]
        ctypes.windll.shell32.SHFileOperationW.argtypes = [ctypes.c_void_p]
        ctypes.windll.shell32.SHFileOperationW.restype = ctypes.c_int
        op = SHFILEOPSTRUCTW()
        op.hwnd = None
        op.wFunc = 3  # FO_DELETE
        op.pFrom = str(p) + "\0\0"
        op.pTo = None
        op.fFlags = 0x0040 | 0x0010 | 0x0004  # ALLOWUNDO | NOCONFIRMATION | SILENT
        ok = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0
        if ok and not op.fAnyOperationsAborted:
            return True
    except Exception:
        pass
    try:
        trash = p.parent / ".回收"
        trash.mkdir(exist_ok=True)
        shutil.move(str(p), str(unique_path(trash / p.name)))
        return True
    except Exception:
        return False


def _target_fence(cfg, category):
    for f in cfg.fences:
        if (getattr(f, "category", "") or f.name) == category:
            return f
    return None


def _copy_verified(src, dst, move=False):
    """先复制到唯一目标名，校验大小；move=True 才删源。"""
    src, dst = Path(src), Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst = unique_path(dst)
    shutil.copy2(str(src), str(dst))
    if dst.stat().st_size != src.stat().st_size:
        dst.unlink(missing_ok=True)
        return None, "校验失败"
    if move:
        try:
            src.unlink()
        except Exception as e:
            try:
                dst.unlink()
            except Exception:
                pass
            return None, f"已复制但无法删除源文件: {e}"
    return dst, "ok"


def _organize_one(cfg, p, move=False):
    cat = category_of(p)
    fence = _target_fence(cfg, cat)
    if fence is None:
        return False, f"无目标格子: {cat}"
    dst, msg = _copy_verified(p, Path(fence.folder) / p.name, move=move)
    if dst is None:
        return False, f"{msg}: {p.name}"
    return True, f"{'移动' if move else '复制'} {p.name} → {cat}"


def build_organize_plan(cfg, only_new=False):
    """扫描桌面散落文件，产出「源路径 → 目标格子」的整理计划（不执行）。"""
    plan = []
    since = None
    if only_new:
        try:
            since = _dt.datetime.strptime(
                cfg.last_organize, "%Y-%m-%d %H:%M:%S").timestamp()
        except Exception:
            since = None
    for root_dir in desktop_dirs():
        try:
            entries = list(root_dir.iterdir())
        except Exception:
            continue
        for p in entries:
            if p.is_dir() or p.name.startswith("."):
                continue
            if since is not None:
                try:
                    if p.stat().st_mtime <= since:
                        continue
                except Exception:
                    continue
            cat = category_of(p)
            fence = _target_fence(cfg, cat)
            if fence is None:
                continue
            plan.append({"src": str(p), "dst": str(Path(fence.folder) / p.name),
                         "cat": cat})
    return plan


def apply_organize_plan(cfg, plan, move=False):
    """执行整理计划：先复制后校验；记录历史，可撤销。"""
    report = {"scanned": len(plan), "moved": 0, "skipped": 0, "details": []}
    ops = []
    for item in plan:
        src = Path(item["src"])
        if not src.exists():
            report["skipped"] += 1
            continue
        dst = unique_path(item["dst"])
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(dst))
            if dst.stat().st_size != src.stat().st_size:
                dst.unlink(missing_ok=True)
                report["skipped"] += 1
                report["details"].append(f"校验失败: {src.name}")
                continue
            if move:
                try:
                    src.unlink()
                except Exception:
                    try:
                        dst.unlink()
                    except Exception:
                        pass
                    report["skipped"] += 1
                    report["details"].append(f"无法删除源文件: {src.name}")
                    continue
            ops.append({"src": str(src), "dst": str(dst), "moved": move})
            report["moved"] += 1
            report["details"].append(
                f"{'移动' if move else '复制'} {src.name} → {item['cat']}")
        except Exception as e:
            report["skipped"] += 1
            report["details"].append(f"{src.name}: {e}")
    cfg.last_organize = time.strftime("%Y-%m-%d %H:%M:%S")
    if ops:
        cfg.history.insert(0, {"time": cfg.last_organize, "ops": ops})
        del cfg.history[5:]
    cfg.last_report = "\n".join([
        f"扫描 {report['scanned']} 个文件，整理 {report['moved']} 个，跳过 {report['skipped']} 个",
        *report["details"][:20],
    ])
    cfg.save()
    return report


def undo_last_organize(cfg):
    """撤销最近一次整理/拖入：复制的删副本，移动的搬回原位。"""
    if not cfg.history:
        return None
    rec = cfg.history.pop(0)
    restored = failed = 0
    for op in rec.get("ops", []):
        src, dst = Path(op["src"]), Path(op["dst"])
        try:
            if not dst.exists():
                failed += 1
                continue
            if op.get("moved"):
                shutil.move(str(dst), str(unique_path(src)))
            elif dst.is_dir():
                shutil.rmtree(dst)
            else:
                dst.unlink()
            restored += 1
        except Exception:
            failed += 1
    cfg.save()
    return {"time": rec.get("time", ""), "restored": restored, "failed": failed}


def organize_desktop_to(cfg, fence):
    """右键「整理桌面到此格」：所有桌面散落文件都进这个格子。"""
    report = {"scanned": 0, "moved": 0, "skipped": 0, "details": []}
    target = Path(fence.folder)
    target.mkdir(parents=True, exist_ok=True)
    for root in desktop_dirs():
        try:
            entries = list(root.iterdir())
        except Exception:
            continue
        for p in entries:
            if p.is_dir() or p.name.startswith("."):
                continue
            report["scanned"] += 1
            dst, msg = _copy_verified(p, target / p.name, move=False)
            if dst:
                report["moved"] += 1
                report["details"].append(f"复制 {p.name} → {fence.name}")
            else:
                report["skipped"] += 1
                report["details"].append(f"{msg}: {p.name}")
    cfg.last_report = "\n".join([
        f"扫描 {report['scanned']} 个文件，整理 {report['moved']} 个，跳过 {report['skipped']} 个",
        *report["details"][:20],
    ])
    cfg.save()
    return report


# ---------------------------------------------------------------- 格子窗口
class FenceWindow:
    """一个桌面格子：无边框半透明窗，标题栏 + 文件图标网格。"""

    def __init__(self, app, fence):
        self.app = app
        self.f = fence
        self.drag = None
        self.win = None
        self._imgs = []  # 保持 PhotoImage 引用
        self._selected = None  # (row, icon_label, name_label)
        self._build()

    def _build(self):
        if not self.f.show:
            return
        w = self.win.winfo_width() if self.win else self.f.w
        # 展开高度只认 full_h；缺失时用当前 h，但至少 160，避免把收起态的 44
        # 当成“展开高度”（以前 max(80, ...) 会得到 80px 的空壳窗口）。
        full_h = int(getattr(self.f, "full_h", 0) or 0)
        if full_h < 80:
            full_h = max(160, int(self.f.h or 0))
        if not self.f.collapsed:
            self.f.h = full_h
            self.f.full_h = full_h
        win_h = 44 if self.f.collapsed else full_h
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.geometry(f"{w}x{win_h}+{self.f.x}+{self.f.y}")
        self.win.attributes("-alpha", self.app.cfg.opacity)
        self.win.attributes("-topmost", self.app.cfg.topmost)
        self.win.configure(bg="#EDF1F7")
        round_win(self.win)   # Win11 原生圆角
        # 位置记忆
        self.win.bind("<Configure>", self._on_config)
        if self.f.collapsed:
            self._build_collapsed()
        else:
            self._build_full()
        self._enable_drop()

    def _enable_drop(self):
        """接收从资源管理器拖进来的文件（WM_DROPFILES，纯 ctypes 无第三方依赖）。"""
        try:
            # 清理已销毁窗口的旧钩子，避免字典无限增长
            for h in [h for h, e in _DROP_HOOKS.items()
                      if e[2]() is None or e[2]().win is None]:
                _DROP_HOOKS.pop(h, None)
            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32
            hwnd = self.win.winfo_id()
            shell32.DragAcceptFiles(hwnd, True)
            old = user32.GetWindowLongPtrW(hwnd, GWLP_WNDPROC)
            ref = weakref.ref(self)
            cb = _make_drop_proc(self.app, ref)
            user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC,
                                     ctypes.cast(cb, ctypes.c_void_p))
            _DROP_HOOKS[hwnd] = (old, cb, ref)
        except Exception as e:
            print("[desk] 拖放不可用:", e)

    def _build_collapsed(self):
        bar = tk.Frame(self.win, bg="#F7F8FA", height=44,
                       highlightthickness=1, highlightbackground="#D8DEE6")
        bar.pack(fill="x")
        tk.Label(bar, text="▸ " + self.f.name, font=("Microsoft YaHei UI", 10, "bold"),
                 fg=TEXT, bg="#F7F8FA").pack(side="left", padx=12, pady=10)
        n = self._file_count()
        tk.Label(bar, text=str(n), font=("Microsoft YaHei UI", 9),
                 fg=self.f.color, bg="#F7F8FA").pack(side="right", padx=12)
        for w in (bar,):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
            w.bind("<Button-3>", self._menu)

    def _build_full(self):
        # 标题栏
        bar = tk.Frame(self.win, bg="#F7F8FA", height=40,
                       highlightthickness=1, highlightbackground="#D8DEE6")
        bar.pack(fill="x")
        tk.Label(bar, text="●", fg=self.f.color, bg="#F7F8FA",
                 font=("Segoe UI", 10)).pack(side="left", padx=(10, 4))
        tk.Label(bar, text=self.f.name, font=("Microsoft YaHei UI", 10, "bold"),
                 fg=TEXT, bg="#F7F8FA").pack(side="left")
        n = self._file_count()
        tk.Label(bar, text=f"{n} 项", font=("Microsoft YaHei UI", 8),
                 fg=TEXT_FAINT, bg="#F7F8FA").pack(side="left", padx=8)
        tk.Button(bar, text="—", width=2, relief="flat", bg="#F7F8FA", fg=TEXT_SUB,
                  command=self.collapse).pack(side="right", padx=2, pady=3)
        tk.Button(bar, text="✕", width=2, relief="flat", bg="#F7F8FA", fg=TEXT_SUB,
                  command=self.hide).pack(side="right", padx=(2, 8), pady=3)
        for w in (bar,):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
            w.bind("<Button-3>", self._menu)

        # 文件区（Canvas 滚动）
        body = tk.Frame(self.win, bg="#FFFFFF",
                        highlightthickness=1, highlightbackground="#E5E9EF")
        body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        canvas = tk.Canvas(body, bg="#FFFFFF", highlightthickness=0)
        sb = tk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg="#FFFFFF")
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(
            int(-1 * (e.delta / 120)), "units"))

        files = self._files()
        if not files:
            tk.Label(inner, text="把文件从桌面/资源管理器拖进来\n或右键“导入文件”",
                     font=("Microsoft YaHei UI", 9), fg=TEXT_FAINT,
                     bg="#FFFFFF", justify="center").pack(pady=30)
        elif getattr(self.f, "view", "list") == "grid":
            row_frame = None
            for idx, p in enumerate(files):
                if idx % 3 == 0:
                    row_frame = tk.Frame(inner, bg="#FFFFFF")
                    row_frame.pack(fill="x", padx=4)
                self._file_tile(row_frame, p)
        else:
            for p in files:
                self._file_row(inner, p)
        # 空白区也要能右键出菜单，不只是标题栏
        for w in (body, canvas):
            w.bind("<Button-3>", self._menu)
        self._menu_target_windows = (bar, body, canvas)

    def _files(self):
        try:
            p = Path(self.f.folder)
            if not p.exists():
                return []
            fs = [x for x in p.iterdir() if not x.name.startswith(".")]
            sort_by = getattr(self.app.cfg, "sort_by", "name")
            if sort_by == "time":
                fs.sort(key=lambda x: (x.is_dir(), -x.stat().st_mtime, x.name.lower()))
            elif sort_by == "type":
                fs.sort(key=lambda x: (x.is_dir(), x.suffix.lower(), x.name.lower()))
            else:
                fs.sort(key=lambda x: (x.is_dir(), x.name.lower()))
            return fs[:60]  # 防止格子过高
        except Exception:
            return []

    def _file_count(self):
        try:
            return len([x for x in Path(self.f.folder).iterdir()
                        if not x.name.startswith(".")])
        except Exception:
            return 0

    def _file_row(self, parent, p):
        row = tk.Frame(parent, bg="#FFFFFF", height=44)
        row.pack(fill="x", padx=8, pady=1)
        im = _tk_icon(file_icon(p))
        self._imgs.append(im)
        lbl = tk.Label(row, image=im, bg="#FFFFFF")
        lbl.pack(side="left", padx=(4, 8), pady=4)
        name = p.name
        disp = name if len(name) <= 16 else name[:15] + "…"
        name_lbl = tk.Label(row, text=disp, font=("Microsoft YaHei UI", 9),
                            fg=TEXT, bg="#FFFFFF", anchor="w")
        name_lbl.pack(side="left", fill="x", expand=True)

        def _select(_e=None):
            if self._selected:
                for w in self._selected:
                    try:
                        w.configure(bg="#FFFFFF")
                    except Exception:
                        pass
            self._selected = (row, lbl, name_lbl)
            for w in self._selected:
                try:
                    w.configure(bg=ACCENT_SOFT)
                except Exception:
                    pass

        for w in (row, lbl, name_lbl):
            w.bind("<Button-1>", lambda e, _p=p, _s=_select: _s())
            w.bind("<Double-Button-1>", lambda e, _p=p: self._open(_p))
            w.bind("<Button-3>", lambda e, _p=p: self._file_menu(e, _p))

    def _file_tile(self, parent, p):
        """宫格模式：图标在上、名字在下，DeskBox 风格贴片。"""
        cell = tk.Frame(parent, bg="#FFFFFF", width=86, height=88)
        cell.pack(side="left", padx=3, pady=3)
        cell.pack_propagate(False)
        im = _tk_icon(file_icon(p, 36))
        self._imgs.append(im)
        icon_lbl = tk.Label(cell, image=im, bg="#FFFFFF")
        icon_lbl.pack(pady=(8, 2))
        name = p.name
        disp = name if len(name) <= 8 else name[:7] + "…"
        name_lbl = tk.Label(cell, text=disp, font=("Microsoft YaHei UI", 8),
                            fg=TEXT, bg="#FFFFFF", wraplength=78, justify="center")
        name_lbl.pack()

        def _select(_e=None):
            if self._selected:
                for w in self._selected:
                    try:
                        w.configure(bg="#FFFFFF")
                    except Exception:
                        pass
            self._selected = (cell, icon_lbl, name_lbl)
            for w in self._selected:
                try:
                    w.configure(bg=ACCENT_SOFT)
                except Exception:
                    pass

        for w in (cell, icon_lbl, name_lbl):
            w.bind("<Button-1>", lambda e, _s=_select: _s())
            w.bind("<Double-Button-1>", lambda e, _p=p: self._open(_p))
            w.bind("<Button-3>", lambda e, _p=p: self._file_menu(e, _p))

    def _open(self, p):
        try:
            os.startfile(str(p))
        except Exception as e:
            messagebox.showerror(APP_NAME, f"打开失败：{e}")

    def _open_with(self, p):
        """系统「打开方式」对话框（SHOpenWithDialog API）。"""
        try:
            class OPENASINFO(ctypes.Structure):
                _fields_ = [("pcszFile", ctypes.c_wchar_p),
                            ("pcszClass", ctypes.c_wchar_p),
                            ("oaifInFlags", ctypes.c_uint)]
            info = OPENASINFO(str(p), "", 0x00000001 | 0x00000004)
            shell32 = ctypes.windll.shell32
            shell32.SHOpenWithDialog.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            shell32.SHOpenWithDialog.restype = ctypes.c_long
            shell32.SHOpenWithDialog(None, ctypes.byref(info))
        except Exception:
            try:
                os.startfile(str(p))
            except Exception as e:
                messagebox.showerror(APP_NAME, f"打开失败：{e}")

    def _file_menu(self, e, p):
        m = tk.Menu(self.win, tearoff=0)
        m.add_command(label="打开", command=lambda: self._open(p))
        m.add_command(label="打开文件所在位置",
                      command=lambda: subprocess.Popen(["explorer", f"/select,{p}"]))
        m.add_command(label="选择打开方式…",
                      command=lambda: self._open_with(p))
        m.add_command(label="复制路径",
                      command=lambda: (self.app.root.clipboard_clear(),
                                       self.app.root.clipboard_append(str(p))))
        m.add_separator()
        m.add_command(label="删除（移到回收站）", command=lambda: self._recycle(p))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _recycle(self, p):
        if not messagebox.askyesno(APP_NAME, f"把「{p.name}」移到回收站？"):
            return
        if not recycle_path(p):
            messagebox.showerror(APP_NAME, "删除失败，文件可能正被占用")
        self.refresh()

    def _menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        m.add_command(label="打开文件夹", command=self._open_folder)
        m.add_command(label="导入文件…", command=self._import)
        m.add_command(label="新建文件夹…", command=self._new_folder)
        m.add_command(label="整理桌面到此格", command=self._organize_here)
        m.add_command(label="排序：名称 / 时间 / 类型", command=self._cycle_sort)
        m.add_command(label="视图：列表 / 宫格", command=self._cycle_view)
        m.add_separator()
        m.add_command(label="收起 / 展开", command=self.toggle_collapse)
        m.add_command(label="重命名", command=self._rename)
        m.add_command(label="映射现有文件夹…", command=self._map_folder)
        m.add_command(label="隐藏格子", command=self.hide)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _open_folder(self):
        Path(self.f.folder).mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["explorer", str(self.f.folder)])

    def _new_folder(self):
        name = simpledialog.askstring(APP_NAME, "新文件夹名称：")
        if not name:
            return
        base = Path(self.f.folder)
        base.mkdir(parents=True, exist_ok=True)
        target = unique_path(base / safe_name(name))
        try:
            target.mkdir(parents=False)
            self.refresh()
        except Exception as e:
            messagebox.showerror(APP_NAME, str(e))

    def _cycle_sort(self):
        order = ["name", "time", "type"]
        cur = getattr(self.app.cfg, "sort_by", "name")
        self.app.cfg.sort_by = order[(order.index(cur) + 1) % len(order)] if cur in order else "name"
        self.app.cfg.save()
        self.refresh()

    def _cycle_view(self):
        self.f.view = "grid" if getattr(self.f, "view", "list") == "list" else "list"
        self.app.cfg.save()
        self.refresh()

    def _import(self):
        files = filedialog.askopenfilenames(title="选择要放入「%s」的文件" % self.f.name)
        if not files:
            return
        dst = Path(self.f.folder)
        dst.mkdir(parents=True, exist_ok=True)
        for f in files:
            try:
                shutil.copy2(f, str(unique_path(dst / Path(f).name)))
            except Exception:
                pass
        self.refresh()

    def _organize_here(self):
        r = organize_desktop_to(self.app.cfg, self.f)
        self.refresh()
        messagebox.showinfo(APP_NAME,
                            f"扫描 {r['scanned']} 个文件，整理 {r['moved']} 个。\n详见托盘「整理报告」。")

    def _rename(self):
        used = {f.name for f in self.app.cfg.fences if f is not self.f}
        name = simpledialog.askstring(APP_NAME, "格子名称：", initialvalue=self.f.name)
        if name and name.strip():
            self.f.name = safe_name(name, used)
            self.app.cfg.save()
            self.refresh()

    def _map_folder(self):
        """映射已有文件夹：不移动原文件，只把格子指向它。"""
        folder = filedialog.askdirectory(title="选择要映射的文件夹")
        if not folder:
            return
        self.f.folder = folder
        if not getattr(self.f, "category", ""):
            self.f.category = self.f.name
        self.app.cfg.save()
        self.refresh()

    def _drag_start(self, e):
        self.drag = (e.x_root, e.y_root, self.win.winfo_x(), self.win.winfo_y())

    def _drag_move(self, e):
        if not self.drag:
            return
        dx = e.x_root - self.drag[0]
        dy = e.y_root - self.drag[1]
        self.win.geometry(f"+{self.drag[2] + dx}+{self.drag[3] + dy}")

    def _drag_end(self, e):
        if self.drag:
            self.f.x = self.win.winfo_x()
            self.f.y = self.win.winfo_y()
            key = screen_key()
            self.app.cfg.screens.setdefault(key, {})[self.f.name] = [self.f.x, self.f.y]
            self.app.cfg.save()
        self.drag = None

    def _on_config(self, e):
        try:
            geom = self.win.geometry()
            parts = geom.split("+")
            if len(parts) >= 3:
                w, h = map(int, parts[0].split("x"))
                self.f.w = w
                if not self.f.collapsed and h > 80:
                    self.f.h = h
                    self.f.full_h = h
                elif not self.f.collapsed:
                    self.f.h = h
        except Exception:
            pass

    def collapse(self):
        self.f.collapsed = True
        self.app.cfg.save()
        self.refresh()

    def toggle_collapse(self):
        self.f.collapsed = not self.f.collapsed
        self.app.cfg.save()
        self.refresh()

    def expand(self):
        self.f.collapsed = False
        self.f.show = True
        self.app.cfg.save()
        self.refresh()

    def hide(self):
        self.f.show = False
        self.app.cfg.save()
        try:
            self.win.destroy()
        except Exception:
            pass

    def refresh(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        self.win = None
        self._imgs = []
        if self.f.show:
            self._build()


# ---------------------------------------------------------------- 待办小组件
class TodoWidget:
    """桌面待办卡片：只读展示轻记今日待办。"""

    def __init__(self, app):
        self.app = app
        self.win = None

    def show(self):
        if not self.app.cfg.show_todo:
            return
        if self.win and self.win.winfo_exists():
            self.win.lift()
            return
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-alpha", self.app.cfg.opacity)
        self.win.attributes("-topmost", self.app.cfg.topmost)
        self.win.configure(bg="#F7F8FA")
        round_win(self.win)
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(f"300x340+{sw - 320}+70")
        bar = tk.Frame(self.win, bg="#F7F8FA", height=40,
                       highlightthickness=1, highlightbackground="#D8DEE6")
        bar.pack(fill="x")
        tk.Label(bar, text="✓ 今日待办", font=("Microsoft YaHei UI", 10, "bold"),
                 fg=TEXT, bg="#F7F8FA").pack(side="left", padx=12, pady=10)
        tk.Button(bar, text="✕", width=2, relief="flat", bg="#F7F8FA",
                  command=self.hide).pack(side="right", padx=8)
        body = tk.Frame(self.win, bg="#FFFFFF")
        body.pack(fill="both", expand=True)
        items = load_qingji_items()[:10]
        if not items:
            tk.Label(body, text="今天没有待办 ✨", font=("Microsoft YaHei UI", 9),
                     fg=TEXT_FAINT, bg="#FFFFFF").pack(pady=30)
        for it in items:
            row = tk.Frame(body, bg="#FFFFFF")
            row.pack(fill="x", padx=10, pady=4)
            tk.Label(row, text="●", fg=QUAD_COLORS.get(quadrant_of(it), TEXT_FAINT),
                     bg="#FFFFFF", font=("Segoe UI", 8)).pack(side="left", padx=(0, 6))
            t = it.get("title", "")
            tk.Label(row, text=t if len(t) <= 18 else t[:17] + "…",
                     font=("Microsoft YaHei UI", 9), fg=TEXT, bg="#FFFFFF",
                     anchor="w").pack(side="left", fill="x", expand=True)

    def hide(self):
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


# ---------------------------------------------------------------- 日期小组件
class GlanceWidget:
    """桌面日期卡片（Glance）：大字日期 + 星期 + 节日倒计时，可拖动。"""

    _HOLIDAYS = [(1, 1, "元旦"), (2, 14, "情人节"), (5, 1, "劳动节"),
                 (6, 1, "儿童节"), (10, 1, "国庆节"), (12, 25, "圣诞节")]
    _WEEK = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

    def __init__(self, app):
        self.app = app
        self.win = None
        self._job = None
        self.drag = None

    def _next_holiday(self):
        today = _dt.date.today()
        best = None
        for y in (today.year, today.year + 1):
            for m, d, name in self._HOLIDAYS:
                delta = (_dt.date(y, m, d) - today).days
                if delta < 0:
                    continue
                if best is None or delta < best[0]:
                    best = (delta, name)
        return best or (0, "")

    def show(self):
        if not self.app.cfg.show_glance:
            return
        if self.win and self.win.winfo_exists():
            self.win.lift()
            return
        self.win = tk.Toplevel(self.app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-alpha", min(1.0, self.app.cfg.opacity + 0.04))
        self.win.attributes("-topmost", self.app.cfg.topmost)
        self.win.configure(bg="#F7F8FA", highlightthickness=1,
                           highlightbackground="#D8DEE6")
        x, y = (self.app.cfg.glance_pos or [24, 90])[:2]
        self.win.geometry(f"190x88+{x}+{y}")
        round_win(self.win)
        bar = tk.Frame(self.win, bg="#F7F8FA")
        bar.pack(fill="both", expand=True)
        self.lbl_date = tk.Label(bar, text="", font=("Segoe UI", 22, "bold"),
                                 fg=TEXT, bg="#F7F8FA")
        self.lbl_date.pack(anchor="w", padx=14, pady=(10, 0))
        self.lbl_week = tk.Label(bar, text="", font=("Microsoft YaHei UI", 9),
                                 fg=TEXT_SUB, bg="#F7F8FA")
        self.lbl_week.pack(anchor="w", padx=14, pady=(0, 8))
        for w in (self.win, bar, self.lbl_date, self.lbl_week):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)
            w.bind("<Button-3>", self._menu)
        self.update()

    def update(self):
        if not (self.win and self.win.winfo_exists()):
            return
        today = _dt.date.today()
        self.lbl_date.configure(text=f"{today.month}月{today.day}日")
        delta, name = self._next_holiday()
        line = self._WEEK[today.weekday()]
        if delta == 0:
            line += f" · 今天 {name}"
        elif delta <= 30:
            line += f" · 距{name} {delta} 天"
        self.lbl_week.configure(text=line)
        self._job = self.app.root.after(60000, self.update)

    def _menu(self, e):
        m = tk.Menu(self.win, tearoff=0)
        m.add_command(label="隐藏日期卡片", command=self.hide)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _drag_start(self, e):
        self.drag = (e.x_root, e.y_root, self.win.winfo_x(), self.win.winfo_y())

    def _drag_move(self, e):
        if self.drag:
            self.win.geometry(f"+{self.drag[2] + e.x_root - self.drag[0]}"
                              f"+{self.drag[3] + e.y_root - self.drag[1]}")

    def _drag_end(self, e):
        if self.drag:
            self.app.cfg.glance_pos = [self.win.winfo_x(), self.win.winfo_y()]
            self.app.cfg.save()
        self.drag = None

    def hide(self):
        if self._job:
            try:
                self.app.root.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        if self.win:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


# ---------------------------------------------------------------- 主控制器
class DeskMode:
    def __init__(self):
        self.cfg = Config.load()
        self.root = tk.Tk()
        self.root.withdraw()  # 主窗隐藏，只显示格子和托盘
        self.root.title(APP_NAME)
        self.windows = []
        self.todo = TodoWidget(self)
        self.glance = GlanceWidget(self)
        self.icon = None
        self._hotkey_stop = threading.Event()
        self._auto_stop = threading.Event()

    def build_fences(self):
        for w in self.windows:
            try:
                w.win.destroy()
            except Exception:
                pass
        self.windows = []
        positions = self.cfg.screens.get(screen_key(), {})
        for f in self.cfg.fences:
            pos = positions.get(f.name)
            if isinstance(pos, list) and len(pos) >= 2:
                try:
                    f.x, f.y = int(pos[0]), int(pos[1])
                except Exception:
                    pass
            fw = FenceWindow(self, f)
            if fw.win:
                self.windows.append(fw)

    def show_all(self):
        for f in self.cfg.fences:
            f.show = True
        self.cfg.save()
        self.build_fences()
        if self.cfg.show_todo:
            self.todo.show()

    def hide_all(self):
        self.todo.hide()
        for w in self.windows:
            try:
                w.win.destroy()
            except Exception:
                pass
        self.windows = []

    def toggle_all(self):
        if self.windows:
            self.hide_all()
        else:
            self.show_all()

    def toggle_collapsed(self):
        any_open = any(not f.collapsed and f.show for f in self.cfg.fences)
        for f in self.cfg.fences:
            f.collapsed = any_open
            f.show = True
        self.cfg.save()
        self.build_fences()

    def settings(self):
        """极简设置：透明度、置顶、待办、自动整理。"""
        win = tk.Toplevel(self.root)
        win.title("桌面整理 · 设置")
        win.geometry("360x420")
        win.resizable(False, False)
        tk.Label(win, text="桌面整理设置", font=("Microsoft YaHei UI", 13, "bold")).pack(pady=14)
        v_top = tk.BooleanVar(value=self.cfg.topmost)
        v_todo = tk.BooleanVar(value=self.cfg.show_todo)
        v_auto = tk.BooleanVar(value=self.cfg.auto_organize_new)
        v_glance = tk.BooleanVar(value=self.cfg.show_glance)
        tk.Checkbutton(win, text="窗口置顶", variable=v_top).pack(anchor="w", padx=30, pady=4)
        tk.Checkbutton(win, text="显示今日待办组件", variable=v_todo).pack(anchor="w", padx=30, pady=4)
        tk.Checkbutton(win, text="自动整理新落盘文件（实验）", variable=v_auto).pack(anchor="w", padx=30, pady=4)
        tk.Checkbutton(win, text="显示日期卡片（Glance）", variable=v_glance).pack(anchor="w", padx=30, pady=4)
        tk.Label(win, text="资源管理器拖文件进格子时").pack(anchor="w", padx=30, pady=(8, 0))
        v_drop = tk.StringVar(value=self.cfg.drop_action)
        tk.OptionMenu(win, v_drop, "copy", "move").pack(anchor="w", padx=30)
        tk.Label(win, text="排序方式").pack(anchor="w", padx=30, pady=(8, 0))
        v_sort = tk.StringVar(value=self.cfg.sort_by)
        tk.OptionMenu(win, v_sort, "name", "time", "type").pack(anchor="w", padx=30)
        tk.Label(win, text="透明度").pack(anchor="w", padx=30, pady=(8, 0))
        v_alpha = tk.DoubleVar(value=self.cfg.opacity)
        tk.Scale(win, from_=0.6, to=1.0, resolution=0.02, orient="horizontal",
                 variable=v_alpha, length=280).pack(padx=30)
        def save():
            self.cfg.topmost = v_top.get()
            self.cfg.show_todo = v_todo.get()
            self.cfg.auto_organize_new = v_auto.get()
            self.cfg.show_glance = v_glance.get()
            self.cfg.drop_action = (v_drop.get() if v_drop.get() in ("copy", "move")
                                    else "copy")
            self.cfg.sort_by = v_sort.get() if v_sort.get() in ("name", "time", "type") else "name"
            self.cfg.opacity = float(v_alpha.get())
            self.cfg.save()
            self.build_fences()
            if v_todo.get():
                self.todo.show()
            else:
                self.todo.hide()
            if self.cfg.show_glance:
                self.glance.show()
            else:
                self.glance.hide()
            win.destroy()
        tk.Button(win, text="保存", command=save, bg=ACCENT, fg="white",
                  relief="flat", width=16).pack(pady=18)

    def organize_report(self):
        """DeskBox 式整理：先预览规则路由，确认后才执行，随时可撤销。"""
        plan = build_organize_plan(self.cfg)
        if not plan:
            messagebox.showinfo(APP_NAME, "桌面上没有需要整理的散落文件")
            return
        lines = [f"将整理 {len(plan)} 个桌面文件（复制模式，不删源文件）：", ""]
        lines += [f"  {Path(x['src']).name}  →  {x['cat']}" for x in plan[:15]]
        if len(plan) > 15:
            lines.append(f"  … 共 {len(plan)} 项")
        lines += ["", "确定执行吗？（执行后可在托盘「撤销上次整理」还原）"]
        if not messagebox.askyesno(APP_NAME, "\n".join(lines)):
            return
        apply_organize_plan(self.cfg, plan, move=False)
        messagebox.showinfo(APP_NAME, self.cfg.last_report or "整理完成")
        self.build_fences()

    def undo_last(self, icon=None, item=None):
        r = undo_last_organize(self.cfg)
        if r is None:
            messagebox.showinfo(APP_NAME, "没有可撤销的整理记录")
            return
        msg = f"已撤销 {r['time']} 的整理：还原 {r['restored']} 项"
        if r["failed"]:
            msg += f"，失败 {r['failed']} 项"
        messagebox.showinfo(APP_NAME, msg)
        self.build_fences()

    def show_last_report(self):
        messagebox.showinfo(APP_NAME, self.cfg.last_report or "还没有整理记录")

    def add_fence(self):
        used = {f.name for f in self.cfg.fences}
        name = simpledialog.askstring(APP_NAME, "新格子名称：")
        if not name:
            return
        name = safe_name(name, used)
        folder = app_dir() / "桌面格子" / name
        folder.mkdir(parents=True, exist_ok=True)
        self.cfg.fences.append(Fence(name=name, folder=str(folder),
                                     category=name, full_h=260))
        self.cfg.save()
        self.build_fences()

    # ---------------- 新落盘文件自动整理 ----------------
    def _auto_watch(self):
        """每 3 秒扫描一次；只处理上次整理后新落盘且稳定的文件。"""
        last_sig = set()
        while not self._auto_stop.wait(3):
            sig = set()
            for root in desktop_dirs():
                try:
                    for p in root.iterdir():
                        if p.is_dir() or p.name.startswith("."):
                            continue
                        st = p.stat()
                        sig.add((str(p), st.st_size, int(st.st_mtime)))
                except Exception:
                    pass
            if not self.cfg.auto_organize_new:
                last_sig = sig  # 先建立基线，开启后只处理真正新落盘的文件
                continue
            new = [x for x in sig if x not in last_sig]
            last_sig = sig
            if not new:
                continue
            # 等一个轮询确认文件不再增长，避免复制下载中的半个文件
            time.sleep(1.2)
            stable = []
            for item in new:
                try:
                    p = Path(item[0])
                    st = p.stat()
                    if st.st_size == item[1] and int(st.st_mtime) == item[2]:
                        stable.append(p)
                except Exception:
                    pass
            if not stable:
                continue
            r = {"scanned": len(stable), "moved": 0, "skipped": 0, "details": []}
            for p in stable:
                ok, msg = _organize_one(self.cfg, p, move=False)
                if ok:
                    r["moved"] += 1
                else:
                    r["skipped"] += 1
                r["details"].append(msg)
            self.cfg.last_organize = time.strftime("%Y-%m-%d %H:%M:%S")
            self.cfg.last_report = "自动整理：\n" + "\n".join(r["details"][:20])
            self.cfg.save()
            self.root.after(0, self.build_fences)

    # ---------------- 全局热键（ctypes RegisterHotKey，Windows 原生）----------------
    def start_hotkeys(self):
        def loop():
            user32 = ctypes.windll.user32
            user32.RegisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                              ctypes.c_uint, ctypes.c_uint]
            user32.RegisterHotKey.restype = ctypes.c_bool
            user32.UnregisterHotKey.argtypes = [ctypes.c_void_p, ctypes.c_int]
            user32.PeekMessageW.argtypes = [ctypes.POINTER(ctypes.wintypes.MSG),
                                            ctypes.c_void_p, ctypes.c_uint,
                                            ctypes.c_uint, ctypes.c_uint]
            # F7 = 0x76；MOD_CONTROL|MOD_ALT = 0x2|0x1
            registered = [
                user32.RegisterHotKey(None, 1, 0x0000, 0x76),
                user32.RegisterHotKey(None, 2, 0x0002 | 0x0001, 0x53),
            ]
            msg = ctypes.wintypes.MSG()
            try:
                while not self._hotkey_stop.is_set():
                    if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                        if msg.message == 0x0312:  # WM_HOTKEY
                            if msg.wParam == 1:
                                self.root.after(0, self.toggle_all)
                            elif msg.wParam == 2:
                                self.root.after(0, self.organize_report)
                        user32.TranslateMessage(ctypes.byref(msg))
                        user32.DispatchMessageW(ctypes.byref(msg))
                    else:
                        time.sleep(0.05)
            except Exception:
                pass
            finally:
                for i, ok in enumerate(registered, 1):
                    if ok:
                        try:
                            user32.UnregisterHotKey(None, i)
                        except Exception:
                            pass
        threading.Thread(target=loop, daemon=True).start()

    # ---------------- 托盘 ----------------
    def start_tray(self):
        try:
            import pystray
        except Exception:
            return
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((4, 4, 60, 60), radius=12, fill=ACCENT)
        d.rectangle((14, 14, 50, 20), fill="white")
        d.rectangle((14, 28, 50, 34), fill="white")
        d.rectangle((14, 42, 42, 48), fill="white")

        menu = pystray.Menu(
            pystray.MenuItem("显示 / 隐藏格子", self.toggle_all, default=True),
            pystray.MenuItem("全部收起 / 展开", self.toggle_collapsed),
            pystray.MenuItem("整理桌面", self.organize_report),
            pystray.MenuItem("撤销上次整理", self.undo_last),
            pystray.MenuItem("查看整理报告", self.show_last_report),
            pystray.MenuItem("新建格子", self.add_fence),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("设置", self.settings),
            pystray.MenuItem("退出", self.quit),
        )
        self.icon = pystray.Icon("qingji_desk", img, APP_NAME, menu)

        def _run_tray():
            try:
                self.icon.run()
            except Exception as e:
                # 托盘起不来（如受限环境）不影响格子窗口，热键仍可用
                print("[desk] 托盘不可用:", e)
                self.icon = None
        threading.Thread(target=_run_tray, daemon=True).start()

    def quit(self, icon=None, item=None):
        self._hotkey_stop.set()
        self._auto_stop.set()
        self.glance.hide()
        self.hide_all()
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
        self.root.after(0, self.root.destroy)

    def run(self):
        self.build_fences()
        if self.cfg.show_todo:
            self.todo.show()
        if self.cfg.show_glance:
            self.glance.show()
        self.start_hotkeys()
        self.start_tray()
        threading.Thread(target=self._auto_watch, daemon=True).start()
        self.root.mainloop()


# ---------------------------------------------------------------- 自测（离屏，不弹窗）
def selftest():
    cfg = Config()
    assert len(cfg.fences) >= 6, "默认格子不足"
    assert category_of("a.PNG") == "图片"
    assert category_of("报告.docx") == "文档"
    assert category_of("song.mp3") == "音乐"
    assert category_of("main.py") == "代码"
    assert category_of("unknown.xyz") == "其它"
    assert quadrant_of({"important": True, "urgent": True}) == "q1"
    assert quadrant_of({"important": False, "urgent": False}) == "q4"
    im = file_icon("test.png", 28)
    assert im is not None
    # 配置读写往返
    p = CFG_PATH
    backup = p.read_bytes() if p.exists() else None
    try:
        c = Config()
        c.opacity = 0.8
        c.save()
        c2 = Config.load()
        assert abs(c2.opacity - 0.8) < 1e-6
    finally:
        if backup is None:
            p.unlink(missing_ok=True)
        else:
            p.write_bytes(backup)
    print("[desk selftest] OK - 分类/象限/图标/配置全部通过")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    DeskMode().run()


if __name__ == "__main__":
    main()
