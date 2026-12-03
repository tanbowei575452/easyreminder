# -*- coding: utf-8 -*-
"""奶龙桌宠 · 完整交互方案实现

软萌治愈、低干扰、陪伴型小黄奶龙，常驻桌面角落。

核心功能：
- 待机循环：呼吸起伏、眨眼、歪头、掏爱心、打盹睡觉
- 鼠标交互：单击摸头、双击对话、拖拽拎起、右键菜单
- 陪伴提醒：学习模式、任务完成彩蛋、时间小提示
- 轻养成：好感度、投喂、升级解锁新表情/配饰
- 特殊彩蛋：深夜星光许愿动画
"""

import ctypes
import json
import os
import math
import random
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

# ============================================================
# 路径与配置
# ============================================================
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def _app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT

def _assets_dir():
    """按优先级找 mascot 素材目录，兼容源码、onedir、onefile 三种形态。"""
    exe_dir = Path(sys.executable).resolve().parent
    cands = [
        _app_dir() / "assets" / "mascot",          # 便携版：exe 同级 assets
        exe_dir / "_internal" / "assets" / "mascot",  # onedir：_internal 兜底
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cands.append(Path(meipass) / "assets" / "mascot")  # onefile 解压目录
    cands.append(ROOT / "assets" / "mascot")       # 源码运行
    for c in cands:
        if c.exists():
            return c
    return ROOT / "assets" / "mascot"


def _debug_log(msg):
    try:
        p = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "奶龙桌宠-debug.log"
        with open(p, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")
    except Exception:
        pass


ASSETS = _assets_dir()

# 色键（透明背景用）
KEY = (255, 0, 255)
S = 2  # 超采样倍数
W, H = 200, 240  # 基准尺寸（增大到合适大小）

# 只保留爱莉希雅与奶龙两套桌宠
NAILONG_KEYS = ["normal", "happy", "heart", "box", "sleep", "run",
                "pat", "sad", "angry", "cry"]
ELYSIAN_KEYS = [
    "ely_01", "ely_02", "ely_03", "ely_04", "ely_05", "ely_06",
    "ely_07", "ely_08", "ely_09", "ely_10", "ely_11", "ely_12",
    "ely_13", "ely_14", "ely_15", "ely_16", "ely_17",
]
MASCOTS = ELYSIAN_KEYS + NAILONG_KEYS

LABELS = {
    "normal": "平常", "happy": "开心", "heart": "比心", "box": "探头",
    "sleep": "打盹", "run": "冲冲", "pat": "拍拍", "sad": "委屈",
    "angry": "生气", "cry": "哭哭",
    "ely_01": "挥手问候", "ely_02": "眨眼比耶", "ely_03": "飞吻送心",
    "ely_04": "捧晶花",   "ely_05": "小弓瞄准", "ely_06": "吹花小号",
    "ely_07": "开心鼓掌", "ely_08": "托腮得意", "ely_09": "嘘小秘密",
    "ely_10": "歪头疑惑", "ely_11": "捧心许愿", "ely_12": "举手机自拍",
    "ely_13": "鼓脸小脾气", "ely_14": "害羞捂脸", "ely_15": "抱花小憩",
    "ely_16": "委屈泪汪汪", "ely_17": "轻舞欢呼",
}

# 当前形象为爱莉希雅时，交互反馈的奶龙表情 key → 对应爱莉希雅表情
# 这样单击摸头、升级、打盹等临时表情不会再闪回奶龙图片
ELY_FLASH_MAP = {
    "heart": "ely_03", "love": "ely_03", "pat": "ely_14",
    "happy": "ely_07", "surprise": "ely_10", "normal": "ely_01",
    "sleep": "ely_15", "yawn": "ely_15", "spin": "ely_17",
    "jump": "ely_17", "sad": "ely_16", "angry": "ely_13",
    "cry": "ely_16",
}

# 气泡台词库
BUBBLES = {
    "idle": ["要贴贴～", "陪我嘛～", "你好呀♪", "今天也要加油哦～", "嘿嘿～"],
    "sleep": ["zzz...", "呼噜噜...", "晚安...", "睡得好香～"],
    "pat": ["好舒服～", "再多摸一会～", "嘿嘿，好痒～", "喜欢喜欢～"],
    "love": ["最喜欢你啦！", "爱你哟～", "你是我的！", "心心相印～"],
    "surprise": ["哇！", "好开心！", "咦？", "什么什么？"],
    "yawn": ["好困啊...", "打个哈欠...", "眯一会就好～", "要睡啦..."],
    "spin": ["转圈圈～", " dizzy～", "飞起来啦！", "再看我转一圈～"],
    "jump": ["跳！跳！跳！", "蹦起来！", "高高跃起～", "活力满满！"],
    "task_done": ["太棒了！", "恭喜恭喜！", "你真厉害！", "撒花～"],
    "reminder": ["该休息啦～", "喝口水吧！", "起来活动活动～", "眼睛累了吧？"],
    "late_night": ["夜深了，早点休息哦～", "星光许愿时间到～", "晚安，好梦～"],
}

# 好感度等级
LOVE_LEVELS = [
    {"level": 1, "name": "初见", "require": 0},
    {"level": 2, "name": "朋友", "require": 10},
    {"level": 3, "name": "知己", "require": 30},
    {"level": 4, "name": "挚友", "require": 60},
    {"level": 5, "name": "守护", "require": 100},
]

# 时间提醒配置
MEAL_TIMES = [
    ("早饭", "07:30"),
    ("午饭", "12:00"),
    ("晚饭", "18:30"),
]
LATE_NIGHT_START = "23:00"
EARLY_MORNING_START = "05:00"

# ============================================================
# Windows API 工具
# ============================================================
def win_hwnd(root):
    try:
        return int(root.frame(), 16)
    except Exception:
        try:
            return root.winfo_id()
        except Exception:
            return None

def set_clickthrough(root, on):
    try:
        h = win_hwnd(root)
        if not h:
            return False
        u = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x00000020
        get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        get.argtypes = [ctypes.c_void_p, ctypes.c_int]
        get.restype = ctypes.c_ssize_t
        put.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        put.restype = ctypes.c_ssize_t
        style = get(ctypes.c_void_p(h), GWL_EXSTYLE)
        style = (style | WS_EX_TRANSPARENT) if on else (style & ~WS_EX_TRANSPARENT)
        put(ctypes.c_void_p(h), GWL_EXSTYLE, style)
        return True
    except Exception:
        return False

def set_alpha(root, pct):
    try:
        h = win_hwnd(root)
        if not h:
            return False
        u = ctypes.windll.user32
        LWA_COLORKEY, LWA_ALPHA = 0x01, 0x02
        fn = u.SetLayeredWindowAttributes
        fn.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ubyte, ctypes.c_ulong]
        fn(ctypes.c_void_p(h), 0xFF00FF, int(max(30, min(100, pct)) * 255 / 100),
           LWA_COLORKEY | LWA_ALPHA)
        return True
    except Exception:
        return False

def cursor_pos():
    try:
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        pt = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    except Exception:
        return None, None

def key_held(vk):
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False

# ============================================================
# 字体工具
# ============================================================
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf", r"C:\Windows\Fonts\simhei.ttf",
]

_FONT_CACHE = {}
def _font(size):
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    from PIL import ImageFont
    font = None
    for p in FONT_CANDIDATES:
        try:
            if os.path.exists(p):
                font = ImageFont.truetype(p, size)
                break
        except Exception:
            continue
    if font is None:
        font = ImageFont.load_default()
    _FONT_CACHE[size] = font
    return font

# ============================================================
# 渲染工具
# ============================================================
# 表情名 -> 实际素材文件（缺图的表情复用最接近的素材，绝不程序化手绘）
MASCOT_FILES = {
    "heart": "heart",
    "happy": "happy",
    "normal": "normal",
    "sleep": "sleep",
    "pat": "pat",
    "love": "heart",
    "surprise": "happy",
    "yawn": "sleep",
    "spin": "run",
    "jump": "run",
    "angry": "angry",
    "cry": "cry",
    "sad": "sad",
    "run": "run",
    "box": "box",
}

_IMG_CACHE = {}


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


def _elysian_gif_path(mascot):
    """将 ely_XX 转换为实际 GIF 文件路径（素材在 elysian 子目录下）。"""
    real_name = ELYSIAN_FILE_MAP.get(mascot)
    if not real_name:
        return None
    # GIF 素材统一放在 assets/mascot/elysian/ 子目录，必须带上 elysian。
    # 之前漏掉子目录导致加载失败→回退奶龙，这是"默认仍是奶龙"的真正根因。
    for base in (ASSETS / "elysian", ASSETS):
        p = base / f"{real_name}.gif"
        if p.exists():
            return p          # 返回 Path，与 pet_app 保持一致
    return None


# 爱莉希雅 GIF 逐帧缓存：mascot -> [(frame_pil, duration_ms), ...]
_GIF_FRAMES = {}
_GIF_FRAMES_MAX = 3      # 每只解码后几十 MB，必须限制同时缓存的数量
_GIF_STATE = {"name": None, "idx": 0}


def _load_gif_frames(name, gif_path):
    """把 GIF 的每一帧解码成独立 PIL 图，并记录每帧时长。

    原图 3840x2560、24 帧，整组解码要近 1GB 内存，打包后极易失败并
    回退到旧奶龙素材。这里在解码时直接缩到桌宠最大渲染尺寸，内存降到几十 MB。
    """
    if name in _GIF_FRAMES:
        return _GIF_FRAMES[name]
    frames = []
    try:
        im = Image.open(gif_path)
        n = getattr(im, "n_frames", 1)
        for i in range(n):
            im.seek(i)
            dur = im.info.get("duration", 80)
            frame = im.convert("RGBA")
            # W/H 基准 200x240，最大 scale=160%，render_nailong 再 2x 超采样
            frame.thumbnail((640, 768), Image.LANCZOS)
            frames.append((frame.copy(), dur))
        # 简单 FIFO 上限：17 只形象全轮换一遍否则能吃掉近 1GB 常驻内存。
        # 优先淘汰非当前播放的形象，避免动画中途重新解码。
        while len(_GIF_FRAMES) >= _GIF_FRAMES_MAX:
            victim = next((k for k in _GIF_FRAMES
                           if k != _GIF_STATE.get("name")), None)
            if victim is None:
                break
            _GIF_FRAMES.pop(victim, None)
        _GIF_FRAMES[name] = frames
    except Exception as e:
        _debug_log(f"load gif frames failed {name}: {e}")
    return frames


def _open_mascot(name):
    """按表情名取素材；找不到就退回 normal，再找不到返回 None。

    支持 PNG 静态图（奶龙）和 GIF 动图（爱莉希雅，逐帧播放）。
    """
    # 先查爱莉希雅 GIF
    if name in ELYSIAN_FILE_MAP:
        gif_path = _elysian_gif_path(name)
        if gif_path:
            frames = _load_gif_frames(name, gif_path)
            if frames:
                # 切换形象时重置帧号
                if _GIF_STATE["name"] != name:
                    _GIF_STATE["name"] = name
                    _GIF_STATE["idx"] = 0
                idx = _GIF_STATE["idx"] % len(frames)
                return frames[idx][0]
    # 用户上传的静态 PNG（自定义形象）
    fname = MASCOT_FILES.get(name, name)
    p = ASSETS / f"{fname}.png"
    if p.exists():
        key = str(p)
        if key not in _IMG_CACHE:
            try:
                _IMG_CACHE[key] = Image.open(p).convert("RGBA")
            except Exception:
                pass
        if key in _IMG_CACHE:
            return _IMG_CACHE[key]
    # 兜底：未知形象统一回到爱莉希雅挥手
    if name != "ely_01":
        return _open_mascot("ely_01")
    return None


_RENDER_CACHE = {}
_RENDER_CACHE_MAX = 64


def render_nailong(mascot="heart", w=W, h=H, breathe_offset=0):
    """渲染奶龙形象：只用真实素材图，缺图绝不手绘丑图。"""
    # 结果缓存：相同形象/尺寸/呼吸偏移直接复用，避免每次交互都做
    # 2x 超采样 + LANCZOS + alpha 遍历（这是多次交互卡顿的主因之一）。
    # 爱莉希雅 GIF：缓存 key 带上当前帧号，否则动画帧会被旧缓存挡住
    _frame_idx = _GIF_STATE["idx"] if mascot in ELYSIAN_FILE_MAP else 0
    _ck = (mascot, int(w), int(h), int(breathe_offset), _frame_idx)
    _hit = _RENDER_CACHE.get(_ck)
    if _hit is not None:
        return _hit
    scale = 2
    canvas = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))

    m = _open_mascot(mascot)
    if m is None:
        _debug_log(f"NO ASSET for mascot={mascot} in {ASSETS}")
    if m is not None:
        target_h = (h - 16) * scale
        k = target_h / float(m.height)
        new_w = max(1, int(m.width * k))
        m = m.resize((new_w, target_h), Image.LANCZOS)
        x_offset = (canvas.width - new_w) // 2
        # 呼吸：整只轻微上下浮动，不改变形象
        y_offset = canvas.height - target_h + breathe_offset * scale // 2
        canvas.alpha_composite(m, (x_offset, y_offset))

    canvas = canvas.resize((w, h), Image.LANCZOS)

    # 二值化 alpha，配合色键透明
    r, g, b, a = canvas.split()
    a = a.point(lambda v: 255 if v >= 128 else 0)
    canvas = Image.merge("RGBA", (r, g, b, a))

    flat = Image.new("RGB", (w, h), KEY)
    flat.paste(canvas, (0, 0), canvas)
    if len(_RENDER_CACHE) >= _RENDER_CACHE_MAX:
        _RENDER_CACHE.clear()      # 简单上限，防止缩放尺寸变化累积占用
    _RENDER_CACHE[_ck] = flat
    return flat

# ============================================================
# 气泡渲染
# ============================================================
def render_bubble(text, w=200, h=60, accent=(255, 200, 100)):
    """绘制可爱气泡提示框。"""
    img = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    draw = ImageDraw.Draw(img)
    
    # 圆角矩形背景
    radius = 15
    draw.rounded_rectangle([0, 0, w-1, h-1], radius=radius, fill=(255, 255, 255, 255))
    
    # 小三角箭头
    arrow_size = 8
    draw.polygon([(w//2 - arrow_size, h-2), 
                   (w//2 + arrow_size, h-2),
                   (w//2, h + arrow_size)], fill=(255, 255, 255, 255))
    
    # 文字
    try:
        font = _font(11)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (w - tw) // 2
        y = (h - th) // 2 - 4
        draw.text((x, y), text, font=font, fill=(60, 40, 20))
    except Exception:
        draw.text((10, h//2), text[:10], fill=(60, 40, 20))
    
    # 边缘
    draw.rounded_rectangle([0, 0, w-1, h-1], radius=radius, 
                          fill=None, outline=(*accent, 255), width=1)
    
    return img

# ============================================================
# 状态持久化
# ============================================================
def state_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "奶龙桌宠.json"

def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}

# 主程序外部改形象时写 mascot_from_main 时间戳；桌宠保存前据此热更新，
# 避免常驻时定时器用内存里的旧 mascot 覆盖主程序刚写的新形象。
_last_external_mascot_at = 0
_last_external_settings_at = 0


def _adopt_external_mascot(st):
    """把主程序写入的形象同步进内存。

    关键：这里绝不能更新 _last_external_mascot_at（旧实现在这里"消费"了
    stamp，但没重绘界面）——消费必须只在 gif_tick 里做，那里会同步
    mascot_name 并 redraw。否则换主题后 stamp 被吃掉、桌宠视觉却不切换。
    """
    try:
        disk = json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return
    stamp = int(disk.get("mascot_from_main", 0) or 0)
    new_m = disk.get("mascot")
    if new_m and new_m != st.get("mascot"):
        st["mascot"] = new_m
    # 写回磁盘上最新的 stamp，绝不能写回内存里已消费的旧值，否则会把
    # 主程序刚写入的变更抹掉，导致后续切换全部失效。
    if stamp:
        st["mascot_from_main"] = stamp
    # 同理保留设置 stamp，避免 save_state 把它抹掉后重复应用设置。
    sstamp = int(disk.get("settings_from_main", 0) or 0)
    if sstamp:
        st["settings_from_main"] = sstamp


def save_state(st):
    try:
        _adopt_external_mascot(st)
        state_path().parent.mkdir(parents=True, exist_ok=True)
        state_path().write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass

# 状态默认值
PET_DEFAULTS = {
    "mascot": "ely_01",
    "topmost": True,
    "x": None,
    "y": None,
    "love": 0,                    # 好感度
    "level": 1,                   # 当前等级
    "sleeping": False,
    "mood": "normal",
    "hidden": False,
    "clickthrough": False,
    "alpha": 100,
    "scale": 100,
    "idle_motion": True,
    "custom_mascot": "",
    "sound_enabled": True,
    "reminder_enabled": True,
    "last_reminder": "",
    "feed_count": 0,              # 投喂次数
    "night_wish_enabled": True,   # 深夜许愿功能
}

# ============================================================
# 多显示器支持
# ============================================================
def _screens():
    rects = []
    try:
        import ctypes.wintypes as wt
        u = ctypes.windll.user32
        
        class RECT(ctypes.Structure):
            _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                        ("right", wt.LONG), ("bottom", wt.LONG)]
        
        cb = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HMONITOR, wt.HDC,
                                ctypes.POINTER(RECT), wt.LPARAM)
        
        def each(hmon, hdc, lprc, data):
            r = lprc.contents
            rects.append((r.left, r.top, r.right, r.bottom))
            return 1
        
        u.EnumDisplayMonitors(0, 0, cb(each), 0)
    except Exception:
        pass
    return rects

def clamp_to_screens(x, y, w, h):
    rects = _screens()
    if not rects:
        sw, sh = 1920, 1080
        return max(0, min(x, sw - w)), max(0, min(y, sh - h))
    min_w = max(24, w // 2)
    min_h = max(24, h // 2)
    for (l, t, r, b) in rects:
        vis_w = min(x + w, r) - max(x, l)
        vis_h = min(y + h, b) - max(y, t)
        if vis_w >= min_w and vis_h >= min_h:
            return x, y
    best, area, near = rects[0], -1, None
    cx, cy = x + w / 2, y + h / 2
    for rect in rects:
        l, t, r, b = rect
        vis_w = max(0, min(x + w, r) - max(x, l))
        vis_h = max(0, min(y + h, b) - max(y, t))
        a = vis_w * vis_h
        dx = max(l - cx, 0, cx - r)
        dy = max(t - cy, 0, cy - b)
        dist = dx * dx + dy * dy
        if a > area or (a == area and (near is None or dist < near)):
            best, area, near = rect, a, dist
    l, t, r, b = best
    return max(l, min(x, r - w)), max(t, min(y, b - h))

def snap_to_edge(x, y, w, h):
    for (l, t, r, b) in _screens():
        if l <= x + w / 2 <= r and t <= y + h / 2 <= b:
            th = 26
            if abs(x - l) < th: x = l
            elif abs((x + w) - r) < th: x = r - w
            if abs(y - t) < th: y = t
            elif abs((y + h) - b) < th: y = b - h
            return x, y
    return x, y

# ============================================================
# 单实例锁
# ============================================================
LOCK_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "奶龙桌宠.lock"
_MUTEX = None  # 互斥体句柄必须由本进程持有到退出，提前释放就失去保护

def _pid_alive(pid):
    """可靠判断 PID 是否真的在运行。

    旧实现只用 OpenProcess 拿句柄就判定存活，但窗口站残留/僵尸进程仍可能
    拿到句柄（QueryFullProcessImageName 失败、退出码非 STILL_ACTIVE），
    导致过期 PID 误判为“桌宠已在运行”，新桌宠静默退出。这里用
    GetExitCodeProcess 复核：只有 STILL_ACTIVE(259) 才算真活着。
    """
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        # 64 位句柄必须声明 restype，否则会被截断成 32 位
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            if not k.GetExitCodeProcess(h, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    except Exception:
        return False

def already_running():
    """Windows 命名互斥体做单实例：原子操作，无过期 PID 误判。

    互斥体句柄由模块级变量持有，进程存活期间不释放；第二个实例创建同名
    互斥体会拿到 ERROR_ALREADY_EXISTS(183)，立即退出。失败时回退到改进后的
    文件锁（带 STILL_ACTIVE 复核）。
    """
    global _MUTEX
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateMutexW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.LPCWSTR]
        k.CreateMutexW.restype = wintypes.HANDLE
        mutex = k.CreateMutexW(None, False, "Local\\QingJiPetSingleInstance")
        if k.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            if mutex:
                k.CloseHandle(mutex)
            return True
        _MUTEX = mutex
        # 同步刷新锁文件，方便外部查看/兼容旧逻辑
        try:
            LOCK_PATH.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
        except Exception:
            pass
        return False
    except Exception:
        pass
    # 回退：改进的文件锁
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        pid = int(info.get("pid", 0))
        if pid and pid != os.getpid() and _pid_alive(pid):
            return True
    except Exception:
        pass
    try:
        LOCK_PATH.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    except Exception:
        pass
    return False

def release_lock():
    global _MUTEX
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        if int(info.get("pid", 0)) == os.getpid():
            LOCK_PATH.unlink()
    except Exception:
        pass
    if _MUTEX is not None:
        try:
            ctypes.windll.kernel32.CloseHandle(_MUTEX)
        except Exception:
            pass
        _MUTEX = None

# ============================================================
# 主程序
# ============================================================
def main():
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    if already_running():
        return

    st = load_state()
    for _k, _v in PET_DEFAULTS.items():
        st.setdefault(_k, _v)
    
    mascot_name = st.get("mascot", "ely_01")
    # 只保留爱莉希雅与奶龙；旧小墨形象回落到爱莉希雅挥手
    if mascot_name not in MASCOTS:
        mascot_name = "ely_01"
        st["mascot"] = mascot_name
        save_state(st)
    
    topmost = bool(st.get("topmost", True))
    scale = max(60, min(160, int(st.get("scale", 100) or 100)))
    st["scale"] = scale
    
    def cw():
        return max(60, int(W * scale / 100.0))
    
    def ch():
        return max(70, int(H * scale / 100.0))
    
    root = tk.Tk()
    # 有标题才能在任务管理器/单实例检测里和主界面区分开；无边框窗口不显示它
    root.title("轻记桌宠")
    root.overrideredirect(True)
    root.attributes("-topmost", topmost)
    root.attributes("-transparentcolor", "#ff00ff")
    root.configure(bg="#ff00ff")
    
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    
    def _to_int(v, default):
        try:
            return int(v)
        except (TypeError, ValueError, OverflowError):
            return default
    
    x, y = clamp_to_screens(_to_int(st.get("x"), sw - cw() - 40),
                            _to_int(st.get("y"), sh - ch() - 90), cw(), ch())
    root.geometry(f"{cw()}x{ch()}+{x}+{y}")
    
    canvas = tk.Canvas(root, width=cw(), height=ch(), bg="#ff00ff",
                       highlightthickness=0, bd=0)
    canvas.pack(fill="both", expand=True)
    
    holder = {"img": None}
    
    # 临时表情覆盖
    face = {"key": None, "until": 0.0}

    # 淡入动画代次：新 redraw 启动时让旧的 step 链失效，避免多条动画并行争抢 canvas
    anim = {"gen": 0}

    # 气泡
    bubble = {"win": None, "job": None, "text": "", "at": 0.0}
    
    # 任务卡片
    card = {"win": None}

    # ---------------- 浮窗统一「点外部关闭」管理 ----------------
    # 用 Win32 全局鼠标轮询，而不是 Tk 的 bind_all：bind_all 只收得到「本应用窗口」
    # 的点击，点到游戏/浏览器/桌面等别的程序时收不到，topmost 无边框弹窗就会
    # 永远卡在屏幕上。全局轮询不受焦点限制，点哪都能关。
    # 同一时刻只跟踪一个浮窗。
    outside_watch = {"win": None, "close_fn": None, "was_down": False}

    def stop_outside(win=None):
        if win is not None and outside_watch["win"] is not win:
            return
        outside_watch["win"] = None
        outside_watch["close_fn"] = None
        outside_watch["was_down"] = False

    def watch_outside(win, close_fn):
        outside_watch["win"] = win
        outside_watch["close_fn"] = close_fn
        # 要求先检测到一次「松开」才武装，避免打开弹窗那一下的按键立刻把它关掉
        outside_watch["was_down"] = True

    def popup_click_poll():
        w = outside_watch.get("win")
        if w is None:
            outside_watch["was_down"] = False
            root.after(50, popup_click_poll)
            return
        try:
            down = key_held(0x01)      # VK_LBUTTON
            was = outside_watch.get("was_down", False)
            if down and not was:       # 松开→按下 的边沿才算一次点击
                mx, my = cursor_pos()
                try:
                    x0, y0 = w.winfo_rootx(), w.winfo_rooty()
                    x1, y1 = x0 + w.winfo_width(), y0 + w.winfo_height()
                    inside = (x0 <= mx <= x1 and y0 <= my <= y1)
                except Exception:
                    inside = True      # 拿不到矩形就不误关
                if not inside:
                    close_fn = outside_watch.get("close_fn")
                    outside_watch["win"] = None
                    outside_watch["close_fn"] = None
                    try:
                        if close_fn:
                            close_fn()
                    except Exception:
                        pass
            outside_watch["was_down"] = down
        except Exception:
            pass
        root.after(50, popup_click_poll)

    # 打盹状态
    idle = {"last": time.time(), "sleep": st.get("sleeping", False),
            "near": False, "next": time.time() + random.uniform(120, 480)}
    
    # 单击/双击判定
    click_job = {"id": None, "double": False}
    
    # 生气状态
    angry = {"timer": 0, "duration": 0}
    
    # 呼吸动画
    breathe = {"phase": 0, "offset": 0}
    
    # Zzz 动画（打盹时用）
    zzz = {"frame": 0, "pos": 0}
    
    # 生气倒计时
    angry_tick_job = None
    
    # 好感度等级计算
    def get_love_level(love):
        lvl = 1
        for level_info in LOVE_LEVELS:
            if love >= level_info["require"]:
                lvl = level_info["level"]
        return lvl
    
    def update_level():
        st["level"] = get_love_level(st.get("love", 0))
        save_state(st)
    
    def close_bubble():
        if bubble["job"] is not None:
            try:
                root.after_cancel(bubble["job"])
            except Exception:
                pass
            bubble["job"] = None
        if bubble["win"] is not None:
            try:
                bubble["win"].destroy()
            except Exception:
                pass
            bubble["win"] = None
        bubble["text"] = ""
    
    def show_bubble(text, keep=2000):
        text = str(text or "").strip()
        if not text:
            return
        # 桌宠隐藏 / 鼠标穿透时不弹气泡：气泡是独立窗口，不受 root.withdraw 影响，
        # 否则隐藏后仍不断冒白气泡、穿透过后还会挡住点击。
        if st.get("hidden") or st.get("clickthrough"):
            close_bubble()
            return
        # 节流：同一句文案 1.2 秒内不重复建窗，避免多次交互时气泡乱飞/闪烁
        _now = time.time()
        if (bubble["win"] is not None and bubble["text"] == text
                and _now - bubble["at"] < 1.2):
            if bubble["job"] is not None:
                try:
                    root.after_cancel(bubble["job"])
                except Exception:
                    pass
            bubble["job"] = root.after(keep, close_bubble)
            return
        close_bubble()
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF", highlightthickness=0)
        win.bind("<ButtonPress-1>", lambda e: close_bubble())

        lab = tk.Label(win, text=text, font=("Microsoft YaHei UI", 9),
                       fg="#2B3A33", bg="#FFFFFF", wraplength=190,
                       justify="left", padx=10, pady=7)
        lab.pack()
        
        try:
            win.update_idletasks()
            bw, bh = win.winfo_width(), win.winfo_height()
            px = max(8, min(root.winfo_x() + (cw() - bw) // 2,
                            root.winfo_screenwidth() - bw - 8))
            py = root.winfo_y() - bh - 6
            if py < 8:
                py = root.winfo_y() + ch() + 6
            win.geometry(f"+{px}+{py}")
        except Exception:
            win.geometry(f"+{max(8, root.winfo_x())}+{max(8, root.winfo_y() - 60)}")
        
        bubble["win"] = win
        bubble["text"] = text
        bubble["at"] = _now
        bubble["job"] = root.after(keep, close_bubble)
    
    def redraw(hint="", fade=True):
        nonlocal mascot_name
        key = face["key"] if (face["key"] and time.time() < face["until"]) else None
        shown = key or mascot_name
        
        # 呼吸动画偏移
        breathe_offset = 0
        if not idle["sleep"] and not face["key"]:
            breathe["phase"] += 0.03
            breathe_offset = int(2 * math.sin(breathe["phase"]))
        
        # 生气状态检查
        if angry["timer"] > 0:
            angry["timer"] -= 0.1
            if angry["timer"] <= 0:
                angry["timer"] = 0
                show_bubble("哼，不生气了～")
        
        img = render_nailong(shown, w=cw(), h=ch(), breathe_offset=breathe_offset)
        old = holder.get("pil")
        anim["gen"] += 1
        gen = anim["gen"]

        if fade and old is not None and old.size == img.size:
            holder["pil"] = img.copy()
            old_rgb = old.convert("RGB")
            img_rgb = img.convert("RGB")

            def step(i):
                if gen != anim["gen"]:   # 已有更新的重绘，旧动画就地停止
                    return
                mix = Image.blend(old_rgb, img_rgb, min(1.0, i / 5.0))
                ph = ImageTk.PhotoImage(mix)
                holder["img"] = ph
                canvas.delete("all")
                canvas.create_image(0, 0, anchor="nw", image=ph)
                if i < 5:
                    root.after(24, lambda: step(i + 1))

            step(1)
        else:
            holder["pil"] = img.copy()
            ph = ImageTk.PhotoImage(img)
            holder["img"] = ph
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=ph)
        
        if hint:
            show_bubble(hint)
    
    def _mapped_face_key(key):
        """把通用表情 key 映射到当前方案自己的形象，
        避免眨眼/靠近/待机小动作等临时切回别的桌宠。"""
        if mascot_name in ELYSIAN_FILE_MAP and key in ELY_FLASH_MAP:
            return ELY_FLASH_MAP[key]
        return key

    def flash(key, text="", hold=2600):
        # 当前是爱莉希雅形象时，交互反馈的表情映射到对应爱莉希雅，
        # 避免单击/摸头/打盹等临时切回奶龙图片
        key = _mapped_face_key(key)
        face["key"] = key if key in MASCOTS else None
        face["until"] = time.time() + hold / 1000.0
        redraw(text)
    
    def maybe_restore_face():
        if not face["key"]:
            return
        if time.time() >= face["until"]:
            face["key"] = None
            redraw(fade=True)
    
    # 唤醒打盹中的奶龙
    def wake():
        idle["last"] = time.time()
        if idle["sleep"]:
            idle["sleep"] = False
            st["sleeping"] = False
            st["mood"] = "normal"
            save_state(st)
            redraw(LABELS.get(mascot_name, ""))
            close_bubble()
    
    # 随机台词
    def random_bubble(category="idle"):
        msgs = BUBBLES.get(category, BUBBLES["idle"])
        return random.choice(msgs)
    
    # 好感度操作
    def add_love(amount=1):
        st["love"] = int(st.get("love", 0) or 0) + amount
        old_level = st.get("level", 1)
        update_level()
        new_level = st.get("level", 1)
        
        if new_level > old_level:
            flash("love", f"升级啦！现在是 {LOVE_LEVELS[new_level-1]['name']} 等级 ♥")
        elif st["love"] % 5 == 0:
            flash("love", random_bubble("love"))
        else:
            flash("pat", "", hold=800)
        
        save_state(st)
    
    def feed_pet():
        st["feed_count"] = int(st.get("feed_count", 0) or 0) + 1
        save_state(st)
        add_love(3)
        flash("happy", "好吃好吃！")
        
        # 喂多了变圆滚滚
        if st["feed_count"] > 20:
            show_bubble("吃太多啦，要变成圆滚滚的了～")
    
    # 拖拽
    drag = {"down": (0, 0), "win": (0, 0), "moved": False, "last": (0, 0)}
    
    def elastic_to(tx, ty, ox=0, oy=0):
        frames = [1.0, 0.5, 0.0]
        
        def step(i):
            if i >= len(frames):
                st["x"], st["y"] = tx, ty
                save_state(st)
                return
            k = frames[i]
            gx, gy = clamp_to_screens(tx + ox * k, ty + oy * k, cw(), ch())
            root.geometry(f"+{int(gx)}+{int(gy)}")
        
        step(0)
        root.after(50, lambda: step(1))
        root.after(110, lambda: step(2))
    
    def on_press(e):
        close_bubble()      # 点奶龙时先收掉旧气泡，避免挡在屏幕上
        wake()
        cancel_click()
        drag["down"] = (e.x_root, e.y_root)
        drag["win"] = (root.winfo_x(), root.winfo_y())
        drag["last"] = (e.x_root, e.y_root)
        drag["moved"] = False
    
    def on_move(e):
        dx = e.x_root - drag["down"][0]
        dy = e.y_root - drag["down"][1]
        if abs(dx) > 4 or abs(dy) > 4:
            drag["moved"] = True
        drag["last"] = (e.x_root, e.y_root)
        nx, ny = clamp_to_screens(drag["win"][0] + dx, drag["win"][1] + dy,
                                  cw(), ch())
        root.geometry(f"+{nx}+{ny}")
        # 气泡跟着奶龙移动
        if bubble["win"] is not None:
            try:
                bw = bubble["win"].winfo_width() or 150
                bh = bubble["win"].winfo_height() or 40
                bpx = max(8, min(nx + (cw() - bw) // 2,
                                root.winfo_screenwidth() - bw - 8))
                bpy = ny - bh - 6
                if bpy < 8:
                    bpy = ny + ch() + 6
                bubble["win"].geometry(f"+{bpx}+{bpy}")
            except Exception:
                pass
    
    def single_click():
        drag["moved"] = False
        click_job["id"] = None
        
        # 检查是否在生气状态
        if angry["timer"] > 0:
            show_bubble("哼，不要碰我！")
            return
        
        add_love(1)
    
    def cancel_click():
        if click_job["id"] is not None:
            try:
                root.after_cancel(click_job["id"])
            except Exception:
                pass
            click_job["id"] = None
    
    def on_release(e):
        # 双击序列里第二次释放紧跟着 on_double，跳过它，避免摸头误触
        if click_job.get("double"):
            click_job["double"] = False
            return
        if drag["moved"]:
            gx, gy = clamp_to_screens(root.winfo_x(), root.winfo_y(), cw(), ch())
            gx, gy = snap_to_edge(gx, gy, cw(), ch())
            ox = max(-6, min(6, (drag["last"][0] - drag["down"][0]) * 0.08))
            oy = max(-6, min(6, (drag["last"][1] - drag["down"][1]) * 0.08))
            elastic_to(gx, gy, ox, oy)
        else:
            # 延迟判定：250ms 内没有第二次点击才算单击（给双击留窗口）
            cancel_click()
            click_job["id"] = root.after(250, single_click)

    def on_double(e):
        cancel_click()
        click_job["double"] = True   # 抑制随后第二次释放的摸头判定
        close_card()
        _ai_chat_dialog()
    
    def on_wheel(e):
        zoom_by(10 if e.delta > 0 else -10)
    
    def on_right(e):
        menu_show(e.x_root, e.y_root)
    
    for w in (canvas, root):
        w.bind("<ButtonPress-1>", on_press)
        w.bind("<B1-Motion>", on_move)
        w.bind("<ButtonRelease-1>", on_release)
        w.bind("<Double-Button-1>", on_double)
        w.bind("<ButtonPress-3>", on_right)
        w.bind("<MouseWheel>", on_wheel)
    
    # 右键菜单
    MENU_W = 180
    ROW_H = 30
    SEP_H = 10
    MPAD = 6
    
    def render_menu(rows, hover=-1, base=None, heights=None):
        """渲染菜单。base=缓存的底图（阴影+白底+文字），传了就只叠加高亮，避免每次 hover 重做模糊。"""
        if heights is None:
            heights = [SEP_H if r[0] == "sep" else ROW_H for r in rows]
        h = MPAD * 2 + sum(heights)

        if base is None:
            # 昂贵部分只算一次：2x 超采样阴影 + 高斯模糊 + 文字
            W2, H2 = MENU_W * 2, h * 2
            img = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            shadow = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shadow)
            sd.rounded_rectangle([8, 12, W2 - 4, H2 - 2], radius=26, fill=(40, 70, 60, 80))
            img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(9)))
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([2, 2, W2 - 6, H2 - 8], radius=24, fill=(255, 255, 255, 255))

            f = _font(10 * 2)
            y = MPAD * 2
            for r in rows:
                if r[0] == "sep":
                    d.line([(MPAD * 2 + 8, y + SEP_H), (W2 - MPAD * 2 - 10, y + SEP_H)],
                           fill=(238, 243, 240, 255), width=2)
                    y += SEP_H * 2
                    continue
                color = (38, 51, 45, 255) if r[0] != "danger" else (216, 99, 107, 255)
                d.text((MPAD * 2 + 12, y + ROW_H), r[1], font=f, fill=color, anchor="lm")
                y += ROW_H * 2

            img = img.resize((MENU_W, h), Image.LANCZOS)
            r_, g_, b_, a_ = img.split()
            a_ = a_.point(lambda v: 255 if v >= 150 else 0)
            img = Image.merge("RGBA", (r_, g_, b_, a_))
            flat = Image.new("RGB", (MENU_W, h), KEY)
            flat.paste(img, (0, 0), img)
            return flat

        # hover 路径：在缓存底图上叠加高亮，再把该行文字重画到高亮之上，避免遮挡
        flat = base.copy()
        if 0 <= hover < len(rows) and rows[hover][0] != "sep":
            d = ImageDraw.Draw(flat)
            top = MPAD + sum(heights[:hover])
            bot = top + heights[hover]
            danger = rows[hover][0] == "danger"
            hi = (255, 236, 238) if danger else (231, 248, 241)   # 淡红 / 薄荷绿
            bar = (216, 99, 107) if danger else (52, 168, 137)
            d.rounded_rectangle([4, top + 1, MENU_W - 8, bot - 1], radius=7, fill=hi)
            d.rounded_rectangle([4, top + 4, 7, bot - 4], radius=2, fill=bar)
            # 高亮盖住了底图里这一行的文字，用与底图一致的字体/位置把文字重画回来
            txt = (216, 99, 107) if danger else (38, 51, 45)
            f = _font(10)
            # 底图文字画在 2x 画布 (MPAD*2+12) 处再缩一半，故 1x 坐标为 (MPAD*2+12)/2
            tx = (MPAD * 2 + 12) / 2
            d.text((tx, (top + bot) / 2), rows[hover][1],
                   font=f, fill=txt, anchor="lm")
        return flat
    
    # 任务卡片（简单的今日待办显示）
    def close_card(_e=None):
        w = card["win"]
        if w is not None:
            card["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass

    def show_card():
        if card["win"] is not None:
            close_card()
            return

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF")

        w, h = 240, 100
        px = max(8, min(root.winfo_x() - (w - cw()) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")

        tk.Label(win, text=f"✨ {LABELS.get(mascot_name, '轻记')}桌宠",
                 font=("Microsoft YaHei UI", 11, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(anchor="w", padx=14, pady=(10, 4))
        tk.Label(win, text=f"好感度: {st.get('love', 0)} ♥  等级: {st.get('level', 1)}",
                 font=("Microsoft YaHei UI", 9), fg="#788A82", bg="#FFFFFF").pack(
            anchor="w", padx=14)
        tk.Label(win, text="右键点击桌宠可打开完整菜单",
                 font=("Microsoft YaHei UI", 8), fg="#A6B4AE", bg="#FFFFFF").pack(
            anchor="w", padx=14, pady=(4, 10))
        win.bind("<Escape>", lambda e: close_card())

        card["win"] = win
        watch_outside(win, close_card)

    # ---- AI 对话气泡（双击触发）----
    _ai_chat_win = [None]

    def _read_ai_config():
        """读取主程序的 AI 配置（从 qingji_data.json）。"""
        # 主程序可能把数据写在 CWD / exe 同级 / LOCALAPPDATA 三处之一，
        # 统一走 ai_providers 的候选搜索，避免桌宠读不到配置。
        try:
            import ai_providers
            cfg = ai_providers.read_ai_config()
            if cfg.get("ai_api_key"):
                return {
                    "base_url": cfg.get("ai_base_url", ""),
                    "api_key": cfg.get("ai_api_key", ""),
                    "model": cfg.get("ai_model", "") or "deepseek-chat",
                }
        except Exception:
            pass
        try:
            main_data = _app_dir() / ".qingji_data" / "qingji_data.json"
            if not main_data.exists():
                return {}
            d = json.loads(main_data.read_text(encoding="utf-8"))
            return {
                "base_url": d.get("ai_base_url", "").strip(),
                "api_key": d.get("ai_api_key", "").strip(),
                "model": d.get("ai_model", "").strip() or "deepseek-chat",
            }
        except Exception:
            return {}

    def _ai_send_message(user_text):
        """发送消息到 AI，返回回复文本（同步阻塞）。"""
        cfg = _read_ai_config()
        if not cfg.get("api_key"):
            return None, "请先在主程序设置里填写 AI API Key"
        base = cfg.get("base_url", "").strip()
        model = cfg.get("model", "deepseek-chat").strip()
        if not base:
            base = "https://api.deepseek.com"
        import urllib.request, urllib.error
        # 地址可能已经带 /v1 或 /v4，交给 ai_client.endpoint 统一补全
        try:
            import ai_client
            url = ai_client.endpoint(base)
        except Exception:
            url = base.rstrip("/") + "/v1/chat/completions"
        payload = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "你是轻记的 AI 助手，叫小记。用户正在使用轻记软件，回答要简短、友好、实用，不超过 100 字。"},
                {"role": "user", "content": user_text},
            ],
            "max_tokens": 200,
            "temperature": 0.7,
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip(), None
        except Exception as e:
            return None, str(e)[:60]

    def _ai_chat_dialog():
        """双击桌宠 → 弹出 AI 对话窗口。"""
        if _ai_chat_win[0] is not None:
            try:
                if _ai_chat_win[0].winfo_exists():
                    _ai_chat_win[0].lift()
                    return
            except Exception:
                pass
            # 窗口已被销毁：清掉僵尸句柄，下面重新创建
            _ai_chat_win[0] = None
        cfg = _read_ai_config()
        has_key = bool(cfg.get("api_key"))

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF")
        w, h = 280, 240
        px = max(8, min(root.winfo_x() + cw() // 2 - w // 2,
                        root.winfo_screenwidth() - w - 8))
        py = max(8, root.winfo_y() - h - 8)
        if py < 8:
            py = root.winfo_y() + ch() + 8
        win.geometry(f"{w}x{h}+{px}+{py}")

        history = []  # 对话历史显示

        def close_chat(_e=None):
            """统一关闭入口：销毁窗口并把全局句柄置空，否则关一次后再也打不开。"""
            try:
                win.destroy()
            except Exception:
                pass
            if _ai_chat_win[0] is win:
                _ai_chat_win[0] = None

        def do_send(e=None):
            txt = tf.get("1.0", "end-1c").strip()
            if not txt:
                return
            tf.delete("1.0", "end")
            history.append(("user", txt))
            _draw_history()
            lab_res.configure(text="思考中…", fg="#A6B4AE")
            win.update_idletasks()

            import threading
            def _work():
                reply, err = _ai_send_message(txt)
                if err:
                    history.append(("ai", f"⚠️ {err}"))
                else:
                    history.append(("ai", reply or "（无回复）"))
                root.after(0, _draw_history)
                root.after(0, lambda: lab_res.configure(text=reply if not err else f"⚠️ {err}",
                                                        fg="#2B3A33" if not err else "#E85D5D"))
            threading.Thread(target=_work, daemon=True).start()

        def _draw_history():
            lines = ["— 对话 —"]
            for role, msg in history[-6:]:
                prefix = "你：" if role == "user" else "AI："
                lines.append(f"{prefix}{msg}")
            # tk.Text 不支持 -text 配置项，必须先恢复可写、清空、插入、再锁回去
            try:
                hist_txt.configure(state="normal")
                hist_txt.delete("1.0", "end")
                hist_txt.insert("1.0", "\n".join(lines))
                hist_txt.configure(state="disabled")
                hist_txt.see("end")
            except Exception:
                pass

        # UI 构造
        title_bar = tk.Frame(win, bg="#F2F8F5", height=32)
        title_bar.pack(fill="x")
        tk.Label(title_bar, text="💬 和小记对话", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#F2F8F5").pack(side="left", padx=10, pady=6)
        tk.Label(title_bar, text="✕", font=("Microsoft YaHei UI", 10),
                 fg="#8A9A94", bg="#F2F8F5", cursor="hand2").pack(side="right", padx=10, pady=4)
        title_bar.bind("<Button-1>", close_chat)

        hist_txt = tk.Text(win, height=6, width=30, font=("Microsoft YaHei UI", 9),
                           bg="#FAFCFB", fg="#2B3A33", wrap="word",
                           state="disabled", relief="flat", borderwidth=0)
        hist_txt.pack(padx=8, pady=(6, 2), fill="both", expand=True)

        input_frame = tk.Frame(win, bg="#FFFFFF")
        input_frame.pack(fill="x", padx=8, pady=(4, 6))
        tf = tk.Text(input_frame, height=2, width=28, font=("Microsoft YaHei UI", 9),
                     bg="#F0F4F2", fg="#2B3A33", wrap="word", relief="flat",
                     borderwidth=1, highlightthickness=1, highlightcolor="#8BC79B")
        tf.pack(side="left", fill="both", expand=True, padx=(0, 6))
        tk.Button(input_frame, text="发送", font=("Microsoft YaHei UI", 9),
                  bg="#26332D", fg="#FFFFFF", relief="flat",
                  command=do_send, activebackground="#1A2520").pack(side="right", pady=2)

        lab_res = tk.Label(win, text="" if has_key else "未配置 AI Key，去设置填上",
                           font=("Microsoft YaHei UI", 8), fg="#A6B4AE",
                           bg="#FFFFFF")
        lab_res.pack(pady=(0, 4))

        _draw_history()
        if not has_key:
            lab_res.configure(text="💡 未配置 AI Key，去设置填上即可使用")

        win.bind("<Escape>", close_chat)
        win.protocol("WM_DELETE_WINDOW", close_chat)
        _ai_chat_win[0] = win

    def build_rows():
        # 右键只留桌宠关键功能；透明度/缩放/置顶/待机/提醒等设置项
        # 已移到主界面「设置 → 桌面桌宠」，这里不再堆一大串设置。
        lv = max(1, min(len(LOVE_LEVELS), int(st.get("level", 1) or 1)))
        rows = [
            ("item", f"好感 {st.get('love', 0)} ♥ · Lv.{lv} {LOVE_LEVELS[lv-1]['name']}", None),
            ("sep", "", None),
            ("item", "今日待办", show_card),
            ("item", "打开主界面", open_main),
            ("sep", "", None),
            ("item", "投喂零食", feed_pet),
            ("item", "换表情", cycle),
            ("sep", "", None),
            ("item", "显示桌宠" if st.get("hidden") else "隐藏桌宠", toggle_hidden),
            ("danger", "退出桌宠", quit_app),
        ]
        return rows

    menu_win = {"win": None}

    def menu_close(_e=None):
        w = menu_win["win"]
        if w is not None:
            menu_win["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass
    
    def menu_show(mx, my):
        menu_close()
        cur_rows = build_rows()
        hover = {"i": -1}
        heights = [SEP_H if r[0] == "sep" else ROW_H for r in cur_rows]
        total = MPAD * 2 + sum(heights)
        
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-transparentcolor", "#ff00ff")
        win.configure(bg="#ff00ff")
        mx = min(mx, root.winfo_screenwidth() - MENU_W - 8)
        my = min(my, max(8, root.winfo_screenheight() - total - 8))
        win.geometry(f"{MENU_W}x{total}+{max(0, mx)}+{max(0, my)}")
        cv = tk.Canvas(win, width=MENU_W, height=total, bg="#ff00ff",
                       highlightthickness=0, bd=0)
        cv.pack()
        
        mh = {"img": None}
        # 底图（阴影/白底/文字）只渲染一次；hover 时只叠加高亮条，不重做模糊
        base_img = render_menu(cur_rows, -1, heights=heights)

        def redraw_menu():
            ph = ImageTk.PhotoImage(render_menu(cur_rows, hover["i"],
                                                base=base_img, heights=heights))
            mh["img"] = ph
            cv.delete("all")
            cv.create_image(0, 0, anchor="nw", image=ph)
        
        def row_at(yy):
            cur = MPAD
            for i, hh in enumerate(heights):
                if cur <= yy < cur + hh:
                    return i
                cur += hh
            return -1
        
        def on_motion(e):
            i = row_at(e.y)
            if i >= 0 and cur_rows[i][0] == "sep":
                i = -1
            if i != hover["i"]:
                hover["i"] = i
                # 可点击项显示手型，分隔线/信息行显示默认，增强交互反馈
                clickable = (0 <= i < len(cur_rows) and i >= 0
                             and cur_rows[i][0] != "sep" and cur_rows[i][2] is not None)
                cv.config(cursor="hand2" if clickable else "")
                redraw_menu()
        
        def on_click(e):
            i = row_at(e.y)
            if i < 0:
                return
            kind, _label, fn = cur_rows[i]
            if kind == "sep" or fn is None:
                return
            menu_close()
            try:
                fn()
            except Exception as ex:
                print("菜单动作失败:", ex)
        
        cv.bind("<Motion>", on_motion)
        cv.bind("<Leave>", lambda e: (hover.update(i=-1), redraw_menu()))
        cv.bind("<ButtonRelease-1>", on_click)
        win.bind("<Escape>", lambda e: menu_close())
        # 不用 FocusOut：气泡/卡片/主窗口一抢焦点就会误关菜单，导致点击落空。
        # 统一用「点外部关闭」监听，关窗时自动注销，也不抢键盘焦点。
        redraw_menu()
        menu_win["win"] = win
        watch_outside(win, menu_close)
    
    # 各种功能函数
    def toggle_hidden():
        st["hidden"] = not st.get("hidden", False)
        save_state(st)
        if st["hidden"]:
            close_bubble()
            close_card()
            menu_close()
            root.withdraw()
        else:
            root.deiconify()
            root.lift()
            redraw(fade=False)
    
    def toggle_click():
        v = not st.get("clickthrough", False)
        st["clickthrough"] = v
        save_state(st)
        set_clickthrough(root, v)
        show_bubble("鼠标穿透已开启" if v else "可以点我啦")
    
    def apply_scale(v):
        nonlocal scale
        scale = max(60, min(160, int(v)))
        st["scale"] = scale
        save_state(st)
        root.geometry(f"{cw()}x{ch()}")
        nx, ny = clamp_to_screens(root.winfo_x(), root.winfo_y(), cw(), ch())
        root.geometry(f"+{nx}+{ny}")
        redraw(fade=False)
        show_bubble(f"大小 {scale}%")
    
    def zoom_by(delta):
        apply_scale(scale + delta)
    
    def reset_pos():
        nx, ny = clamp_to_screens(sw - cw() - 40, sh - ch() - 90, cw(), ch())
        elastic_to(nx, ny)
    
    def apply_alpha(v):
        v = max(30, min(100, int(v)))
        st["alpha"] = v
        save_state(st)
        set_alpha(root, v)
    
    alpha_win = {"win": None}

    def alpha_close(_e=None):
        w = alpha_win["win"]
        if w is not None:
            alpha_win["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass

    def alpha_dialog():
        if alpha_win["win"] is not None:
            try:
                if alpha_win["win"].winfo_exists():
                    return
            except Exception:
                pass
            alpha_win["win"] = None
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF", highlightthickness=0)
        w, h = 210, 92
        px = max(8, min(root.winfo_x() - (w - cw()) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")
        tk.Label(win, text="透明度", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(anchor="w", padx=14, pady=(10, 0))
        sc = tk.Scale(win, from_=30, to=100, orient="horizontal",
                      length=180, bg="#FFFFFF", fg="#2F8F76",
                      highlightthickness=0, command=lambda v: apply_alpha(v))
        sc.set(int(st.get("alpha", 100)))
        sc.pack(padx=12, pady=4)
        win.bind("<Escape>", lambda e: alpha_close())
        alpha_win["win"] = win
        watch_outside(win, alpha_close)
    
    def cycle(_e=None):
        nonlocal mascot_name
        i = MASCOTS.index(mascot_name) if mascot_name in MASCOTS else -1
        mascot_name = MASCOTS[(i + 1) % len(MASCOTS)]
        st["mascot"] = mascot_name
        save_state(st)
        redraw(LABELS.get(mascot_name, ""))
    
    def toggle_top():
        nonlocal topmost
        topmost = not topmost
        root.attributes("-topmost", topmost)
        st["topmost"] = topmost
        save_state(st)
    
    def toggle_idle_motion():
        v = not st.get("idle_motion", True)
        st["idle_motion"] = v
        save_state(st)
        show_bubble("待机小动作已开启" if v else "待机小动作已关闭")
    
    def toggle_reminder():
        v = not st.get("reminder_enabled", True)
        st["reminder_enabled"] = v
        save_state(st)
        show_bubble("提醒功能已开启" if v else "提醒功能已关闭")
    
    def open_main():
        """右键菜单：拉起轻记主界面（桌宠继续留在桌面，不退出）。"""
        try:
            if getattr(sys, "frozen", False):
                # 打包版：同一个 exe 走 --no-splash，桌宠唤起不播开屏动画
                cmd = [sys.executable, "--no-splash"]
                cwd = str(Path(sys.executable).resolve().parent)
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else Path(sys.executable))
                main_py = HERE / "main.py"
                cmd = [runner, str(main_py), "--no-splash"]
                cwd = str(ROOT)
            subprocess.Popen(cmd, cwd=cwd, close_fds=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            show_bubble("主界面已打开～")
        except Exception as ex:
            _debug_log(f"open_main failed: {ex}")
            show_bubble("打开主界面失败，请稍后再试")

    def quit_app():
        close_bubble()
        save_state(st)
        release_lock()
        root.destroy()
    
    # 待机小动作
    def blink():
        if face["key"]:
            return
        face["key"] = _mapped_face_key("sleep")
        face["until"] = time.time() + 0.16
        redraw(fade=False)
        root.after(180, maybe_restore_face)
    
    def wobble():
        bx, by = root.winfo_x(), root.winfo_y()
        for i, (ox, oy) in enumerate([(3, 0), (-2, 1), (0, 0)]):
            root.after(i * 110, lambda ox=ox, oy=oy: root.geometry(
                f"+{bx + ox}+{by + oy}"))
    
    def zzz_animation():
        """Zzz 飘动动画（打盹时用）。"""
        if not idle["sleep"]:
            return
        zzz["frame"] = (zzz["frame"] + 1) % 3
        zzz["pos"] += 0.5
        # 每帧重绘（带轻微位置偏移）
        if zzz["frame"] == 0:
            redraw("")
        root.after(500, zzz_animation)

    def idle_tick():
        try:
            now = time.time()
            mx, my = cursor_pos()

            # 光标靠近
            if mx is not None:
                d2 = (mx - (root.winfo_x() + cw() / 2)) ** 2 + \
                     (my - (root.winfo_y() + ch() / 2)) ** 2
                if not idle["near"] and d2 < 130 ** 2 and not idle["sleep"] \
                        and not face["key"]:
                    idle["near"] = True
                    face["key"] = _mapped_face_key("surprise")
                    face["until"] = now + 3.0
                    redraw(fade=True)
                elif idle["near"] and d2 > 210 ** 2:
                    idle["near"] = False
                    maybe_restore_face()

            # 随机小动作
            if st.get("idle_motion", True) and not idle["sleep"] \
                    and now >= idle["next"] and not face["key"]:
                idle["next"] = now + random.uniform(120, 480)
                act = random.choice(["blink", "wobble", "pat", "yawn"])
                if act == "blink":
                    blink()
                elif act == "wobble":
                    wobble()
                elif act == "pat":
                    flash("pat", random_bubble("pat"), 1500)
                else:
                    flash("yawn", random_bubble("yawn"), 1400)

            # 打盹
            if not idle["sleep"] and now - idle["last"] > 180:
                idle["sleep"] = True
                st["sleeping"] = True
                st["mood"] = "sleepy"
                save_state(st)
                flash("sleep", random_bubble("sleep"), 2200)
                # 启动 Zzz 动画
                root.after(1000, zzz_animation)

            # 时间提醒
            if st.get("reminder_enabled", True) and not idle["sleep"]:
                check_time_reminder()

        except Exception:
            pass
        root.after(3000, idle_tick)
    
    def check_time_reminder():
        """检查是否需要时间提醒（饭点、深夜等）。"""
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        last = st.get("last_reminder", "")
        
        # 避免重复提醒同一时间段
        if current_time == last:
            return
        
        # 饭点提醒
        for name, time_str in MEAL_TIMES:
            if current_time.startswith(time_str[:2]):
                hour_min = current_time[3:]
                if hour_min < "05":  # 刚过整点5分钟内
                    flash("surprise", f"该吃{name}啦～")
                    st["last_reminder"] = current_time
                    save_state(st)
                    return
        
        # 深夜提醒：每天只弹一次（current_time 是 HH:MM，字符串比较会让它每分钟都成立）
        if current_time >= LATE_NIGHT_START:
            day_key = now.strftime("%Y-%m-%d")
            if st.get("late_night_day") != day_key:
                st["late_night_day"] = day_key
                flash("sleep", random_bubble("late_night"))
                st["last_reminder"] = current_time
                save_state(st)
            return

        # 早起提醒：同样每天一次
        if current_time <= "06:00":
            day_key = now.strftime("%Y-%m-%d")
            if st.get("morning_day") != day_key:
                st["morning_day"] = day_key
                flash("surprise", "早呀～新的一天开始啦！")
                st["last_reminder"] = current_time
                save_state(st)
    
    # 全局热键：180ms 轮询一次，必须做「按下沿」检测，
    # 否则按住不放会每 180ms 反复切换一次穿透/显隐。
    hotkey_latch = {"p": False, "h": False, "r": False}

    def hotkey_tick():
        ctrl = key_held(0x11)
        alt = key_held(0x12)
        if ctrl and alt:
            for vk, slot, fn in ((0x50, "p", toggle_click),
                                 (0x48, "h", toggle_hidden),
                                 (0x52, "r", reset_pos)):
                down = key_held(vk)
                if down and not hotkey_latch[slot]:
                    fn()
                hotkey_latch[slot] = down
        else:
            hotkey_latch["p"] = hotkey_latch["h"] = hotkey_latch["r"] = False
        maybe_restore_face()
        root.after(180, hotkey_tick)
    
    # 构建菜单
    rows = build_rows()

    # 应用启动时的视觉状态
    if st.get("alpha", 100) != 100:
        set_alpha(root, int(st.get("alpha", 100)))
    if st.get("clickthrough", False):
        set_clickthrough(root, True)

    # 绑定鼠标事件（唤醒用）
    for seq in ("<Motion>", "<ButtonPress-1>", "<B1-Motion>"):
        root.bind(seq, lambda e: wake(), add="+")

    if st.get("hidden", False):
        root.withdraw()

    # 初始绘制
    initial_hint = LABELS.get(mascot_name, "")
    if st.get("sleeping"):
        initial_hint = "zzz..."
    redraw(initial_hint, fade=False)

    # 爱莉希雅 GIF 动画循环：推进帧号并立即重绘（不淡入，避免动画卡顿）
    def gif_tick():
        nonlocal mascot_name, scale, topmost
        global _last_external_mascot_at, _last_external_settings_at
        try:
            # 热更新主程序在外观页改的形象（无需重启桌宠）
            try:
                disk = json.loads(state_path().read_text(encoding="utf-8"))
                stamp = int(disk.get("mascot_from_main", 0) or 0)
                if stamp > _last_external_mascot_at:
                    new_m = disk.get("mascot")
                    if new_m in MASCOTS and new_m != mascot_name:
                        mascot_name = new_m
                        st["mascot"] = new_m
                        face["key"] = None
                        redraw(fade=False)
                    _last_external_mascot_at = stamp

                # 热更新主界面「设置 → 桌面桌宠」迁来的设置项
                sstamp = int(disk.get("settings_from_main", 0) or 0)
                if sstamp > _last_external_settings_at:
                    _last_external_settings_at = sstamp
                    # 置顶
                    if "topmost" in disk:
                        topmost = bool(disk.get("topmost", True))
                        st["topmost"] = topmost
                        root.attributes("-topmost", topmost)
                    # 鼠标穿透
                    if "clickthrough" in disk:
                        ct = bool(disk.get("clickthrough", False))
                        st["clickthrough"] = ct
                        set_clickthrough(root, ct)
                    # 透明度
                    if "alpha" in disk:
                        av = max(30, min(100, int(disk.get("alpha", 100) or 100)))
                        st["alpha"] = av
                        set_alpha(root, av)
                    # 大小
                    if "scale" in disk:
                        sv = max(60, min(160, int(disk.get("scale", 100) or 100)))
                        if sv != scale:
                            scale = sv
                            st["scale"] = sv
                            root.geometry(f"{cw()}x{ch()}")
                    # 待机动作 / 提醒
                    for _k in ("idle_motion", "reminder_enabled"):
                        if _k in disk:
                            st[_k] = bool(disk.get(_k, True))
                    # 归位
                    if disk.get("reset_pos_token"):
                        nx, ny = clamp_to_screens(
                            sw - cw() - 40, sh - ch() - 90, cw(), ch())
                        elastic_to(nx, ny)
                    save_state(st)
            except Exception:
                pass
            shown_now = face["key"] if (face["key"] and time.time() < face["until"]) else mascot_name
            if shown_now in ELYSIAN_FILE_MAP and shown_now in _GIF_FRAMES:
                frames = _GIF_FRAMES[shown_now]
                if frames:
                    _GIF_STATE["idx"] = (_GIF_STATE["idx"] + 1) % len(frames)
                    redraw(fade=False)
                    delay = int(frames[_GIF_STATE["idx"]][1])
                    root.after(max(40, delay), gif_tick)
                    return
            # 非 GIF 形象：高频检查主程序换主题/换形象（80ms 内生效），
            # 同时等用户切到爱莉希雅再启动动画。
            root.after(80, gif_tick)
        except Exception:
            root.after(80, gif_tick)

    # 启动定时器
    root.after(180, hotkey_tick)
    root.after(50, popup_click_poll)   # 全局鼠标轮询：点弹窗外部即关闭
    root.after(1500, idle_tick)
    root.after(300, gif_tick)          # 爱莉希雅逐帧动画

    root.mainloop()


# ============================================================
# 多入口分发：支持通过 main.exe --pet 调用
# ============================================================
def _dispatch():
    """处理命令行参数，支持 --help 等。"""
    import sys
    if len(sys.argv) > 1:
        if sys.argv[1] == "--help":
            print("爱莉希雅桌宠 · 使用方式:")
            print("  python nailong_pet.py          # 直接运行")
            print("  python main.py --pet           # 通过主程序调用")
            sys.exit(0)
    return False


if __name__ == "__main__":
    _dispatch()
    main()
