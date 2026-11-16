"""
轻记 · 事项提醒（Python + Flet 0.24.1）
运行：python main.py
"""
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
import os
import sys
import tempfile
import time
import random
import asyncio
import contextlib
import traceback
from pathlib import Path
from datetime import datetime, timedelta

# ============================================================
# 启动日志：窗口版 exe 没有控制台，崩溃时必须留下痕迹。
# 必须先于任何业务 import 初始化，且依赖的模块（Path/tempfile）都要在上面导入。
# ============================================================


def _init_crash_log():
    try:
        if "__file__" in globals():
            target = Path(__file__).resolve().parent / "启动日志.txt"
        else:
            target = Path(tempfile.gettempdir()) / "qingji_启动日志.txt"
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

THEMES = {
    "mint":     {"name": "薄荷绿", "primary": "#7AD8B6", "primary2": "#6BB9E8", "bg": "#F6F8F9", "accent": "#5FC9A3", "accent_soft": "#E9F8F2"},
    "sky":      {"name": "天空蓝", "primary": "#6BB9E8", "primary2": "#8FA5F0", "bg": "#F4F7FC", "accent": "#5B9FE8", "accent_soft": "#E8F1FC"},
    "sakura":   {"name": "樱花粉", "primary": "#F4A6C0", "primary2": "#F5B7CE", "bg": "#FBF6F8", "accent": "#EE8FB4", "accent_soft": "#FBE8EF"},
    "sunset":   {"name": "暖阳橙", "primary": "#FFB37B", "primary2": "#FFA07A", "bg": "#FCF8F4", "accent": "#F0A05F", "accent_soft": "#FEF3E8"},
    "lavender": {"name": "薰衣草", "primary": "#A78BFA", "primary2": "#C4B5FD", "bg": "#F7F5FC", "accent": "#A78BFA", "accent_soft": "#F0EAFE"},
    "forest":   {"name": "森林绿", "primary": "#6BBF8A", "primary2": "#8BC9A0", "bg": "#F4F9F6", "accent": "#4FAF74", "accent_soft": "#E6F6EC"},
}

TYPES = {
    "habit":       {"name": "日常习惯", "color": "#5FC9A3", "bg": "#E9F8F2"},
    "course":      {"name": "课程",     "color": "#7EC8D8", "bg": "#EAF7FA"},
    "contest":     {"name": "比赛事项", "color": "#F0A05F", "bg": "#FEF3E8"},
    "anniversary": {"name": "纪念日",   "color": "#EE8FB4", "bg": "#FDEDF3"},
    "todo":        {"name": "待办",     "color": "#7BA7E8", "bg": "#EDF3FD"},
    "limit":       {"name": "约束",     "color": "#8B7BD8", "bg": "#F1EEFB"},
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
    "food":  {"name": "饮食", "color": "#F0A05F", "bg": "#FEF3E8"},
    "game":  {"name": "游戏", "color": "#A78BFA", "bg": "#F3EFFE"},
    "study": {"name": "学习", "color": "#7BA7E8", "bg": "#EDF3FD"},
    "sport": {"name": "运动", "color": "#5FC9A3", "bg": "#E9F8F2"},
}

# 四象限（重要 × 紧急）：key = (important, urgent)
# 布局顺序：左上=重要且紧急，右上=重要不紧急，左下=不重要但紧急，右下=不重要不紧急
QUADRANTS = {
    "q1": {"name": "重要且紧急",   "color": "#E8625C", "bg": "#FCECEA", "important": True,  "urgent": True},
    "q2": {"name": "重要不紧急",   "color": "#5FC9A3", "bg": "#E9F8F2", "important": True,  "urgent": False},
    "q3": {"name": "不重要但紧急", "color": "#F0A05F", "bg": "#FEF3E8", "important": False, "urgent": True},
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

TAG_COLORS = ["#F0A05F", "#EE8FB4", "#7BA7E8", "#5FC9A3", "#A78BFA",
              "#F4A6C0", "#FFB37B", "#6BB9E8", "#F0C674", "#E0778B"]

BUTTON_COLORS = ["#3EAE8A", "#5FC9A3", "#5B9FE8", "#7BA7E8", "#A78BFA",
                 "#EE8FB4", "#F0A05F", "#E0778B", "#6BB9E8", "#8B9AA3",
                 "#D98735", "#4FAF74"]

DEFAULT_BTN_COLORS = {
    "done":    "#3EAE8A",
    "edit":    "#5B9FE8",
    "del":     "#E0778B",
    "pin":     "#F0A05F",
    "checkin": "#5FC9A3",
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
    for env_name in ("FLET_APP_STORAGE_DATA", "FLET_APP_STORAGE_CACHE"):
        v = os.environ.get(env_name)
        if v:
            candidates.append(Path(v))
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


def load_state():
    try:
        if DATA_FILE.exists():
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"读取数据失败: {e}")
    return None


def save_state(state):
    payload = None
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state, ensure_ascii=False, indent=2)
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
    y, m, d = map(int, date_str.split("-"))
    if unit == "day":
        t = time.mktime((y, m, d, 0, 0, 0, 0, 0, -1)) + num * 86400
        lt = time.localtime(t)
        return f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}"
    if unit == "month":
        m2 = m + num
        y2 = y + (m2 - 1) // 12
        m2 = (m2 - 1) % 12 + 1
        return f"{y2}-{m2:02d}-{d:02d}"
    if unit == "year":
        return f"{y + num}-{m:02d}-{d:02d}"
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


class AppState:
    def __init__(self):
        self.items = []
        self.trash = []
        self.tags = []
        self.theme = "mint"
        self.btn_colors = dict(DEFAULT_BTN_COLORS)
        self.font = "system"
        self.grid_cols = 1

    def to_dict(self):
        return {
            "items": self.items,
            "trash": self.trash,
            "tags": self.tags,
            "theme": self.theme,
            "btn_colors": self.btn_colors,
            "font": self.font,
            "grid_cols": self.grid_cols,
        }

    def from_dict(self, d):
        if not d:
            return
        self.items = d.get("items", [])
        self.trash = d.get("trash", [])[:TRASH_LIMIT]
        # 旧数据迁移：补上重要/紧急字段
        for it in self.items + self.trash:
            it.setdefault("important", True)
            it.setdefault("urgent", False)
        self.tags = d.get("tags", [])
        self.theme = d.get("theme", "mint")
        bc = d.get("btn_colors") or {}
        self.btn_colors = dict(DEFAULT_BTN_COLORS)
        self.btn_colors.update(bc)
        f = d.get("font", "system")
        if f not in FONT_PRESETS:
            f = "system"
        self.font = f
        gc = d.get("grid_cols", 1)
        try:
            gc = int(gc)
        except Exception:
            gc = 1
        if gc < 1 or gc > 4:
            gc = 1
        self.grid_cols = gc

    def save(self):
        save_state(self.to_dict())

    def find_tag(self, tid):
        for t in self.tags:
            if t["id"] == tid:
                return t
        return None


def main(page: ft.Page):
    page.title = "轻记"
    page.padding = 0
    page.bgcolor = THEMES["mint"]["bg"]
    try:
        page.window.width = 400
        page.window.height = 800
    except Exception:
        page.window_width = 400
        page.window_height = 800
    page.theme_mode = ft.ThemeMode.LIGHT

    state = AppState()
    loaded = load_state()
    file_existed = DATA_FILE.exists()
    if loaded:
        state.from_dict(loaded)
    if not state.tags:
        state.tags = [
            {"id": "t_imp", "name": "重要", "color": "#F0A05F"},
            {"id": "t_wk", "name": "工作", "color": "#7BA7E8"},
            {"id": "t_lf", "name": "生活", "color": "#5FC9A3"},
        ]

    # ============================================================
    # 第二存储通道：Flutter shared_preferences（安卓上独立于文件的备份）
    # 文件是主通道，prefs 只是镜像；文件万一被系统清掉，可从镜像恢复。
    # ============================================================
    MIRROR_KEY = "qingji_state_json"

    async def _mirror_save(payload):
        try:
            await page.client_storage.set_async(MIRROR_KEY, payload)
        except Exception as e:
            print(f"镜像写入失败: {e}")

    def _on_save(payload):
        try:
            page.run_task(_mirror_save, payload)
        except Exception:
            pass

    SAVE_HOOK["fn"] = _on_save

    card_refs = {}
    card_hosts = {}
    anim_layer = ft.Stack([], expand=True)
    anim_layer.visible = False

    card_list = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)
    matrix_host = ft.Container(expand=True, padding=ft.padding.symmetric(horizontal=16))
    view_state = {"mode": "list"}  # list（卡片列表）| matrix（四象限）
    subtitle = ft.Text("把要做的事，轻轻放下", size=13, color="#9AA8B2")

    panel_state = {"mode": None, "_last_landscape": None}
    suppress_update = {"v": False}

    def safe_update():
        """统一刷新入口：批量更新（batch_update）期间自动合并为一次"""
        if suppress_update["v"]:
            return
        try:
            page.update()
        except Exception:
            pass

    @contextlib.contextmanager
    def batch_update():
        """把一段逻辑里的多次刷新合并成一次 page.update，避免重复整页渲染"""
        prev = suppress_update["v"]
        suppress_update["v"] = True
        try:
            yield
        finally:
            suppress_update["v"] = prev
            if not suppress_update["v"]:
                try:
                    page.update()
                except Exception:
                    pass

    def cur_font():
        return FONT_PRESETS.get(state.font, FONT_PRESETS["system"])["family"]

    def ff():
        return cur_font()

    def get_win_size():
        w = h = None
        try:
            w = page.window.width
            h = page.window.height
        except Exception:
            pass
        if not w or not h:
            try:
                w = page.window_width
                h = page.window_height
            except Exception:
                pass
        return (w or 400), (h or 800)

    def is_landscape():
        w, h = get_win_size()
        return w > h and w >= 700

    def current_cols():
        if is_landscape():
            return max(1, min(4, state.grid_cols))
        return 1

    def make_button(label, color, on_click, size=13):
        return ft.Container(
            content=ft.Text(
                label, size=size, color=color,
                weight=ft.FontWeight.W_700,
                font_family=ff(),
            ),
            padding=ft.padding.symmetric(horizontal=10, vertical=6),
            border_radius=8,
            bgcolor="#F5F8F9",
            on_click=on_click,
            ink=True,
        )

    # ============ Toast ============
    toast_text = ft.Text("", size=13.5, color="#FFFFFF", weight=ft.FontWeight.W_600, font_family=ff())
    toast_box = ft.Container(
        content=toast_text,
        bgcolor=ft.colors.with_opacity(0.9, "#33454E"),
        padding=ft.padding.symmetric(horizontal=22, vertical=11),
        border_radius=22,
        opacity=0,
        animate_opacity=ft.Animation(300, ft.AnimationCurve.EASE_OUT),
        bottom=110, left=0, right=0,
        alignment=ft.alignment.center,
    )
    toast_gen = {"n": 0}

    def show_toast(msg):
        toast_gen["n"] += 1
        gen = toast_gen["n"]
        toast_text.value = msg
        toast_text.font_family = ff()
        toast_box.opacity = 1
        safe_update()

        async def hide():
            await asyncio.sleep(1.8)
            # 只有当期间没有新的 toast 时，才隐藏（不再 create/cancel 任务，避免任务堆积）
            if gen != toast_gen["n"]:
                return
            toast_box.opacity = 0
            safe_update()

        page.run_task(hide)

    # ============ 顶部按钮 ============
    def header_btn(icon, on_click):
        return ft.Container(
            content=ft.Icon(icon, size=20, color=THEMES[state.theme]["accent"]),
            width=42, height=42,
            bgcolor="#FFFFFF",
            border_radius=12,
            alignment=ft.alignment.center,
            on_click=on_click,
            ink=True,
        )

    # ============================================================
    # 卡片
    # ============================================================
    def build_limit_bar(it):
        """约束卡的额度条：一格一次，用掉变灰，超了变红。"""
        left, used, key, label, limit = limit_left(it)
        font = ff()
        if limit <= 0:
            # 0 次：只显示破戒次数
            return ft.Container(
                content=ft.Text(f"{label} · 破戒 {used} 次", size=11.5, color="#C24A4A", font_family=font),
                padding=ft.padding.only(top=2),
            )
        cells = []
        for i in range(limit):
            cells.append(ft.Container(
                width=26, height=8, border_radius=4,
                bgcolor="#D9584F" if i < used else "#E8E3F8",
                margin=ft.margin.only(right=4),
            ))
        return ft.Row([
            ft.Row(cells, spacing=0),
            ft.Text(f"{used}/{limit}", size=11.5, color="#8B9AA3", font_family=font),
        ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def build_card(it):
        t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
        is_habit = it.get("type") == "habit"
        is_course = it.get("type") == "course"
        is_limit = it.get("type") == "limit"
        has_time = (not is_habit) and (not is_course) and (not is_limit) and it.get("start") and it.get("end")

        accent_color = t["color"]
        accent_bg = t["bg"]
        if is_habit and it.get("habitCategory") in HABIT_CATS:
            cat = HABIT_CATS[it["habitCategory"]]
            accent_color = cat["color"]
            accent_bg = cat["bg"]

        font = ff()

        tag_chips = []
        tag_chips.append(ft.Container(
            content=ft.Text(t["name"], size=11, color=accent_color, weight=ft.FontWeight.W_600, font_family=font),
            padding=ft.padding.symmetric(horizontal=8, vertical=3),
            bgcolor=accent_bg, border_radius=6,
        ))
        # 优先级徽标：彩色圆点 + 象限名
        pq = QUADRANTS[quadrant_of(it)]
        tag_chips.append(ft.Container(
            content=ft.Row([
                ft.Container(width=7, height=7, border_radius=4, bgcolor=pq["color"]),
                ft.Text(pq["name"], size=11, color=pq["color"], weight=ft.FontWeight.W_600, font_family=font),
            ], spacing=4),
            padding=ft.padding.symmetric(horizontal=8, vertical=3),
            bgcolor=pq["bg"], border_radius=6,
        ))
        if is_habit and it.get("habitCategory") in HABIT_CATS:
            cat = HABIT_CATS[it["habitCategory"]]
            tag_chips.append(ft.Container(
                content=ft.Text(cat["name"], size=11, color=cat["color"], weight=ft.FontWeight.W_600, font_family=font),
                padding=ft.padding.symmetric(horizontal=8, vertical=3),
                bgcolor=cat["bg"], border_radius=6,
            ))
        if is_course and today_dow() in it.get("weekdays", []):
            tag_chips.append(ft.Container(
                content=ft.Text("今天有课", size=11, color="#E8944A", weight=ft.FontWeight.W_600, font_family=font),
                padding=ft.padding.symmetric(horizontal=8, vertical=3),
                bgcolor="#FEF3E8", border_radius=6,
            ))
        for tid in it.get("tags", []):
            tg = state.find_tag(tid)
            if tg:
                tag_chips.append(ft.Container(
                    content=ft.Text(tg["name"], size=11, color="#FFFFFF", weight=ft.FontWeight.W_600, font_family=font),
                    padding=ft.padding.symmetric(horizontal=8, vertical=3),
                    bgcolor=tg["color"], border_radius=6,
                ))
        if has_time:
            days = days_between(it["start"], it["end"])
            if days <= 0:
                lbl = "当天"
            elif days < 30:
                lbl = f"{days}天"
            elif days < 365:
                lbl = f"{round(days / 30)}个月"
            else:
                lbl = f"{days / 365:.1f}年"
            tag_chips.append(ft.Container(
                content=ft.Text(lbl, size=11, color="#A9B6BF", weight=ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=8, vertical=3),
                bgcolor="#F5F8F9", border_radius=6,
            ))
        tags_row = ft.Row(tag_chips, spacing=6, wrap=True)

        title_text = ft.Text(it["title"], size=17, weight=ft.FontWeight.W_400, color="#33454E", font_family=font)

        info_text = None
        if is_limit:
            left, used, key, label, limit = limit_left(it)
            period_name = LIMIT_PERIODS.get(it.get("limitPeriod", "month"), LIMIT_PERIODS["month"])["name"]
            if limit == 0:
                txt = f"{period_name}一次都不要碰，这个{label}你守住了" if used == 0 else f"{period_name}不该碰的，已经破戒 {used} 次"
            elif left <= 0:
                txt = f"{label}额度已用完（{used}/{limit}），剩下的天数靠意志力了"
            elif left == 1:
                txt = f"还剩 1 次额度（已用 {used}/{limit}），悠着点用"
            else:
                txt = f"还剩 {left} 次（已用 {used}/{limit}）"
            color = "#C24A4A" if (left <= 0 and limit > 0) else ("#5BB99A" if left > 0 or limit == 0 else "#8B9AA3")
            info_text = ft.Text(txt, size=12.5, color=color, weight=ft.FontWeight.W_500, font_family=font)
        elif has_time:
            info_text = ft.Text(f"{it['start']}  →  {it['end']}", size=12, color="#A9B6BF", weight=ft.FontWeight.W_400, font_family=font)
        elif is_course:
            days = "、".join(WDAY[d] for d in it.get("weekdays", []))
            line = days + (" · " + it["courseTime"] if it.get("courseTime") else "")
            info_text = ft.Text(line, size=12, color="#A9B6BF", weight=ft.FontWeight.W_400, font_family=font)
        elif is_habit and it.get("reminderTime"):
            info_text = ft.Text(f"提醒：每天 {it['reminderTime']}", size=12, color="#A9B6BF", weight=ft.FontWeight.W_400, font_family=font)

        bc = state.btn_colors
        btns = []
        if is_limit:
            left, used, key, label, limit = limit_left(it)
            if limit == 0:
                # 0 次 = 破戒记录
                btns.append(make_button(
                    "记一次破戒" if used == 0 else f"又破戒了（{used} 次）",
                    "#C24A4A", lambda e, _id=it["id"]: use_limit(_id)))
                if used > 0:
                    btns.append(make_button(
                        "撤销一次", "#8B9AA3", lambda e, _id=it["id"]: undo_limit(_id)))
            elif left > 0:
                btns.append(make_button(
                    f"用掉 1 次（剩 {left}）", "#8B7BD8", lambda e, _id=it["id"]: use_limit(_id)))
            else:
                btns.append(make_button(
                    "额度已用完", "#C9D4DA", lambda e, _id=it["id"]: use_limit(_id)))
            if used > 0:
                btns.append(make_button("撤销一次", "#8B9AA3", lambda e, _id=it["id"]: undo_limit(_id)))
        elif is_habit:
            checkins = it.get("checkins", [])
            today = today_str()
            is_done = today in checkins
            btns.append(make_button(
                "✓ 已打卡" if is_done else "打卡",
                bc.get("checkin", "#5FC9A3"),
                lambda e, _id=it["id"]: toggle_checkin(_id),
            ))
        else:
            if not is_course:
                btns.append(make_button(
                    "完成",
                    bc.get("done", "#3EAE8A"),
                    lambda e, _id=it["id"]: _on_complete_click(_id),
                ))
        btns.append(make_button(
            "修改",
            bc.get("edit", "#5B9FE8"),
            lambda e, _it=it: open_editor(_it),
        ))
        btns.append(make_button(
            "删除",
            bc.get("del", "#E0778B"),
            lambda e, _id=it["id"]: _on_delete_click(_id),
        ))
        btns.append(make_button(
            "★" if it.get("pinned") else "☆",
            bc.get("pin", "#F0A05F") if it.get("pinned") else "#C9D4DA",
            lambda e, _id=it["id"]: toggle_pin(_id),
        ))
        buttons_row = ft.Row(btns, spacing=6, wrap=True)

        col_items = [tags_row, title_text]
        if info_text:
            col_items.append(info_text)
        if is_limit:
            col_items.append(build_limit_bar(it))
        col_items.append(buttons_row)

        card = ft.Container(
            content=ft.Column(col_items, spacing=8),
            bgcolor="#FFFFFF",
            border=ft.border.only(left=ft.BorderSide(4, accent_color)),
            border_radius=12,
            padding=ft.padding.only(left=16, right=14, top=14, bottom=14),
            data=it["id"],
            offset=ft.Offset(0, 0),
            opacity=1.0,
            animate_offset=ft.Animation(600, ft.AnimationCurve.EASE_IN),
            animate_opacity=ft.Animation(600, ft.AnimationCurve.EASE_OUT),
            animate_scale=ft.Animation(400, ft.AnimationCurve.EASE_OUT),
            animate_rotation=ft.Animation(900, ft.AnimationCurve.EASE_OUT),
        )
        return card

    def empty_view():
        font = ff()
        return ft.Container(
            content=ft.Column([
                ft.Icon(ft.icons.CHECK_CIRCLE_OUTLINE, size=80, color=THEMES[state.theme]["accent"]),
                ft.Text("这里还很安静", size=15, color="#8B9AA3", weight=ft.FontWeight.W_400, font_family=font),
                ft.Text("点击右下角的 + 添加第一个事项", size=13, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=16, alignment=ft.MainAxisAlignment.CENTER),
            alignment=ft.alignment.center,
            padding=ft.padding.only(top=120),
        )

    def render_cards():
        if view_state["mode"] == "matrix":
            render_matrix()
            return
        card_list.controls.clear()
        card_refs.clear()
        card_hosts.clear()
        items = sorted(state.items, key=lambda x: (not x.get("pinned", False), -x.get("createdAt", 0)))

        if not items:
            card_list.controls.append(empty_view())
        else:
            cols = current_cols()
            for i in range(0, len(items), cols):
                chunk = items[i:i + cols]
                row_controls = []
                for it in chunk:
                    c = build_card(it)
                    host = ft.Container(content=c, expand=1)
                    card_refs[it["id"]] = c
                    card_hosts[it["id"]] = host
                    row_controls.append(host)
                while len(row_controls) < cols:
                    row_controls.append(ft.Container(expand=1))
                card_list.controls.append(ft.Row(row_controls, spacing=12))

        subtitle.value = f"共 {len(items)} 个事项 · 轻轻推进" if items else "把要做的事，轻轻放下"
        subtitle.font_family = ff()
        safe_update()

    # ============================================================
    # 四象限视图：横轴=紧急与否，纵轴=重要与否
    # ============================================================
    def render_matrix():
        font = ff()

        def quadrant_cell(qk):
            q = QUADRANTS[qk]
            items = sorted(
                [x for x in state.items if quadrant_of(x) == qk],
                key=lambda x: (not x.get("pinned", False), -x.get("createdAt", 0)),
            )
            rows = []
            for it in items:
                t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
                rows.append(ft.Container(
                    content=ft.Row([
                        ft.Container(width=7, height=7, border_radius=4, bgcolor=t["color"]),
                        ft.Text(it["title"], size=12.5, color="#41525C", font_family=font,
                                expand=True, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                    ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    padding=ft.padding.symmetric(horizontal=10, vertical=8),
                    bgcolor="#FFFFFF", border_radius=10,
                    on_click=lambda e, _it=it: open_editor(_it), ink=True,
                ))
            if not items:
                rows.append(ft.Container(
                    content=ft.Text("暂无事项", size=11.5, color="#B6C2C9", font_family=font),
                    padding=10,
                ))
            return ft.Container(
                content=ft.Column([
                    ft.Row([
                        ft.Container(width=9, height=9, border_radius=5, bgcolor=q["color"]),
                        ft.Text(q["name"], size=12.5, weight=ft.FontWeight.W_700,
                                color=q["color"], font_family=font),
                        ft.Container(expand=True),
                        ft.Text(str(len(items)), size=11, color="#93A2AB", font_family=font),
                    ], spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    ft.Container(height=4),
                    ft.Column(rows, spacing=6, scroll=ft.ScrollMode.AUTO, expand=True),
                ], spacing=0, expand=True),
                bgcolor=q["bg"], border_radius=16, padding=12,
                expand=True,
            )

        matrix_host.content = ft.Column([
            ft.Row([quadrant_cell("q1"), quadrant_cell("q2")], spacing=10, expand=True),
            ft.Row([quadrant_cell("q3"), quadrant_cell("q4")], spacing=10, expand=True),
        ], spacing=10, expand=True)

        total = len(state.items)
        subtitle.value = f"四象限视图 · 共 {total} 个事项 · 点击条目可编辑" if total else "四象限视图 · 还没有事项，点右下角 + 添加"
        subtitle.font_family = ff()
        safe_update()

    def toggle_view():
        view_state["mode"] = "matrix" if view_state["mode"] == "list" else "list"
        rebuild_main_content()
        if view_state["mode"] == "matrix":
            render_matrix()
        else:
            render_cards()

    def refresh_one(item_id, silent=False):
        """只重建单张卡片：打卡/置顶等操作不再全量重绘整个列表"""
        host = card_hosts.get(item_id)
        it = None
        for x in state.items:
            if x["id"] == item_id:
                it = x
                break
        if host is None or it is None:
            render_cards()
            return
        c = build_card(it)
        host.content = c
        card_refs[item_id] = c
        if not silent:
            safe_update()

    # ============================================================
    # 动画
    # ============================================================
    def _on_complete_click(item_id):
        card = card_refs.get(item_id)
        if card:
            card.offset = ft.Offset(3, 0)
            card.opacity = 0
            safe_update()
        page.run_task(_complete_finalize, item_id)

    async def _complete_finalize(item_id):
        await asyncio.sleep(0.7)
        _finalize(item_id, "完成啦 ✓")

    def _on_delete_click(item_id):
        card = card_refs.get(item_id)
        if card:
            card.scale = ft.Scale(1.08)
            safe_update()
        page.run_task(_delete_split, item_id)

    async def _delete_split(item_id):
        await asyncio.sleep(0.35)
        card = card_refs.get(item_id)
        if not card:
            _finalize(item_id, "已删除")
            return
        page_width = get_win_size()[0]
        card_width = page_width - 32
        half_width = card_width / 2
        card_height = 130

        left_half = ft.Container(
            width=half_width, height=card_height, bgcolor="#FFFFFF",
            border_radius=ft.border_radius.only(top_left=12, bottom_left=12),
            offset=ft.Offset(0, 0), opacity=1.0, rotate=ft.Rotate(0),
            animate_offset=ft.Animation(900, ft.AnimationCurve.DECELERATE),
            animate_opacity=ft.Animation(900, ft.AnimationCurve.EASE_OUT),
            animate_rotation=ft.Animation(900, ft.AnimationCurve.EASE_OUT),
        )
        right_half = ft.Container(
            width=half_width, height=card_height, bgcolor="#FFFFFF",
            border_radius=ft.border_radius.only(top_right=12, bottom_right=12),
            offset=ft.Offset(0, 0), opacity=1.0, rotate=ft.Rotate(0),
            animate_offset=ft.Animation(900, ft.AnimationCurve.DECELERATE),
            animate_opacity=ft.Animation(900, ft.AnimationCurve.EASE_OUT),
            animate_rotation=ft.Animation(900, ft.AnimationCurve.EASE_OUT),
        )

        card.opacity = 0
        card.visible = False
        anim_layer.visible = True
        anim_layer.controls = [left_half, right_half]
        safe_update()

        await asyncio.sleep(0.05)
        left_half.offset = ft.Offset(-2.0, 0.6)
        left_half.opacity = 0
        left_half.rotate = ft.Rotate(-0.3)
        right_half.offset = ft.Offset(2.0, 0.6)
        right_half.opacity = 0
        right_half.rotate = ft.Rotate(0.3)
        safe_update()
        await asyncio.sleep(1.0)

        anim_layer.controls.clear()
        anim_layer.visible = False
        _finalize(item_id, "已删除")

    def _finalize(item_id, msg):
        idx = None
        for i, x in enumerate(state.items):
            if x["id"] == item_id:
                idx = i
                break
        if idx is None:
            return
        it = state.items.pop(idx)
        it["deletedAt"] = int(time.time() * 1000)
        state.trash.insert(0, it)
        if len(state.trash) > TRASH_LIMIT:
            state.trash = state.trash[:TRASH_LIMIT]
        state.save()
        with batch_update():
            render_cards()
        show_toast(msg)

    def toggle_pin(item_id):
        for it in state.items:
            if it["id"] == item_id:
                it["pinned"] = not it.get("pinned", False)
                state.save()
                # 置顶会改变排序，只能整列重排一次
                with batch_update():
                    render_cards()
                show_toast("已置顶" if it["pinned"] else "已取消置顶")
                return

    def toggle_checkin(item_id):
        for it in state.items:
            if it["id"] == item_id:
                if "checkins" not in it:
                    it["checkins"] = []
                today = today_str()
                if today in it["checkins"]:
                    it["checkins"].remove(today)
                    msg = "已取消打卡"
                else:
                    it["checkins"].append(today)
                    msg = "打卡成功 ✓"
                state.save()
                # 打卡只影响这一张卡片，只重绘它
                with batch_update():
                    refresh_one(item_id)
                show_toast(msg)
                return

    def use_limit(item_id):
        """用掉一次额度。超额时仍然记录，但明确提示「已经超了」。"""
        for it in state.items:
            if it["id"] == item_id:
                period = it.get("limitPeriod", "month")
                limit = int(it.get("limitCount", 1) or 0)
                usages = it.setdefault("limitUsages", {})
                if not isinstance(usages, dict):
                    usages = {}
                    it["limitUsages"] = usages
                key, label, _ = period_key(None, period)
                lst = usages.setdefault(key, [])
                if limit > 0 and len(lst) >= limit:
                    show_toast(f"{label}的额度已经用完了…真的要再来一次吗？")
                lst.append(int(time.time()))
                state.save()
                with batch_update():
                    refresh_one(item_id)
                if limit == 0:
                    show_toast(f"已记录一次破戒（{label}第 {len(lst)} 次）")
                else:
                    left = max(0, limit - len(lst))
                    if left == 0:
                        show_toast(f"{label}额度用完了，接下来要忍住呀")
                    else:
                        show_toast(f"已用掉 1 次，{label}还剩 {left} 次")
                return

    def undo_limit(item_id):
        """撤销最近一次使用（记错了可以用）。"""
        for it in state.items:
            if it["id"] == item_id:
                period = it.get("limitPeriod", "month")
                usages = it.get("limitUsages", {})
                if not isinstance(usages, dict):
                    return
                key, label, _ = period_key(None, period)
                lst = usages.get(key, [])
                if not lst:
                    show_toast(f"{label}还没有使用记录")
                    return
                lst.pop()
                state.save()
                with batch_update():
                    refresh_one(item_id)
                show_toast("已撤销一次")
                return

    def restore_item(item_id):
        idx = None
        for i, x in enumerate(state.trash):
            if x["id"] == item_id:
                idx = i
                break
        if idx is None:
            return
        item = state.trash.pop(idx)
        item.pop("deletedAt", None)
        item["pinned"] = False
        item["createdAt"] = int(time.time() * 1000)
        state.items.insert(0, item)
        state.save()
        with batch_update():
            render_cards()
            close_all_panels()
        show_toast("已恢复到列表")

    # ============================================================
    # 通用面板（单实例复用：竖屏底部滑出，横屏右侧滑出）
    # 旧实现每次打开都 new 一个 BottomSheet 塞进 page.overlay，
    # 用户点空白处关掉时服务端并不知道，浮层就一层层堆在 overlay 里，
    # 之后每次刷新都要把这一堆面板重新序列化一遍 —— 这就是“越加越卡”的根因。
    # 现在固定 3 个浮层控件，只切换内容与 visible/offset，永不追加。
    # ============================================================
    panel_backdrop = ft.Container(
        left=0, top=0, right=0, bottom=0,
        bgcolor=ft.colors.with_opacity(0.35, "#000000"),
        opacity=0, visible=False,
        animate_opacity=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
        on_click=lambda e: close_all_panels(),
    )

    panel_title_text = ft.Text("", size=19, weight=ft.FontWeight.W_700, color="#33454E", font_family=ff())
    panel_body = ft.Container(content=None, expand=True)

    panel_sheet = ft.Container(
        left=0, right=0, bottom=0, height=720,
        bgcolor="#FFFFFF",
        border_radius=ft.border_radius.only(top_left=28, top_right=28),
        padding=ft.padding.only(left=24, top=20, right=24, bottom=32),
        offset=ft.Offset(0, 1), visible=False,
        animate_offset=ft.Animation(260, ft.AnimationCurve.EASE_OUT),
        content=ft.Column([
            ft.Container(width=40, height=4, bgcolor="#E4EAEE", border_radius=4,
                         margin=ft.margin.only(bottom=16)),
            # 标题行带关闭按钮：竖屏也一定要有一个「能按到」的关掉入口
            ft.Row([
                panel_title_text,
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Icon(ft.icons.CLOSE, size=20, color="#93A2AB"),
                    width=36, height=36, border_radius=10,
                    bgcolor="#F5F8F9", alignment=ft.alignment.center,
                    on_click=lambda e: close_all_panels(), ink=True,
                ),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            panel_body,
        ], spacing=12, expand=True),
    )

    drawer_title_text = ft.Text("", size=19, weight=ft.FontWeight.W_700, color="#33454E", font_family=ff())
    drawer_body = ft.Container(content=None, expand=True)

    panel_drawer = ft.Container(
        width=420, right=0, top=0, bottom=0,
        bgcolor="#FFFFFF",
        border=ft.border.only(left=ft.BorderSide(1, "#E4EAEE")),
        padding=ft.padding.all(24),
        offset=ft.Offset(1, 0), visible=False,
        animate_offset=ft.Animation(260, ft.AnimationCurve.EASE_OUT),
        content=ft.Column([
            ft.Row([
                drawer_title_text,
                ft.Container(expand=True),
                ft.Container(content=ft.Icon(ft.icons.CLOSE, size=20, color="#93A2AB"),
                             padding=8, border_radius=8,
                             on_click=lambda e: close_all_panels(), ink=True),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=6),
            drawer_body,
        ], spacing=0, expand=True),
    )

    def _panel_animate_in(target):
        async def run():
            await asyncio.sleep(0.01)
            target.offset = ft.Offset(0, 0)
            panel_backdrop.opacity = 1
            safe_update()

        page.run_task(run)

    def close_all_panels():
        if panel_state["mode"] is None:
            # 已经关闭：只把状态摆正，不触发刷新（避免递归）
            panel_sheet.visible = False
            panel_drawer.visible = False
            panel_backdrop.visible = False
            panel_backdrop.opacity = 0
            panel_sheet.offset = ft.Offset(0, 1)
            panel_drawer.offset = ft.Offset(1, 0)
            return
        panel_state["mode"] = None
        panel_state["_hide_token"] = panel_state.get("_hide_token", 0) + 1
        token = panel_state["_hide_token"]
        panel_sheet.offset = ft.Offset(0, 1)
        panel_drawer.offset = ft.Offset(1, 0)
        panel_backdrop.opacity = 0
        safe_update()

        async def hide():
            await asyncio.sleep(0.3)
            # 用 token 判断：只有「最后一次关闭」且期间没重新打开才真正隐藏，
            # 避免快速开关时旧任务把刚打开的面板藏掉（这就是“关不掉/打不开”的来源）
            if panel_state["mode"] is not None or panel_state.get("_hide_token") != token:
                return
            panel_sheet.visible = False
            panel_drawer.visible = False
            panel_backdrop.visible = False
            safe_update()

        page.run_task(hide)

    def open_panel(title, body_builder):
        body = body_builder()
        panel_title_text.value = title
        panel_title_text.font_family = ff()
        drawer_title_text.value = title
        drawer_title_text.font_family = ff()
        if is_landscape():
            _open_drawer(body)
        else:
            _open_sheet(body)

    def _open_sheet(body):
        panel_state["mode"] = "sheet"
        panel_body.content = body
        drawer_body.content = None
        panel_drawer.visible = False
        w, h = get_win_size()
        # 竖屏：底部面板最多占 92% 屏高，保证顶部始终露出遮罩，
        # 用户永远能点空白处关掉，不会被满屏面板困住。
        try:
            h_int = int(h)
        except Exception:
            h_int = 800
        panel_sheet.height = max(320, min(760, int(h_int * 0.92)))
        panel_sheet.offset = ft.Offset(0, 1)
        panel_sheet.visible = True
        panel_backdrop.visible = True
        panel_backdrop.opacity = 0
        safe_update()
        _panel_animate_in(panel_sheet)

    def _open_drawer(body):
        panel_state["mode"] = "drawer"
        drawer_body.content = body
        panel_body.content = None
        panel_sheet.visible = False
        panel_drawer.offset = ft.Offset(1, 0)
        panel_drawer.visible = True
        panel_backdrop.visible = True
        panel_backdrop.opacity = 0
        safe_update()
        _panel_animate_in(panel_drawer)

    # ============================================================
    # 编辑表单
    # ============================================================
    form_state = {
        "id": None, "type": "todo", "mode": "duration",
        "unit": "day", "habitCat": "study", "weekdays": [], "tags": [],
        "prio": "q2",  # 四象限：q1 重要且紧急 / q2 重要不紧急 / q3 不重要但紧急 / q4 不重要不紧急
        "limitPeriod": "month",  # 约束周期：day / week / month
        "limitCount": 1,          # 每期最多几次（0 = 完全不碰）
        "picking": False,         # True = 正在「先选类型」这一步
    }

    f_title = ft.TextField(hint_text="想做什么呢…", max_length=40, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    f_reminder = ft.TextField(hint_text="08:00", width=170, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    f_course_time = ft.TextField(hint_text="09:00", width=170, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    f_num = ft.TextField(value="1", width=60, text_align=ft.TextAlign.CENTER, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    f_start = ft.TextField(hint_text="2026-01-01", border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    f_end = ft.TextField(hint_text="2026-01-01", border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")

    type_row = ft.Row(spacing=8, wrap=True)
    prio_grid = ft.Column(spacing=8)
    habit_row = ft.Row(spacing=8, wrap=True)
    unit_row = ft.Row(spacing=6)
    weekday_row = ft.Row(spacing=5)
    mode_row = ft.Row(spacing=4)
    tags_pick_row = ft.Row(spacing=8, wrap=True)

    habit_opts = ft.Column([], spacing=6, visible=False)
    course_opts = ft.Column([], spacing=6, visible=False)
    limit_opts = ft.Column([], spacing=6, visible=False)
    time_section = ft.Column([], spacing=6)
    dur_panel = ft.Column([], spacing=6)
    rng_panel = ft.Column([], spacing=6, visible=False)
    dur_hint = ft.Text("从今天开始，共 1 天", size=12, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=ff())
    limit_hint = ft.Text("每月最多 1 次", size=12, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=ff())

    def refresh_type_chips():
        font = ff()
        type_row.controls.clear()
        for k, v in TYPES.items():
            active = form_state["type"] == k
            type_row.controls.append(ft.Container(
                content=ft.Text(v["name"], size=13, color=v["color"] if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=9),
                bgcolor=v["bg"] if active else "#F5F8F9", border_radius=12,
                on_click=lambda e, _k=k: pick_type(_k), ink=True,
            ))
        safe_update()

    def pick_type(k):
        form_state["type"] = k
        refresh_type_chips()
        refresh_visibility()
        # 新建流程：选完类型就展开详细表单（类型本身已经确定）
        if form_state.get("picking"):
            form_state["picking"] = False
            open_panel("新建事项", build_editor_body)

    # ---------- 四象限优先级（2x2 网格）----------
    def refresh_prio_chips():
        font = ff()
        prio_grid.controls.clear()
        for r in (("q1", "q2"), ("q3", "q4")):
            cells = []
            for k in r:
                q = QUADRANTS[k]
                active = form_state["prio"] == k
                cells.append(ft.Container(
                    content=ft.Row([
                        ft.Container(width=9, height=9, border_radius=5,
                                     bgcolor=q["color"] if active else "#D5DDE2"),
                        ft.Text(q["name"], size=12.5, color=q["color"] if active else "#7D8D97",
                                weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_500,
                                font_family=font),
                    ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    padding=ft.padding.symmetric(horizontal=12, vertical=10),
                    bgcolor=q["bg"] if active else "#F7F9FA",
                    border_radius=12,
                    border=ft.border.all(1.5, q["color"]) if active else ft.border.all(1.5, "#ECF1F4"),
                    on_click=lambda e, _k=k: pick_prio(_k), ink=True,
                    expand=True,
                ))
            prio_grid.controls.append(ft.Row(cells, spacing=8))
        safe_update()

    def pick_prio(k):
        form_state["prio"] = k
        refresh_prio_chips()

    def refresh_habit_chips():
        font = ff()
        habit_row.controls.clear()
        for k, v in HABIT_CATS.items():
            active = form_state["habitCat"] == k
            habit_row.controls.append(ft.Container(
                content=ft.Text(v["name"], size=13, color=v["color"] if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=9),
                bgcolor=v["bg"] if active else "#F5F8F9", border_radius=12,
                on_click=lambda e, _k=k: pick_habit(_k), ink=True,
            ))
        safe_update()

    def pick_habit(k):
        form_state["habitCat"] = k
        refresh_habit_chips()

    # ---------- 约束类：周期 + 次数 ----------
    limit_period_row = ft.Row(spacing=8, wrap=True)
    limit_count_row = ft.Row(spacing=8, wrap=True)

    def refresh_limit_chips():
        font = ff()
        limit_period_row.controls.clear()
        for k, v in LIMIT_PERIODS.items():
            active = form_state["limitPeriod"] == k
            limit_period_row.controls.append(ft.Container(
                content=ft.Text(v["name"], size=13,
                                color=TYPES["limit"]["color"] if active else "#7D8D97",
                                weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500,
                                font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=9),
                bgcolor=TYPES["limit"]["bg"] if active else "#F5F8F9", border_radius=12,
                on_click=lambda e, _k=k: pick_limit_period(_k), ink=True,
            ))
        limit_count_row.controls.clear()
        for n in LIMIT_QUICK:
            active = form_state["limitCount"] == n
            label = "完全不做" if n == 0 else f"{n} 次"
            limit_count_row.controls.append(ft.Container(
                content=ft.Text(label, size=13,
                                color=TYPES["limit"]["color"] if active else "#7D8D97",
                                weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500,
                                font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=9),
                bgcolor=TYPES["limit"]["bg"] if active else "#F5F8F9", border_radius=12,
                on_click=lambda e, _k=n: pick_limit_count(_k), ink=True,
            ))
        safe_update()

    def pick_limit_period(k):
        form_state["limitPeriod"] = k
        refresh_limit_chips()
        update_limit_hint()

    def pick_limit_count(n):
        form_state["limitCount"] = n
        refresh_limit_chips()
        update_limit_hint()

    def update_limit_hint():
        n = form_state["limitCount"]
        p = LIMIT_PERIODS[form_state["limitPeriod"]]["name"]
        if n == 0:
            limit_hint.value = f"{p}一次都不做，破戒会被记下来"
        else:
            limit_hint.value = f"{p}最多 {n} 次，用掉一次点一次，额度用完就该忍住啦"
        limit_hint.font_family = ff()
        limit_hint.color = "#B6C2C9"
        safe_update()

    def refresh_unit_chips():
        font = ff()
        unit_row.controls.clear()
        for k, v in UNITS.items():
            active = form_state["unit"] == k
            unit_row.controls.append(ft.Container(
                content=ft.Text(v, size=14, color=THEMES[state.theme]["accent"] if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=12),
                bgcolor=THEMES[state.theme]["accent_soft"] if active else "#F5F8F9", border_radius=12,
                on_click=lambda e, _k=k: pick_unit(_k), ink=True,
            ))
        safe_update()

    def pick_unit(k):
        form_state["unit"] = k
        refresh_unit_chips()
        update_dur_hint()

    def refresh_mode_chips():
        font = ff()
        mode_row.controls.clear()
        for k, name in [("duration", "持续时间"), ("range", "起止时间")]:
            active = form_state["mode"] == k
            mode_row.controls.append(ft.Container(
                content=ft.Text(name, size=13, color=THEMES[state.theme]["accent"] if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=14, vertical=10),
                bgcolor="#FFFFFF" if active else "#F5F8F9", border_radius=10,
                on_click=lambda e, _k=k: pick_mode(_k), ink=True,
            ))
        safe_update()

    def pick_mode(k):
        form_state["mode"] = k
        refresh_mode_chips()
        refresh_visibility()

    def refresh_weekday_chips():
        font = ff()
        weekday_row.controls.clear()
        for i in range(1, 8):
            active = i in form_state["weekdays"]
            weekday_row.controls.append(ft.Container(
                content=ft.Text(WSHORT[i], size=13, color=THEMES[state.theme]["accent"] if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                padding=ft.padding.symmetric(horizontal=10, vertical=11),
                bgcolor=THEMES[state.theme]["accent_soft"] if active else "#F5F8F9", border_radius=10,
                on_click=lambda e, _i=i: toggle_weekday(_i), ink=True,
            ))
        safe_update()

    def toggle_weekday(i):
        if i in form_state["weekdays"]:
            form_state["weekdays"].remove(i)
        else:
            form_state["weekdays"].append(i)
        form_state["weekdays"].sort()
        refresh_weekday_chips()

    def refresh_tags_pick():
        font = ff()
        tags_pick_row.controls.clear()
        if not state.tags:
            tags_pick_row.controls.append(ft.Text("还没有标签", size=12, color="#C3CDD3", font_family=font))
        else:
            for tag in state.tags:
                active = tag["id"] in form_state["tags"]
                tags_pick_row.controls.append(ft.Container(
                    content=ft.Text(tag["name"], size=13, color="#FFFFFF" if active else "#7D8D97", weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500, font_family=font),
                    padding=ft.padding.symmetric(horizontal=13, vertical=8),
                    bgcolor=tag["color"] if active else "#F5F8F9", border_radius=12,
                    on_click=lambda e, _id=tag["id"]: toggle_tag_pick(_id), ink=True,
                ))
        safe_update()

    def toggle_tag_pick(tid):
        if tid in form_state["tags"]:
            form_state["tags"].remove(tid)
        else:
            form_state["tags"].append(tid)
        refresh_tags_pick()

    def update_dur_hint():
        try:
            n = max(1, int(f_num.value or 1))
        except ValueError:
            n = 1
        end = add_duration(today_str(), n, form_state["unit"])
        dur_hint.value = f"从今天开始，共 {n} {UNITS[form_state['unit']]}，至 {end} 结束"
        dur_hint.font_family = ff()
        safe_update()

    def refresh_visibility():
        is_habit = form_state["type"] == "habit"
        is_course = form_state["type"] == "course"
        is_limit = form_state["type"] == "limit"
        habit_opts.visible = is_habit
        course_opts.visible = is_course
        limit_opts.visible = is_limit
        time_section.visible = not (is_habit or is_course or is_limit)
        if is_limit:
            update_limit_hint()
        if not (is_habit or is_course or is_limit):
            if form_state["mode"] == "duration":
                dur_panel.visible = True
                rng_panel.visible = False
                update_dur_hint()
            else:
                dur_panel.visible = False
                rng_panel.visible = True
        safe_update()

    def rebuild_form_sections():
        font = ff()
        habit_opts.controls = [
            ft.Text("习惯分类", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            habit_row,
            ft.Text("每日提醒时间（可选）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            f_reminder,
        ]
        course_opts.controls = [
            ft.Text("上课时间（周几）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            weekday_row,
            ft.Text("上课时间点（可选）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            f_course_time,
        ]
        limit_opts.controls = [
            ft.Text("多久一次约束", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            limit_period_row,
            ft.Text("这个周期内最多几次", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            limit_count_row,
            limit_hint,
        ]
        dur_panel.controls = [ft.Row([f_num, unit_row], spacing=8), dur_hint]
        rng_panel.controls = [
            ft.Row([
                ft.Column([ft.Text("开始时间", size=11, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font), f_start], spacing=4, expand=True),
                ft.Column([ft.Text("截止时间", size=11, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font), f_end], spacing=4, expand=True),
            ], spacing=12),
        ]
        time_section.controls = [
            ft.Text("时间设定（二选一）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            ft.Container(content=mode_row, bgcolor="#F5F8F9", border_radius=12, padding=4),
            dur_panel, rng_panel,
        ]

    rebuild_form_sections()

    # 编辑器窗体只创建一次，之后反复复用（不再每次 new 一个 BottomSheet）
    editor_body = ft.Column([], spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    save_btn = ft.Container(
        content=ft.Text("保 存", size=15, weight=ft.FontWeight.W_700, color="#FFFFFF",
                        text_align=ft.TextAlign.CENTER, font_family=ff()),
        bgcolor=THEMES[state.theme]["primary"],
        border_radius=16, padding=ft.padding.symmetric(vertical=15),
        alignment=ft.alignment.center, on_click=lambda e: save_form(), ink=True,
    )

    def build_editor_body():
        font = ff()
        save_btn.content.font_family = font
        save_btn.bgcolor = THEMES[state.theme]["primary"]
        is_limit = form_state["type"] == "limit"
        is_habit = form_state["type"] == "habit"
        is_course = form_state["type"] == "course"
        tinfo = TYPES.get(form_state["type"], TYPES["todo"])

        # 已选类型：显示成一行「当前类型」，点「换」回到类型选择
        type_bar = ft.Container(
            content=ft.Row([
                ft.Container(width=8, height=8, border_radius=4, bgcolor=tinfo["color"]),
                ft.Text(tinfo["name"], size=13, color=tinfo["color"],
                        weight=ft.FontWeight.W_700, font_family=font),
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Text("更换", size=12.5, color="#7D8D97",
                                    weight=ft.FontWeight.W_500, font_family=font),
                    padding=ft.padding.symmetric(horizontal=10, vertical=5),
                    border_radius=8, bgcolor="#F5F8F9",
                    on_click=lambda e: back_to_type_pick(), ink=True,
                ),
            ], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            padding=ft.padding.symmetric(horizontal=12, vertical=10),
            bgcolor=tinfo["bg"], border_radius=12,
        )

        # 优先级：只有「待办/比赛/纪念日/约束」这类才有意义，习惯和课程默认不显示也能改
        sections = [
            ft.Text("事项名称", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            f_title,
            ft.Text("类型", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            type_bar,
        ]
        if form_state["type"] in ("habit", "course", "limit"):
            # 这几类有自己专属的设定，优先级仍可调，但放后面
            sections += [habit_opts, course_opts, limit_opts, time_section]
            sections += [
                ft.Text("优先级（可选）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
                prio_grid,
            ]
        else:
            sections += [
                ft.Text("优先级（重要 × 紧急）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
                prio_grid,
                time_section,
            ]
        sections += [
            ft.Text("自定义标签（可选）", size=12.5, color="#93A2AB", weight=ft.FontWeight.W_500, font_family=font),
            tags_pick_row,
            ft.Container(height=10),
            save_btn,
        ]
        editor_body.controls = sections
        return editor_body

    def build_type_pick_body():
        """第一步：只让用户选类型，选完再展开详细表单。"""
        font = ff()
        cards = []
        desc = {
            "todo": "一次性的待办事项，做完就打勾",
            "habit": "每天要做的习惯，可以打卡",
            "limit": "每月/每周最多几次，比如只喝 1 次奶茶",
            "course": "每周固定时间的课程",
            "contest": "有起止时间的比赛/项目",
            "anniversary": "纪念日，看还剩多少天",
        }
        for k, v in TYPES.items():
            cards.append(ft.Container(
                content=ft.Row([
                    ft.Container(width=10, height=34, border_radius=6, bgcolor=v["color"]),
                    ft.Column([
                        ft.Text(v["name"], size=15, weight=ft.FontWeight.W_700,
                                color="#33454E", font_family=font),
                        ft.Text(desc.get(k, ""), size=11.5, color="#93A2AB",
                                weight=ft.FontWeight.W_400, font_family=font),
                    ], spacing=2, expand=True),
                    ft.Icon(ft.icons.CHEVRON_RIGHT, size=18, color="#C3CDD3"),
                ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=14, vertical=12),
                bgcolor=v["bg"], border_radius=14,
                on_click=lambda e, _k=k: choose_type(_k), ink=True,
            ))
        return ft.Column([
            ft.Text("要记一件什么事？", size=13, color="#93A2AB",
                    weight=ft.FontWeight.W_500, font_family=font),
            ft.Column(cards, spacing=8),
        ], spacing=12, scroll=ft.ScrollMode.AUTO)

    def back_to_type_pick():
        form_state["picking"] = True
        open_panel("新建事项", build_type_pick_body)

    def choose_type(k):
        form_state["type"] = k
        form_state["picking"] = False
        with batch_update():
            refresh_type_chips()
            refresh_visibility()
            rebuild_form_sections()
        open_panel("新建事项", build_editor_body)

    def close_editor_sheet():
        close_all_panels()

    def open_editor(item=None):
        if item:
            form_state["id"] = item["id"]
            form_state["type"] = item.get("type", "todo")
            form_state["unit"] = item.get("durationUnit", "day")
            form_state["habitCat"] = item.get("habitCategory", "study")
            form_state["weekdays"] = list(item.get("weekdays", []))
            form_state["tags"] = list(item.get("tags", []))
            form_state["prio"] = quadrant_of(item)
            form_state["limitPeriod"] = item.get("limitPeriod", "month")
            try:
                form_state["limitCount"] = int(item.get("limitCount", 1))
            except Exception:
                form_state["limitCount"] = 1
            form_state["mode"] = "duration" if item.get("durationUnit") else "range"
            f_title.value = item.get("title", "")
            f_num.value = str(item.get("durationNum", 1))
            f_reminder.value = item.get("reminderTime", "")
            f_course_time.value = item.get("courseTime", "")
            f_start.value = item.get("start", "") or today_str()
            f_end.value = item.get("end", "") or today_str()
        else:
            form_state["id"] = None
            form_state["type"] = "todo"
            form_state["unit"] = "day"
            form_state["habitCat"] = "study"
            form_state["weekdays"] = []
            form_state["tags"] = []
            form_state["prio"] = "q2"
            form_state["limitPeriod"] = "month"
            form_state["limitCount"] = 1
            form_state["mode"] = "duration"
            f_title.value = ""
            f_num.value = "1"
            f_reminder.value = ""
            f_course_time.value = ""
            f_start.value = today_str()
            f_end.value = today_str()

        # 这里的一堆 refresh 全部合并成一次刷新，避免打开面板时打好几次 IPC
        with batch_update():
            refresh_type_chips()
            refresh_prio_chips()
            refresh_habit_chips()
            refresh_limit_chips()
            refresh_unit_chips()
            refresh_mode_chips()
            refresh_weekday_chips()
            refresh_tags_pick()
            refresh_visibility()
            rebuild_form_sections()

        if item:
            # 改已有事项：类型早就定了，直接进表单
            form_state["picking"] = False
            open_panel("修改事项", build_editor_body)
        else:
            # 新建：先选类型，选完再展开详细表单
            form_state["picking"] = True
            open_panel("新建事项", build_type_pick_body)

    def save_form():
        title = (f_title.value or "").strip()
        if not title:
            show_toast("先给这件事起个名字吧")
            return

        is_habit = form_state["type"] == "habit"
        is_course = form_state["type"] == "course"
        is_limit = form_state["type"] == "limit"

        data = {"title": title, "type": form_state["type"], "tags": list(form_state["tags"])}
        pq = QUADRANTS.get(form_state["prio"], QUADRANTS["q2"])
        data["important"] = pq["important"]
        data["urgent"] = pq["urgent"]

        if is_limit:
            data["limitPeriod"] = form_state["limitPeriod"]
            data["limitCount"] = int(form_state["limitCount"])
            data["start"] = ""
            data["end"] = ""
            data["durationNum"] = 0
            data["durationUnit"] = ""
        elif is_habit:
            data["habitCategory"] = form_state["habitCat"]
            data["reminderTime"] = f_reminder.value or ""
            data["start"] = ""
            data["end"] = ""
        elif is_course:
            if not form_state["weekdays"]:
                show_toast("请至少选择一个上课的星期")
                return
            data["weekdays"] = list(form_state["weekdays"])
            data["courseTime"] = f_course_time.value or ""
            data["start"] = ""
            data["end"] = ""
        else:
            if form_state["mode"] == "duration":
                try:
                    n = max(1, int(f_num.value or 1))
                except ValueError:
                    n = 1
                data["start"] = today_str()
                data["end"] = add_duration(today_str(), n, form_state["unit"])
                data["durationNum"] = n
                data["durationUnit"] = form_state["unit"]
            else:
                s = (f_start.value or "").strip()
                e = (f_end.value or "").strip()
                if not s or not e:
                    show_toast("请填写开始和截止时间")
                    return
                data["start"] = s
                data["end"] = e
                data["durationNum"] = 0
                data["durationUnit"] = ""

        if form_state["id"]:
            for it in state.items:
                if it["id"] == form_state["id"]:
                    it.update(data)
                    if is_habit and "checkins" not in it:
                        it["checkins"] = []
                    if not is_habit:
                        it.pop("checkins", None)
                    if is_limit:
                        it.setdefault("limitUsages", {})
                        if not isinstance(it.get("limitUsages"), dict):
                            it["limitUsages"] = {}
                    else:
                        it.pop("limitUsages", None)
                    break
        else:
            new_item = {"id": uid(), "pinned": False, "createdAt": int(time.time() * 1000)}
            new_item.update(data)
            if is_habit:
                new_item["checkins"] = []
            if is_limit:
                new_item["limitUsages"] = {}
            state.items.insert(0, new_item)

        state.save()
        # 关闭面板 + 重绘列表 + toast 合并成一次刷新
        with batch_update():
            close_all_panels()
            render_cards()
        show_toast("已保存修改 ✓" if form_state["id"] else "已添加 ✓")

    # ============================================================
    # 面板内容
    # ============================================================
    theme_grid = ft.Row(spacing=10, wrap=True)
    tag_list_control = ft.Column(spacing=6)

    new_tag_name = ft.TextField(
        hint_text="新标签名", width=170, height=44, border_radius=10,
        bgcolor="#FFFFFF", border_color="#D8E0E5", focused_border_color=THEMES[state.theme]["accent"],
        border=ft.InputBorder.OUTLINE, text_size=14, hint_style=ft.TextStyle(size=13, color="#B6C2C9"),
        content_padding=ft.padding.symmetric(horizontal=14, vertical=10),
    )
    new_tag_color = ft.Container(width=44, height=44, bgcolor=TAG_COLORS[0], border_radius=10, border=ft.border.all(1.5, "#D8E0E5"))
    tag_color_picker = ft.Row(spacing=8, wrap=True, visible=False)
    tag_current_color = {"c": TAG_COLORS[0]}

    btn_color_section = ft.Column([], spacing=8)
    btn_color_picker_row = ft.Row(spacing=8, wrap=True, visible=False)
    btn_picker_editing = {"key": None}

    font_grid = ft.Row(spacing=10, wrap=True)
    grid_cols_row = ft.Row(spacing=10, wrap=True)

    def refresh_theme_grid():
        font = ff()
        theme_grid.controls.clear()
        for k, v in THEMES.items():
            active = state.theme == k
            theme_grid.controls.append(ft.Container(
                content=ft.Column([
                    ft.Container(width=36, height=36, border_radius=18, gradient=ft.LinearGradient(colors=[v["primary"], v["primary2"]], begin=ft.alignment.top_left, end=ft.alignment.bottom_right)),
                    ft.Text(v["name"], size=11.5, color="#33454E" if active else "#5C6E78", weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_500, text_align=ft.TextAlign.CENTER, font_family=font),
                ], spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=6, vertical=10),
                bgcolor="#FFFFFF" if active else "#F8FBFC",
                border=ft.border.all(2, "#33454E" if active else "#F8FBFC"),
                border_radius=12, width=90,
                on_click=lambda e, _k=k: switch_theme(_k), ink=True,
            ))
        safe_update()

    def switch_theme(k):
        state.theme = k
        page.bgcolor = THEMES[k]["bg"]
        state.save()
        refresh_theme_grid()
        render_cards()
        show_toast(f"已切换到「{THEMES[k]['name']}」")

    def refresh_font_grid():
        font_grid.controls.clear()
        for k, v in FONT_PRESETS.items():
            active = state.font == k
            family = v["family"] or "System"
            font_grid.controls.append(ft.Container(
                content=ft.Text(v["name"], size=12, color="#33454E" if active else "#5C6E78", weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_500, text_align=ft.TextAlign.CENTER, font_family=family),
                padding=ft.padding.symmetric(horizontal=10, vertical=12),
                bgcolor="#FFFFFF" if active else "#F8FBFC",
                border=ft.border.all(2, "#33454E" if active else "#F8FBFC"),
                border_radius=12,
                on_click=lambda e, _k=k: switch_font(_k), ink=True,
            ))
        safe_update()

    def switch_font(k):
        state.font = k
        state.save()
        refresh_font_grid()
        refresh_theme_grid()
        refresh_tag_list()
        refresh_btn_colors()
        refresh_grid_cols()
        render_cards()
        rebuild_main_content()
        show_toast(f"已切换到「{FONT_PRESETS[k]['name']}」")

    def refresh_grid_cols():
        font = ff()
        grid_cols_row.controls.clear()
        for n in [1, 2, 3, 4]:
            active = state.grid_cols == n
            grid_cols_row.controls.append(ft.Container(
                content=ft.Column([
                    ft.Text(f"{n}", size=20, weight=ft.FontWeight.W_700, color="#33454E" if active else "#5C6E78", text_align=ft.TextAlign.CENTER, font_family=font),
                    ft.Text("列", size=11, color="#5C6E78" if active else "#B6C2C9", weight=ft.FontWeight.W_500, text_align=ft.TextAlign.CENTER, font_family=font),
                ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=16, vertical=10),
                bgcolor="#FFFFFF" if active else "#F8FBFC",
                border=ft.border.all(2, THEMES[state.theme]["accent"] if active else "#F8FBFC"),
                border_radius=12,
                on_click=lambda e, _n=n: switch_grid_cols(_n), ink=True,
            ))
        safe_update()

    def switch_grid_cols(n):
        state.grid_cols = n
        state.save()
        refresh_grid_cols()
        render_cards()
        show_toast(f"横屏时每行显示 {n} 个")

    BTN_LABELS = {
        "done": "完成按钮", "edit": "修改按钮", "del": "删除按钮", "pin": "置顶按钮", "checkin": "打卡按钮",
    }

    def refresh_btn_colors():
        font = ff()
        btn_color_section.controls.clear()
        for key, label in BTN_LABELS.items():
            color = state.btn_colors.get(key, DEFAULT_BTN_COLORS[key])
            change_btn = ft.Container(
                content=ft.Text("改色", size=13, color=THEMES[state.theme]["accent"], weight=ft.FontWeight.W_700, font_family=font),
                padding=ft.padding.symmetric(horizontal=10, vertical=6),
                border_radius=8, bgcolor="#F5F8F9",
                on_click=lambda e, _k=key: open_btn_color_picker(_k), ink=True,
            )
            btn_color_section.controls.append(ft.Container(
                content=ft.Row([
                    ft.Container(width=24, height=24, border_radius=12, bgcolor=color),
                    ft.Text(label, size=13.5, color="#5C6E78", expand=True, weight=ft.FontWeight.W_400, font_family=font),
                    change_btn,
                ], spacing=10),
                padding=ft.padding.symmetric(vertical=4, horizontal=4),
            ))
        safe_update()

    def open_btn_color_picker(key):
        btn_picker_editing["key"] = key
        btn_color_picker_row.visible = True
        btn_color_picker_row.controls.clear()
        current = state.btn_colors.get(key, DEFAULT_BTN_COLORS[key])
        for c in BUTTON_COLORS:
            active = c.upper() == current.upper()
            btn_color_picker_row.controls.append(ft.Container(
                width=32, height=32, border_radius=16, bgcolor=c,
                border=ft.border.all(2, "#33454E" if active else "#FFFFFF"),
                on_click=lambda e, _c=c: pick_btn_color(_c), ink=True,
            ))
        safe_update()

    def pick_btn_color(c):
        key = btn_picker_editing["key"]
        if key:
            state.btn_colors[key] = c
            state.save()
            refresh_btn_colors()
            render_cards()
            show_toast(f"已设置「{BTN_LABELS[key]}」颜色")
        btn_color_picker_row.visible = False
        safe_update()

    def refresh_tag_list():
        font = ff()
        tag_list_control.controls.clear()
        if not state.tags:
            tag_list_control.controls.append(ft.Text("还没有标签，在下方添加一个吧", size=12.5, color="#C3CDD3", weight=ft.FontWeight.W_400, font_family=font))
        else:
            for tag in state.tags:
                del_btn = ft.Container(
                    content=ft.Text("✕", size=14, color="#C9D4DA", weight=ft.FontWeight.W_700, font_family=font),
                    padding=ft.padding.symmetric(horizontal=8, vertical=4), border_radius=8,
                    on_click=lambda e, _id=tag["id"]: remove_tag(_id), ink=True,
                )
                tag_list_control.controls.append(ft.Container(
                    content=ft.Row([
                        ft.Container(width=10, height=10, border_radius=5, bgcolor=tag["color"]),
                        ft.Text(tag["name"], size=13.5, color="#5C6E78", expand=True, weight=ft.FontWeight.W_400, font_family=font),
                        del_btn,
                    ], spacing=10),
                    padding=ft.padding.symmetric(vertical=4, horizontal=4),
                ))
        safe_update()

    def remove_tag(tid):
        state.tags = [t for t in state.tags if t["id"] != tid]
        for it in state.items:
            if "tags" in it:
                it["tags"] = [x for x in it["tags"] if x != tid]
        state.save()
        refresh_tag_list()
        render_cards()
        show_toast("标签已删除")

    def toggle_tag_color_picker(e):
        tag_color_picker.visible = not tag_color_picker.visible
        if tag_color_picker.visible:
            tag_color_picker.controls.clear()
            for c in TAG_COLORS:
                active = c.upper() == tag_current_color["c"].upper()
                tag_color_picker.controls.append(ft.Container(
                    width=32, height=32, border_radius=16, bgcolor=c,
                    border=ft.border.all(2, "#33454E" if active else "#FFFFFF"),
                    on_click=lambda e, _c=c: pick_tag_color(_c), ink=True,
                ))
        safe_update()

    def pick_tag_color(c):
        tag_current_color["c"] = c
        new_tag_color.bgcolor = c
        tag_color_picker.controls.clear()
        for cc in TAG_COLORS:
            active = cc.upper() == c.upper()
            tag_color_picker.controls.append(ft.Container(
                width=32, height=32, border_radius=16, bgcolor=cc,
                border=ft.border.all(2, "#33454E" if active else "#FFFFFF"),
                on_click=lambda e, _cc=cc: pick_tag_color(_cc), ink=True,
            ))
        safe_update()

    def add_new_tag(e):
        name = (new_tag_name.value or "").strip()
        if not name:
            show_toast("请输入标签名")
            return
        if len(state.tags) >= 15:
            show_toast("最多 15 个标签")
            return
        if any(t["name"] == name for t in state.tags):
            show_toast("已有同名标签")
            return
        state.tags.append({"id": f"t{int(time.time() * 1000)}", "name": name, "color": tag_current_color["c"]})
        new_tag_name.value = ""
        state.save()
        refresh_tag_list()
        render_cards()
        show_toast(f"已添加「{name}」")

    def build_settings_body():
        refresh_theme_grid()
        refresh_tag_list()
        refresh_btn_colors()
        refresh_font_grid()
        refresh_grid_cols()
        btn_color_picker_row.visible = False
        tag_color_picker.visible = False

        new_tag_name.border_color = "#D8E0E5"
        new_tag_name.focused_border_color = THEMES[state.theme]["accent"]

        font = ff()

        add_tag_btn = ft.Container(
            content=ft.Text("添加", size=14, weight=ft.FontWeight.W_700, color="#FFFFFF", font_family=font),
            bgcolor=THEMES[state.theme]["primary"],
            padding=ft.padding.symmetric(horizontal=18, vertical=12), border_radius=10,
            on_click=add_new_tag, ink=True,
        )

        return ft.Column([
            ft.Text("卡片排列（横屏时生效）", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Text("竖屏始终保持 1 列", size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            grid_cols_row,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("字体", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            font_grid,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("界面颜色", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            theme_grid,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("按钮颜色", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Container(content=btn_color_section, bgcolor="#F8FBFC", border_radius=12, padding=ft.padding.symmetric(horizontal=14, vertical=6)),
            btn_color_picker_row,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("我的标签", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Container(content=tag_list_control, bgcolor="#F8FBFC", border_radius=12, padding=ft.padding.symmetric(horizontal=14, vertical=4)),
            ft.Row([new_tag_name, ft.Container(content=new_tag_color, on_click=toggle_tag_color_picker, ink=True), add_tag_btn], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            tag_color_picker,
        ], spacing=10, scroll=ft.ScrollMode.AUTO)

    export_field = ft.TextField(multiline=True, min_lines=5, max_lines=8, read_only=True, text_size=11, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")
    import_field = ft.TextField(multiline=True, min_lines=4, max_lines=6, hint_text="把备份文本粘贴到这里…", text_size=11, border_radius=12, bgcolor="#FAFCFD", border_color="#EDF1F3")

    def export_data(e):
        data = {"app": "轻记", "version": 25, "exportedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "data": state.to_dict()}
        export_field.value = json.dumps(data, ensure_ascii=False, indent=2)
        safe_update()
        show_toast("已生成，可长按全选复制")

    def import_data(e):
        raw = (import_field.value or "").strip()
        if not raw:
            show_toast("请先粘贴备份文本")
            return
        try:
            parsed = json.loads(raw)
            data = parsed.get("data", parsed)
            if not isinstance(data, dict) or "items" not in data:
                raise ValueError("格式不正确")
            state.items = data.get("items", [])
            state.trash = data.get("trash", [])[:TRASH_LIMIT]
            state.tags = data.get("tags", [])
            state.theme = data.get("theme", "mint")
            bc = data.get("btn_colors") or {}
            state.btn_colors = dict(DEFAULT_BTN_COLORS)
            state.btn_colors.update(bc)
            f = data.get("font", "system")
            if f not in FONT_PRESETS:
                f = "system"
            state.font = f
            gc = data.get("grid_cols", 1)
            try:
                gc = int(gc)
            except Exception:
                gc = 1
            if gc < 1 or gc > 4:
                gc = 1
            state.grid_cols = gc
            state.save()
            page.bgcolor = THEMES[state.theme]["bg"]
            render_cards()
            close_all_panels()
            show_toast("导入成功 ✓")
        except Exception:
            show_toast("备份文本格式不正确")

    def build_storage_body():
        font = ff()

        def _backup_json():
            data = {"app": "轻记", "version": 25,
                    "exportedAt": time.strftime("%Y-%m-%d %H:%M:%S"), "data": state.to_dict()}
            return json.dumps(data, ensure_ascii=False, indent=2)

        def _grant(e):
            ok, st = request_storage_permission_sync(storage_handler)
            if ok:
                show_toast("储存权限已开启 ✓")
            elif st == "unsupported":
                show_toast("当前平台无需申请权限")
            elif st == ft.PermissionStatus.PERMANENTLY_DENIED:
                show_toast("已跳到系统设置，把 存储 权限打开吧")
            else:
                show_toast("没权限也能用，只是文件导出会受限")
            try:
                open_panel("存储", build_storage_body)
            except Exception:
                pass

        def _open_settings(e):
            if open_app_settings(storage_handler):
                show_toast("已打开系统设置，把 存储 权限打开吧")
            else:
                show_toast("请到 设置 → 应用 → 轻记 → 权限 里开启")

        def _pick_backup_file():
            """用系统文件选择器挑一个 .json 备份，读进文本框。"""
            if file_picker is None:
                show_toast("当前平台不支持选择文件")
                return

            def _on_result(e):
                files = getattr(e, "files", None)
                if not files:
                    return
                try:
                    with open(files[0].path, "r", encoding="utf-8") as f:
                        import_field.value = f.read()
                    safe_update()
                    show_toast(f"已读取 {files[0].name}，点“导入恢复”")
                except Exception as ex:
                    print(f"读取备份文件失败: {ex}")
                    show_toast("这个文件读不了")

            file_picker.on_result = _on_result
            try:
                file_picker.pick_files(dialog_title="选择轻记备份", allow_multiple=False,
                                       allowed_extensions=["json"])
            except Exception as ex:
                print(f"打开文件选择器失败: {ex}")
                show_toast("打不开文件选择器")

        def _save_file(e):
            payload = _backup_json()
            export_field.value = payload
            safe_update()
            name = "轻记备份_" + time.strftime("%Y%m%d_%H%M%S") + ".json"
            if file_picker is not None:
                def _on_result(ev):
                    path = getattr(ev, "path", None)
                    if not path:
                        return
                    try:
                        with open(path, "w", encoding="utf-8") as f:
                            f.write(payload)
                        show_toast(f"备份已保存：{Path(path).name}")
                    except Exception as ex:
                        print(f"写备份文件失败: {ex}")
                        show_toast("保存失败，可复制下方文本备份")

                file_picker.on_result = _on_result
                try:
                    file_picker.save_file(dialog_title="保存轻记备份", file_name=name,
                                          allowed_extensions=["json"])
                    return
                except Exception as ex:
                    print(f"打开保存对话框失败: {ex}")
            path = write_backup_file(payload)
            if path:
                show_toast(f"已保存到：{path}")
            else:
                show_toast("导出失败，可复制下方文本备份")

        copy_btn = ft.Container(
            content=ft.Text("复制备份", size=13, weight=ft.FontWeight.W_700, color="#FFFFFF", text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["primary"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=export_data, ink=True,
        )
        import_btn = ft.Container(
            content=ft.Text("导入恢复", size=13, weight=ft.FontWeight.W_700, color="#FFFFFF", text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["primary"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=import_data, ink=True,
        )
        perm_btn = ft.Container(
            content=ft.Text("申请储存权限", size=13, weight=ft.FontWeight.W_700, color=THEMES[state.theme]["accent"], text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["accent_soft"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=_grant, ink=True,
        )
        settings_btn = ft.Container(
            content=ft.Text("去系统设置授权", size=13, weight=ft.FontWeight.W_700, color=THEMES[state.theme]["accent"], text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["accent_soft"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=_open_settings, ink=True,
        )
        file_btn = ft.Container(
            content=ft.Text("导出备份文件", size=13, weight=ft.FontWeight.W_700, color="#FFFFFF", text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["primary2"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=_save_file, ink=True,
        )
        load_btn = ft.Container(
            content=ft.Text("从文件读取备份", size=13, weight=ft.FontWeight.W_700, color=THEMES[state.theme]["accent"], text_align=ft.TextAlign.CENTER, font_family=font),
            bgcolor=THEMES[state.theme]["accent_soft"], padding=ft.padding.symmetric(vertical=12),
            border_radius=12, alignment=ft.alignment.center, on_click=lambda e: _pick_backup_file(), ink=True,
        )

        path_str = str(DATA_FILE)
        info_box = ft.Container(
            content=ft.Column([
                ft.Row([
                    ft.Icon(ft.icons.FOLDER_OUTLINED, size=18, color=THEMES[state.theme]["accent"]),
                    ft.Text("数据存储位置", size=13.5, weight=ft.FontWeight.W_700, color=THEMES[state.theme]["accent"], font_family=font),
                ], spacing=8),
                ft.Text(path_str, size=11.5, color="#5BB99A", weight=ft.FontWeight.W_400, font_family=font, selectable=True),
                ft.Text("此文件会自动保存每次修改，无需任何权限，退出应用不会丢失。", size=11.5, color="#5BB99A", weight=ft.FontWeight.W_400, font_family=font),
            ], spacing=6),
            bgcolor=THEMES[state.theme]["accent_soft"], border_radius=14, padding=14,
        )

        perm_state = "unsupported"
        try:
            perm_state = storage_permission_state(storage_handler)
        except Exception as ex:
            print(f"查询储存权限失败: {ex}")
        if perm_state == "granted":
            perm_row = ft.Row([
                ft.Icon(ft.icons.CHECK_CIRCLE_OUTLINE, size=16, color=THEMES[state.theme]["accent"]),
                ft.Text("储存权限已授权", size=12, color=THEMES[state.theme]["accent"], font_family=font),
            ], spacing=6)
        elif perm_state == "unsupported":
            perm_row = ft.Text("当前平台不用额外授权，数据直接存在应用目录里。",
                               size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font)
        else:
            perm_row = ft.Row([perm_btn, settings_btn], spacing=10)

        return ft.Column([
            info_box,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("储存权限", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Text("授权后可以把备份写进手机存储，换机、重装都不会丢。", size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            perm_row,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("导出备份文件", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Text("生成一个 .json 备份文件，保存到手机的 下载 目录。", size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            file_btn,
            load_btn,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("手动备份", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Text("把当前所有数据生成一份文本，可复制保存到备忘录。", size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            copy_btn,
            export_field,
            ft.Container(height=1, bgcolor="#F1F5F7", margin=ft.margin.symmetric(vertical=14)),
            ft.Text("从备份恢复", size=13, weight=ft.FontWeight.W_700, color="#5C6E78", font_family=font),
            ft.Text("把之前复制的备份文本粘贴到下方，点导入恢复。", size=11.5, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
            import_field,
            import_btn,
        ], spacing=10, scroll=ft.ScrollMode.AUTO)

    def build_trash_body():
        font = ff()
        controls = []

        if not state.trash:
            controls.append(ft.Container(
                content=ft.Column([
                    ft.Icon(ft.icons.DELETE_OUTLINE, size=48, color="#C3CDD3"),
                    ft.Text("回收站是空的", size=13, color="#C3CDD3", weight=ft.FontWeight.W_400, font_family=font),
                ], spacing=12, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(vertical=50), alignment=ft.alignment.center,
            ))
        else:
            for it in state.trash:
                t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
                restore_btn = ft.Container(
                    content=ft.Text("恢复", size=13, color="#4FBF9A", weight=ft.FontWeight.W_700, font_family=font),
                    padding=ft.padding.symmetric(horizontal=14, vertical=7), bgcolor="#F2F9F6", border_radius=10,
                    on_click=lambda e, _id=it["id"]: restore_item(_id), ink=True,
                )
                controls.append(ft.Container(
                    content=ft.Column([
                        ft.Text(it["title"], size=14, color="#5C6E78", weight=ft.FontWeight.W_400, font_family=font),
                        ft.Text(t["name"], size=11, color="#B6C2C9", weight=ft.FontWeight.W_400, font_family=font),
                        restore_btn,
                    ], spacing=6),
                    padding=ft.padding.symmetric(vertical=10, horizontal=4),
                    border=ft.border.only(bottom=ft.BorderSide(1, "#F3F6F8")),
                ))

        controls.append(ft.Container(
            content=ft.Text("最多保留最近 5 项，可随时恢复", size=11.5, color="#C3CDD3", weight=ft.FontWeight.W_400, font_family=font, text_align=ft.TextAlign.CENTER),
            padding=ft.padding.only(top=16), alignment=ft.alignment.center,
        ))

        return ft.Column(controls, spacing=2, scroll=ft.ScrollMode.AUTO)

    # ============================================================
    # 主布局
    # ============================================================
    root_stack = ft.Stack([], expand=True)

    def build_header():
        font = ff()
        return ft.Container(
            content=ft.Row([
                ft.Column([
                    ft.Text("轻记", size=26, weight=ft.FontWeight.W_700, color="#33454E", font_family=font),
                    subtitle,
                ], spacing=2, expand=True),
                ft.Row([
                    header_btn(
                        ft.icons.DASHBOARD_OUTLINED if view_state["mode"] == "list" else ft.icons.VIEW_LIST_OUTLINED,
                        lambda e: toggle_view(),
                    ),
                    header_btn(ft.icons.SETTINGS_OUTLINED, lambda e: open_panel("设置", build_settings_body)),
                    header_btn(ft.icons.SAVE_OUTLINED, lambda e: open_panel("存储", build_storage_body)),
                    header_btn(ft.icons.DELETE_OUTLINE, lambda e: open_panel("最近删除", build_trash_body)),
                ], spacing=6),
            ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.START),
            padding=ft.padding.only(left=20, top=24, right=20, bottom=16),
        )

    def build_fab():
        return ft.Container(
            content=ft.Icon(ft.icons.ADD, size=28, color="#FFFFFF"),
            width=58, height=58, bgcolor=THEMES[state.theme]["primary"], border_radius=29,
            alignment=ft.alignment.center, right=20, bottom=24,
            on_click=lambda e: open_editor(None), ink=True,
        )

    def rebuild_main_content():
        font = ff()
        subtitle.font_family = font
        header = build_header()
        fab = build_fab()
        if view_state["mode"] == "matrix":
            body = matrix_host
        else:
            body = ft.Container(content=card_list, padding=ft.padding.symmetric(horizontal=16), expand=True)
        main_col = ft.Column([
            header,
            body,
        ], spacing=0, expand=True)
        root_stack.controls.clear()
        root_stack.controls.append(ft.Container(content=main_col, expand=True))
        root_stack.controls.append(anim_layer)
        root_stack.controls.append(toast_box)
        root_stack.controls.append(fab)
        safe_update()

    def on_resize(e):
        was_landscape = panel_state.get("_last_landscape", None)
        now_landscape = is_landscape()
        if was_landscape is not None and was_landscape != now_landscape:
            close_all_panels()
        panel_state["_last_landscape"] = now_landscape
        # 窗口尺寸变化时只有“列数”变了才需要重排卡片，
        # 否则每个 resize 事件都整列重建，拖窗口就会卡
        cols = current_cols()
        if cols != panel_state.get("_cols"):
            panel_state["_cols"] = cols
            render_cards()

    try:
        page.on_resized = on_resize
    except Exception:
        page.on_resize = on_resize

    # 浮层只添加这一次，之后开合都靠 visible / offset 切换
    page.overlay.append(panel_backdrop)
    page.overlay.append(panel_sheet)
    page.overlay.append(panel_drawer)

    # ============================================================
    # 储存权限 + 系统文件选择器：0.24 里 PermissionHandler / FilePicker 都是
    # 非可视控件，必须挂到 page.overlay 才能和端上通信
    # ============================================================
    storage_handler = None
    try:
        storage_handler = ft.PermissionHandler()
        page.overlay.append(storage_handler)
    except Exception as e:
        print(f"PermissionHandler 不可用: {e}")

    file_picker = None
    try:
        file_picker = ft.FilePicker()
        page.overlay.append(file_picker)
    except Exception as e:
        print(f"FilePicker 不可用: {e}")

    page.add(root_stack)

    rebuild_main_content()
    render_cards()
    refresh_theme_grid()
    refresh_tag_list()
    refresh_btn_colors()
    refresh_font_grid()
    refresh_grid_cols()

    async def _restore_from_mirror():
        """只有数据文件完全不存在（首次启动 / 文件被系统清掉）时，才从镜像恢复，
        避免把用户主动删掉的内容又救回来。"""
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
        rebuild_main_content()
        render_cards()
        show_toast("已从本地备份恢复数据")

    page.run_task(_restore_from_mirror)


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