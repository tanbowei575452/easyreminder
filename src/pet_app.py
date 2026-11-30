# -*- coding: utf-8 -*-
"""轻记桌宠 · 独立小应用（tkinter + Pillow 渲染）

定位：待办工具的「任务陪伴宠」——先和任务系统联动，再做可爱互动，
低频克制，不闹腾、不抢焦点。

主要能力：
- 任务联动气泡：即将到期 / 逾期 / 完成 / 全部清零（差异化王牌）
- 鼠标穿透 + 显示隐藏（全局热键可恢复，防止点丢）
- 待机小动作：眨眼 / 轻晃 / 打哈欠 / 打盹 / 光标靠近好奇
- 标准化右键菜单 + 一键重置位置
- 拖拽回弹 + 屏幕边缘吸附
- 手势：单击摸头 / 双击 AI 对话 / 按住拖动
- 透明度调节、缩放、自定义形象上传
- 多显示器边界（clamp_to_screens）、单实例锁、状态持久化

运行：pythonw src\\pet_app.py
"""
import ctypes
import json
import os
import random
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageTk

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def _app_dir():
    """exe 所在目录（打包后）/ 项目根目录（源码运行）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT


def _assets_dir():
    # 外置优先，保证主程序/桌宠/浮窗读到同一份素材
    ext = _app_dir() / "assets"
    if ext.exists():
        return ext / "mascot"
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass) / "assets" / "mascot"
        if p.exists():
            return p
    return ROOT / "assets" / "mascot"


ASSETS = _assets_dir()

MONO_KEYS = ["mono_01", "mono_02", "mono_03", "mono_04", "mono_05"]
MASCOTS = MONO_KEYS + ["normal", "happy", "heart", "box", "sleep", "run",
           "pat", "sad", "angry", "cry",
           "ely_01", "ely_02", "ely_03", "ely_04", "ely_05", "ely_06",
           "ely_07", "ely_08", "ely_09", "ely_10", "ely_11", "ely_12",
           "ely_13", "ely_14", "ely_15", "ely_16", "ely_17"]
LABELS = {"mono_01": "小墨·发呆", "mono_02": "小墨·眨眼", "mono_03": "小墨·开心",
          "mono_04": "小墨·比心", "mono_05": "小墨·打盹",
          "normal": "平常", "happy": "开心", "heart": "比心", "box": "探头",
          "sleep": "打盹", "run": "冲冲", "pat": "拍拍", "sad": "委屈",
          "angry": "生气", "cry": "哭哭",
          "ely_01": "挥手问候", "ely_02": "眨眼比耶", "ely_03": "飞吻送心",
          "ely_04": "捧晶花",   "ely_05": "小弓瞄准", "ely_06": "吹花小号",
          "ely_07": "开心鼓掌", "ely_08": "托腮得意", "ely_09": "嘘小秘密",
          "ely_10": "歪头疑惑", "ely_11": "捧心许愿", "ely_12": "举手机自拍",
          "ely_13": "鼓脸小脾气", "ely_14": "害羞捂脸", "ely_15": "抱花小憩",
          "ely_16": "委屈泪汪汪", "ely_17": "轻舞欢呼"}
ELYSIAN_PREFIXES = tuple(f"ely_{i:02d}" for i in range(1, 18))

# 当前形象为爱莉希雅时，交互反馈的奶龙表情 key → 对应爱莉希雅表情
ELY_FLASH_MAP = {
    "heart": "ely_03", "love": "ely_03", "pat": "ely_14",
    "happy": "ely_07", "surprise": "ely_10", "normal": "ely_01",
    "sleep": "ely_15", "yawn": "ely_15", "spin": "ely_17",
    "jump": "ely_17", "sad": "ely_16", "angry": "ely_13",
    "cry": "ely_16",
}
MONO_FLASH_MAP = {
    "heart": "mono_04", "love": "mono_04", "pat": "mono_03",
    "happy": "mono_03", "surprise": "mono_02", "normal": "mono_01",
    "sleep": "mono_05", "yawn": "mono_05", "spin": "mono_03",
    "jump": "mono_03", "sad": "mono_01", "angry": "mono_01",
    "cry": "mono_01",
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


def _elysian_gif_path(mascot):
    """将 ely_XX 转换为实际 GIF 文件路径（素材在 elysian 子目录下）。"""
    real_name = ELYSIAN_FILE_MAP.get(mascot)
    if not real_name:
        return None
    # GIF 素材统一放在 assets/mascot/elysian/ 子目录，必须带上 elysian。
    for base in (ASSETS / "elysian", ASSETS):
        p = base / f"{real_name}.gif"
        if p.exists():
            return p          # 返回 Path：调用处用 .exists() / 传给 PIL
    return None


KEY = (255, 0, 255)          # 色键（洋红）：这个颜色的像素会被系统抠成透明
S = 2                        # 2 倍超采样
W, H = 132, 152              # 基准窗口尺寸（实际按 scale 缩放）
SOON_MIN = 30                # 距到期 <= 30 分钟算「快到时间」

# 成长：累积经验到阈值升级；不同等级解锁不同配饰/动作
LEVEL_EXP = [0, 10, 25, 50, 90, 150, 240]   # 索引即等级，值为累计经验门槛
ACCESSORY_AT = {2: "scarf", 4: "hat"}       # 等级 → 解锁的配饰
LEVEL_TITLES = {1: "初见", 2: "熟悉", 3: "好朋友", 4: "贴贴", 5: "形影不离", 6: "守护", 7: "满级"}


def level_of(exp):
    lv = 1
    for i, need in enumerate(LEVEL_EXP):
        if exp >= need:
            lv = i + 1
    return min(lv, len(LEVEL_EXP))


def next_level_exp(exp):
    lv = level_of(exp)
    return LEVEL_EXP[lv] if lv < len(LEVEL_EXP) else None


FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf", r"C:\Windows\Fonts\simhei.ttf",
]


def _font(size):
    from PIL import ImageFont
    for p in FONT_CANDIDATES:
        try:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def data_file():
    """找到主程序当前正在用的数据文件。

    主程序是「便携优先」（程序目录 .qingji_data），老版本在 ~/.qingji。
    两个都在时取修改时间最新的那个——主程序往哪写，桌宠就跟着读哪份，
    避免桌宠拿着旧文件做任务联动，永远看不到刚完成的事项。
    """
    name = "qingji_data.json"
    app = _app_dir()
    candidates = []
    for env in ("FLET_APP_STORAGE_DATA", "FLET_APP_STORAGE_CACHE"):
        v = os.environ.get(env)
        if v:
            candidates.append(Path(v) / name)
    # 打包后与主程序 _pick_data_dir 保持同一套候选顺序
    candidates.append(app / ".qingji_data" / name)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "轻记" / "data" / name)
    candidates.append(ROOT / ".qingji_data" / name)
    try:
        candidates.append(Path.home() / ".qingji" / name)
    except Exception:
        pass
    try:
        candidates.append(Path(os.path.abspath(".")) / ".qingji_data" / name)
    except Exception:
        pass
    best, best_mt = None, -1.0
    for p in candidates:
        try:
            if p.exists():
                mt = p.stat().st_mtime
                if mt > best_mt:
                    best, best_mt = p, mt
        except Exception:
            continue
    return best if best is not None else (ROOT / ".qingji_data" / name)


def load_items():
    try:
        d = json.load(open(data_file(), encoding="utf-8"))
        items = [x for x in d.get("items", []) if not x.get("done")]
        items.sort(key=lambda x: (not x.get("pinned", False),
                                  -int(x.get("createdAt", 0) or 0)))
        return items, len(d.get("items", [])), d
    except Exception:
        return [], 0, {}


def state_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "轻记桌宠.json"


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    try:
        state_path().write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


# 新增字段的默认值：老状态文件缺这些键时用这里补齐，不改 load/save 结构
PET_DEFAULTS = {
    "mascot": "mono_01",
    "topmost": True,
    "x": None,          # None 表示交给启动时的屏幕计算
    "y": None,
    "ai_key": "",
    "ai_enabled": True,   # AI 总开关，可一键关闭
    "love": 0,            # 亲密度：摸头/完成事项时累积
    "sleeping": False,    # 打盹状态是否持久化
    "mood": "normal",     # 情绪：跟随亲密度/打盹变化，重启后保留
    "hidden": False,      # 显示/隐藏桌宠
    "clickthrough": False,  # 鼠标穿透：鼠标直接穿过桌宠
    "alpha": 100,         # 透明度 30-100
    "scale": 100,         # 形象缩放 60-160（百分比）
    "task_link": True,    # 任务联动气泡总开关
    "idle_motion": True,  # 待机小动作总开关
    "custom_mascot": "",  # 用户自定义形象图片路径（空=用内置素材）
    # —— 奶龙表现层 ——
    "level": 1,           # 成长等级：随好感度提升
    "exp": 0,             # 成长经验：摸头/投喂/完成任务累积
    "feed": 0,            # 投喂次数：喂多了会"圆滚滚"
    "sound": True,        # 音效总开关
    "volume": 60,         # 音量 0-100（合成音相对音量）
    "accessory": "",      # 已解锁并在显示的配饰：hat / scarf / ""
    "roam": True,         # 待机溜达开关（追光标/边缘慢走）
    "time_tips": True,    # 护眼/饭点/深夜时间提示开关
}


def sget(st, key):
    """安全读取状态键，缺省时返回默认值（不改 st，读取方自行 .setdefault）。"""
    v = st.get(key, PET_DEFAULTS.get(key))
    return PET_DEFAULTS.get(key) if v is None and key in ("x", "y") else v


MENU_W = 196
ROW_H = 29
SEP_H = 9
MPAD = 6

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


# ---------------- Windows 小工具（失败一律降级，绝不拖垮启动） ----------------
def win_hwnd(root):
    try:
        return int(root.frame(), 16)
    except Exception:
        try:
            return root.winfo_id()
        except Exception:
            return None


def set_clickthrough(root, on):
    """WS_EX_TRANSPARENT：开启后所有鼠标事件穿过桌宠。"""
    try:
        import ctypes
        h = win_hwnd(root)
        if not h:
            return False
        u = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x00000020
        get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        # 64 位下句柄/样式是 64 位，用 c_ssize_t 避免截断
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
    """分层窗口整体透明度；保留色键透明（透明色 + alpha 同时生效）。"""
    try:
        import ctypes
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
        import ctypes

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


def parse_remind(s):
    """和主程序同口径：把提醒时间字符串解析成 datetime，失败返回 None。"""
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None


def task_snapshot():
    """读任务数据，生成联动所需的状态快照。"""
    try:
        d = json.load(open(data_file(), encoding="utf-8"))
        items = d.get("items", [])
    except Exception:
        return None
    now = datetime.now()
    pending = [x for x in items if not x.get("done")]
    soon, overdue = [], []
    for x in pending:
        dt = parse_remind(x.get("remindAt"))
        if not dt:
            continue
        mins = (dt - now).total_seconds() / 60.0
        if mins < 0:
            overdue.append(x)
        elif mins <= SOON_MIN:
            soon.append(x)
    return {"done": len(items) - len(pending), "pending": len(pending),
            "total": len(items), "soon": soon, "overdue": overdue}


# ---------------- 奶声音效（系统合成，无外部音频文件依赖） ----------------
def play_sound(kind, volume=60, enabled=True):
    """短促合成音：tap 戳戳 / happy 开心 / feed 吧唧 / sleep 呼噜 / level 升级。
    全部用 winsound 生成，不依赖任何音频素材；失败一律静默降级。"""
    if not enabled or volume <= 0:
        return
    try:
        import winsound
        v = max(0, min(100, int(volume)))
        # 频率与时长表：奶声偏高频短促，避免刺耳
        notes = {
            "tap":   [(660, 60), (880, 50)],
            "happy": [(740, 70), (990, 70), (1320, 90)],
            "feed":  [(520, 80), (620, 90)],
            "sleep": [(330, 160), (262, 220)],
            "level": [(660, 90), (880, 90), (1170, 140)],
            "angry": [(300, 120), (240, 160)],
        }
        for freq, dur in notes.get(kind, notes["tap"]):
            winsound.Beep(int(freq), int(dur * (0.6 + v / 250.0)))
    except Exception:
        pass


def make_custom_image(src, dst):
    """轻量自定义形象：限尺寸、四角取色抠背景、存成透明 png。"""
    im = Image.open(src).convert("RGBA")
    if max(im.size) > 2000:
        im.thumbnail((2000, 2000), Image.LANCZOS)
    w, h = im.size
    pts = [im.getpixel((0, 0)), im.getpixel((w - 1, 0)),
           im.getpixel((0, h - 1)), im.getpixel((w - 1, h - 1))]
    bg = tuple(sum(int(p[i]) for p in pts) // 4 for i in range(3))
    px = im.load()
    tol = 40
    for yy in range(h):
        for xx in range(w):
            r, g, b, a = px[xx, yy]
            if a > 8 and abs(r - bg[0]) < tol and abs(g - bg[1]) < tol \
                    and abs(b - bg[2]) < tol:
                px[xx, yy] = (r, g, b, 0)
    im.save(dst)
    return dst


def _today_brief(limit=5):
    items, total, raw = load_items()
    titles = [str(x.get("title", ""))[:12] for x in items[:limit]]
    done = len(raw.get("items", [])) - len(items)
    head = f"总共 {total} 件，已完成 {done} 件，还剩 {len(items)} 件未完成。"
    if titles:
        head += "未完成的：" + "、".join(titles) + "。"
    return head


def ask_deepseek(key, question, model="deepseek-chat", history=None):
    """调 DeepSeek 官方接口；返回 (回答, 错误)。
    API Key 只放在本地请求头里，绝不会写进消息内容上传。"""
    import urllib.request
    import urllib.error
    messages = [
        {"role": "system",
         "content": "你是「轻记」桌面上的小宠物，名字叫小轻。"
                    "说话短、口语、温柔，最多三句，不用 Markdown。"
                    "用户问待办相关时，参考下面这份今天的清单："
                    + _today_brief(limit=5)},
    ]
    if history:
        messages.extend(list(history)[-12:])
    else:
        messages.append({"role": "user", "content": question})
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 260,
        "stream": False,
    }
    req = urllib.request.Request(
        DEEPSEEK_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]["content"].strip()
        return msg, None
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "ignore")
        except Exception:
            body = ""
        if e.code == 401:
            return None, "API Key 不对，右键 → 设置 API Key 改一下"
        if e.code == 402:
            return None, "DeepSeek 账户余额不够啦"
        if e.code == 429:
            return None, "问得太快，等一下下"
        return None, f"接口返回 {e.code}：{body[:80]}"
    except Exception as e:
        return None, f"连不上：{str(e)[:60]}"


def render_menu(rows, hover=-1, accent=(63, 201, 160)):
    """画一张圆角白卡菜单；hover 指到哪一行就高亮哪行。"""
    h = MPAD * 2
    for r in rows:
        h += SEP_H if r[0] == "sep" else ROW_H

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
    for i, r in enumerate(rows):
        if r[0] == "sep":
            d.line([(MPAD * 2 + 8, y + SEP_H), (W2 - MPAD * 2 - 10, y + SEP_H)],
                   fill=(238, 243, 240, 255), width=2)
            y += SEP_H * 2
            continue
        if i == hover:
            d.rounded_rectangle([MPAD * 2, y + 2, W2 - MPAD * 2 - 6, y + ROW_H * 2 - 4],
                                radius=14, fill=(*accent, 30))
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


def _open_gif_frames(gif_path, target_size):
    """打开 GIF 文件，逐帧提取并缩放至 target_size，返回 [(pil_img, duration_ms), ...]。
    失败时返回 None（调用方回退到单帧 PNG）。"""
    try:
        from PIL import Image as _PIL
        gif = _PIL.open(gif_path)
        nf = getattr(gif, "n_frames", 1)
        if nf < 1:
            return None
        frames = []
        for i in range(nf):
            gif.seek(i)
            # GIF 可能使用 PALETTE 模式，转成 RGBA 保留透明
            frame = gif.convert("RGBA")
            # 缩放到目标尺寸（保持宽高比）
            ts = target_size
            if frame.width != ts[0] or frame.height != ts[1]:
                frame = frame.resize(ts, _PIL.LANCZOS)
            dur = gif.info.get("duration", 80) or 80
            frames.append((frame, int(dur)))
        return frames
    except Exception:
        return None


def _gif_to_colorkey_frame(frames, scale=3):
    """把一帧 GIF 帧转成色键图（同 render_pet 末尾处理），返回 flat RGB。"""
    from PIL import Image as _PIL
    img, dur = frames[0]
    canvas = _PIL.new("RGBA", (img.width * scale, img.height * scale), (0, 0, 0, 0))
    canvas.alpha_composite(img, (0, 0))
    canvas = canvas.resize((img.width, img.height), _PIL.LANCZOS)
    r, g, b, a = canvas.split()
    a = a.point(lambda v: 255 if v >= 150 else 0)
    canvas = _PIL.merge("RGBA", (r, g, b, a))
    flat = _PIL.new("RGB", (canvas.width, canvas.height), KEY)
    flat.paste(canvas, (0, 0), canvas)
    return flat


def render_pet(mascot, done=0, total=0, accent=(63, 201, 160), hint="",
               w=W, h=H, custom=None, accessory="", sparkle=0, squash=0.0):
    """只画吉祥物本体：透明的地方留成色键，窗口就是一只宠物。

    accessory: 叠加配饰 hat / scarf（跟随等级解锁）。
    sparkle:   撒星星粒子进度 0.0~1.0，>0 时在四周画旋转小星。
    squash:    落地压扁量 0.0~1.0（拖拽松手时"啪"地一下）。
    """
    SCALE = 3
    # ── GIF 动图支持：优先走逐帧渲染路径 ──
    is_gif = False
    gif_frames = None
    # 爱莉希雅素材需要文件名映射
    if mascot in ELYSIAN_FILE_MAP:
        gif_path_candidate = _elysian_gif_path(mascot) or (ASSETS / f"{mascot}.gif")
    else:
        gif_path_candidate = ASSETS / f"{mascot}.gif"
    if custom and str(custom).lower().endswith(".gif"):
        gif_path_candidate = Path(custom)
    if gif_path_candidate.exists():
        target_sz = (w * SCALE, h * SCALE)
        gif_frames = _open_gif_frames(gif_path_candidate, target_sz)
        if gif_frames:
            is_gif = True
            # GIF 动图不使用配饰/粒子效果（已包含完整动画）
            frame_img, dur = gif_frames[0]
            canvas = Image.new("RGBA", (w * SCALE, h * SCALE), (0, 0, 0, 0))
            canvas.alpha_composite(frame_img, (0, 0))
            r, g, b, a = canvas.split()
            a = a.point(lambda v: 255 if v >= 150 else 0)
            canvas = Image.merge("RGBA", (r, g, b, a))
            flat = Image.new("RGB", (w, h), KEY)
            flat.paste(canvas.resize((w, h), Image.LANCZOS), (0, 0),
                       canvas.resize((w, h), Image.LANCZOS))
            return flat, dur  # 返回 (图像, 帧间隔ms)，调用方处理后续帧
    # ── 普通 PNG 静态图 ──
    canvas = Image.new("RGBA", (w * SCALE, h * SCALE), (0, 0, 0, 0))
    mpath = Path(custom) if custom and Path(custom).exists() else ASSETS / f"{mascot}.png"
    if not mpath.exists() and mascot in MONO_KEYS:
        mpath = ASSETS / "mono" / f"{mascot}.png"
    try:
        m = Image.open(mpath).convert("RGBA")
        target_h = (h - 10) * SCALE
        k = target_h / float(m.height)
        mw = max(1, int(m.width * k))
        m = m.resize((mw, target_h), Image.LANCZOS)
        if squash > 0:
            # 压扁：横向变宽、纵向变矮，底部对齐（落地手感）
            sw = int(mw * (1 + 0.22 * squash))
            sh = int(target_h * (1 - 0.18 * squash))
            m = m.resize((sw, sh), Image.LANCZOS)
        px = (canvas.width - m.width) // 2
        py = canvas.height - m.height
        canvas.alpha_composite(m, (px, py))

        if accessory and not custom:
            # 用素材里的实际不透明像素边界定位配饰，避开 PNG 四周留白
            alpha = m.getchannel("A")
            box = alpha.point(lambda v: 255 if v > 120 else 0).getbbox()
            d = ImageDraw.Draw(canvas)
            if box:
                bx0, by0, bx1, by1 = box
                bx0 += px; by0 += py; bx1 += px; by1 += py
                ax = (bx0 + bx1) // 2
                body_w = bx1 - bx0
                if accessory == "hat":
                    # 小黄帽：压在头顶实体上，帽檐搭下来
                    hy = by0 + int(body_w * 0.06)
                    hw = int(body_w * 0.52)
                    d.polygon([(ax - hw // 2, hy), (ax + hw // 2, hy),
                               (ax + hw // 3, hy - int(hw * 0.8)),
                               (ax - hw // 3, hy - int(hw * 0.8))],
                              fill=(233, 107, 107, 255))
                    d.ellipse([ax - hw * 0.62, hy - 5, ax + hw * 0.62, hy + 9],
                              fill=(209, 84, 84, 255))
                elif accessory == "scarf":
                    # 围巾：围在头部下方（约实体高度 1/3 处）
                    sy = by0 + int((by1 - by0) * 0.34)
                    sw2 = int(body_w * 0.72)
                    th = max(10, int(body_w * 0.11))
                    d.rounded_rectangle([ax - sw2 // 2, sy, ax + sw2 // 2, sy + th],
                                        radius=th // 2, fill=(110, 157, 209, 255))
                    d.rounded_rectangle([ax + sw2 // 4, sy + th - 2,
                                         ax + sw2 // 2 + 2, sy + th * 3],
                                        radius=th // 2, fill=(90, 137, 189, 255))
    except Exception as e:
        print("画吉祥物失败:", e)

    if sparkle > 0:
        _draw_sparkles(canvas, sparkle)

    canvas = canvas.resize((w, h), Image.LANCZOS)
    r, g, b, a = canvas.split()
    a = a.point(lambda v: 255 if v >= 150 else 0)
    canvas = Image.merge("RGBA", (r, g, b, a))
    flat = Image.new("RGB", (w, h), KEY)
    flat.paste(canvas, (0, 0), canvas)
    return flat


def _draw_sparkles(canvas, p):
    """撒星星：8 颗小星绕宠身外圈，随进度 p 旋转 + 向外扩散。"""
    try:
        d = ImageDraw.Draw(canvas)
        cx, cy = canvas.width / 2, canvas.height / 2
        import math
        for i in range(8):
            ang = (i / 8.0) * math.tau + p * math.pi
            rad = min(cx, cy) * (0.62 + 0.30 * p)
            sx = cx + math.cos(ang) * rad
            sy = cy + math.sin(ang) * rad * 0.85
            if not (8 < sx < canvas.width - 8 and 8 < sy < canvas.height - 8):
                continue
            size = 11 * (1 - 0.3 * p)
            fade = 255 - int(70 * p)
            col = (255, 216 - int(50 * p), 84, fade)
            # 四角星芒 + 中心亮点
            d.line([(sx - size, sy), (sx + size, sy)], fill=col, width=3)
            d.line([(sx, sy - size), (sx, sy + size)], fill=col, width=3)
            d.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 250, 210, fade))
    except Exception:
        pass


def _screens():
    """枚举所有显示器的工作区（多屏时只看主屏会把它锁在左边）。"""
    rects = []
    try:
        import ctypes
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
    """多显示器边界：保证桌宠至少有一半留在某块屏幕内，跨屏摆放照常。"""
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
    """松开拖拽时：离某屏幕边缘很近就吸附贴边。"""
    for (l, t, r, b) in _screens():
        if l <= x + w / 2 <= r and t <= y + h / 2 <= b:
            th = 26
            if abs(x - l) < th:
                x = l
            elif abs((x + w) - r) < th:
                x = r - w
            if abs(y - t) < th:
                y = t
            elif abs((y + h) - b) < th:
                y = b - h
            return x, y
    return x, y


LOCK_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "轻记桌宠.lock"


def _pid_alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
            return True
    except Exception:
        pass
    return False


_MUTEX = None


def already_running():
    """Windows 命名互斥体做单实例：原子操作，无文件锁的竞态/过期 PID 问题。

    互斥体句柄由模块级变量持有（进程存活期间不释放），第二个实例创建同名
    互斥体时会拿到 ERROR_ALREADY_EXISTS，立即退出。非 Windows 环境回退到文件锁。
    """
    global _MUTEX
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.CreateMutexW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL, wintypes.LPCWSTR]
        k.CreateMutexW.restype = wintypes.HANDLE
        mutex = k.CreateMutexW(None, False, "Local\\QingJiPetSingleInstance")
        # ERROR_ALREADY_EXISTS = 183
        if ctypes.get_last_error() == 183 or k.GetLastError() == 183:
            k.CloseHandle(mutex)
            return True
        _MUTEX = mutex
        # 同步写一次锁文件，方便外部查看/兼容旧逻辑
        try:
            LOCK_PATH.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
        except Exception:
            pass
        return False
    except Exception:
        pass
    # 回退：旧文件锁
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
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        if int(info.get("pid", 0)) == os.getpid():
            LOCK_PATH.unlink()
    except Exception:
        pass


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
    mascot_name = st.get("mascot", "mono_01")
    # 奶龙为第二套内置方案；只有完全未知的形象才回落到默认爱莉希雅
    if mascot_name not in MASCOTS:
        mascot_name = "mono_01"
    st["mascot"] = mascot_name
    topmost = bool(st.get("topmost", True))
    ai_enabled = bool(st.get("ai_enabled", True))
    sleeping_restore = bool(st.get("sleeping", False))
    scale = max(60, min(160, int(st.get("scale", 100) or 100)))
    st["scale"] = scale

    def cw():
        return max(60, int(W * scale / 100.0))

    def ch():
        return max(70, int(H * scale / 100.0))

    root = tk.Tk()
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
    items, total, raw = load_items()
    done = len(raw.get("items", [])) - len(items)

    def themes_accent():
        t = str(raw.get("theme", "mint"))
        return {"mint": (63, 201, 160), "sky": (79, 155, 240),
                "sakura": (238, 147, 177), "sunset": (239, 162, 92),
                "lavender": (169, 139, 232), "forest": (95, 201, 141)}.get(
            t, (63, 201, 160))

    accent = themes_accent()

    # 临时表情覆盖（任务联动 / 待机动画用），不污染用户选定的 mascot
    face = {"key": None, "until": 0.0}

    # ---------------- 短气泡提示 ----------------
    bubble = {"win": None, "job": None}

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

    def show_bubble(text, keep=8000):
        text = str(text or "").strip()
        if not text:
            return
        # 桌宠被隐藏 / 鼠标穿透时不弹气泡：气泡是独立窗口，不受 root.withdraw 影响，
        # 否则「隐藏桌宠」后仍会不断冒出白色气泡，穿透过后气泡还会挡住点击。
        if st.get("hidden") or st.get("clickthrough"):
            close_bubble()
            return
        close_bubble()
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF", highlightthickness=0)
        # 点气泡本身也能关掉它（原来气泡完全无法点掉，只能等超时）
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
        bubble["job"] = root.after(keep, close_bubble)

    # 打盹状态跨重启保留
    idle = {"last": time.time(), "sleep": sleeping_restore,
            "near": False, "next": time.time() + random.uniform(120, 480)}
    # 任务联动快照与冷却
    link = {"snap": None, "last": {}, "seen_over": set(), "seen_soon": set(),
            "last_tips": {}, "last_roam": 0.0}
    # 全局热键边沿检测
    latch = {"p": False, "h": False, "r": False}
    # 单击/双击判定
    click_job = {"id": None}
    # GIF 逐帧播放管理
    gif_timer = {"job": None}   # root.after job id
    gif_frames_cache = {}       # mascot_name -> [(pil, dur), ...]

    def _show_gif_frame(img, dur, mascot_key, cache):
        """只显示一帧 GIF，不负责调度（调度统一由 _play_gif_next 负责，
        避免两个函数互相调度造成定时器指数增长）。"""
        try:
            ph = ImageTk.PhotoImage(img)
            holder["img"] = ph
            canvas.delete("all")
            canvas.create_image(0, 0, anchor="nw", image=ph)
        except Exception:
            pass

    def _play_gif_next(mascot_key, cache):
        """播放 GIF 的下一帧（循环），单链调度。"""
        if mascot_key not in cache:
            return
        frames = cache[mascot_key]
        if not frames:
            return
        cur_idx = gif_timer.get("idx", 0) % len(frames)
        gif_timer["idx"] = cur_idx
        img, dur = frames[cur_idx]
        _show_gif_frame(img, dur, mascot_key, cache)
        gif_timer["idx"] = (cur_idx + 1) % len(frames)
        gif_timer["job"] = root.after(max(40, dur),
                                      lambda: _play_gif_next(mascot_key, cache))

    def _stop_gif():
        """停止当前 GIF 播放。"""
        if gif_timer.get("job"):
            try:
                root.after_cancel(gif_timer["job"])
            except Exception:
                pass
            gif_timer["job"] = None
        gif_timer["idx"] = 0

    def wake():
        idle["last"] = time.time()
        if idle["sleep"]:
            idle["sleep"] = False
            st["sleeping"] = False
            st["mood"] = "normal"
            save_state(st)
            redraw(LABELS.get(mascot_name, ""), fade=False)
            close_bubble()

    def redraw(hint="", fade=True, sparkle=0.0, squash=0.0):
        nonlocal items, total, done, accent
        items, total, raw = load_items()
        done = len(raw.get("items", [])) - len(items)
        accent = themes_accent()
        key = face["key"] if (face["key"] and time.time() < face["until"]) else None
        shown = key or mascot_name
        custom = st.get("custom_mascot", "") if shown == mascot_name else None
        # 配饰只在"本体表情"时叠加，临时表情/自定义形象不叠，避免错位
        accessory = st.get("accessory", "") if shown == mascot_name and not custom else ""
        result = render_pet(shown, done, total, accent, hint,
                            w=cw(), h=ch(), custom=custom,
                            accessory=accessory, sparkle=sparkle, squash=squash)
        # render_pet 返回 (img, dur) 表示是 GIF 动图，需要逐帧播放
        if isinstance(result, tuple):
            _stop_gif()
            img, dur = result
            # 预热缓存
            if shown not in gif_frames_cache:
                gif_path = _elysian_gif_path(shown) or (ASSETS / f"{shown}.gif")
                if gif_path.exists():
                    ts = (cw() * 3, ch() * 3)
                    gif_frames_cache[shown] = _open_gif_frames(gif_path, ts) or []
            if shown in gif_frames_cache and gif_frames_cache[shown]:
                gif_timer["idx"] = 0
                # 走统一调度链：显示第 0 帧并只注册一个定时器
                _play_gif_next(shown, gif_frames_cache)
            return
        img = result
        old = holder.get("pil")
        # 粒子/压扁是逐帧动画，不能被淡入混合冲淡
        if sparkle > 0 or squash > 0:
            fade = False
        if fade and old is not None and old.size == img.size:
            holder["pil"] = img.copy()

            def step(i):
                mix = Image.blend(old.convert("RGB"), img.convert("RGB"),
                                  min(1.0, i / 5.0))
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

    def flash(key, text="", hold=2600):
        """临时切表情（+可选气泡），到点自动恢复用户选定的形象。"""
        # 爱莉希雅形象下，交互反馈映射到对应爱莉希雅，避免闪回奶龙图片
        if mascot_name in MONO_KEYS and key in MONO_FLASH_MAP:
            key = MONO_FLASH_MAP[key]
        elif mascot_name.startswith("ely_") and key in ELY_FLASH_MAP:
            key = ELY_FLASH_MAP[key]
        face["key"] = key if key in MASCOTS else None
        face["until"] = time.time() + hold / 1000.0
        redraw(text)

    def maybe_restore_face():
        if not face["key"]:
            return
        if time.time() >= face["until"]:
            face["key"] = None
            redraw(fade=True)

    redraw("打个盹…" if sleeping_restore else LABELS.get(mascot_name, ""),
           fade=False)

    # 应用启动时恢复的视觉状态
    if st.get("alpha", 100) != 100:
        set_alpha(root, int(st.get("alpha", 100)))
    if st.get("clickthrough", False):
        set_clickthrough(root, True)

    # ---------------- 任务联动气泡（差异化王牌） ----------------
    def _can(key, cooldown):
        now = time.time()
        if now - link["last"].get(key, 0) < cooldown:
            return False
        link["last"][key] = now
        return True

    def sparkle_burst(hint="", face_key="heart", hold=2200):
        """撒星星粒子动画：连续几帧渲染，粒子旋转扩散后自动恢复。"""
        face["key"] = face_key
        face["until"] = time.time() + hold / 1000.0
        steps = 8
        def frame(i):
            p = i / float(steps)
            redraw(hint if i == 0 else "", sparkle=p)
            if i < steps:
                root.after(90, lambda: frame(i + 1))
            else:
                redraw()
        frame(0)

    def celebrate():
        play_sound("happy", st.get("volume", 60), st.get("sound", True))
        sparkle_burst("全部完成！撒花 🎉", face_key="heart", hold=3600)
        root.after(2200, lambda: (face.update(key="happy", until=time.time() + 2.4),
                                  redraw("今天你超棒的！")))

    # ---------------- 奶龙成长 / 投喂 / 情绪表演 ----------------
    def add_exp(n, reason=""):
        """加经验并检查升级；升级时解锁配饰并庆祝。"""
        st["exp"] = int(st.get("exp", 0) or 0) + n
        st["love"] = int(st.get("love", 0) or 0) + (1 if n <= 2 else 2)
        old_lv = level_of(st["exp"] - n)
        lv = level_of(st["exp"])
        unlocked = None
        for need_lv, acc in ACCESSORY_AT.items():
            if old_lv < need_lv <= lv:
                unlocked = acc
        st["level"] = lv
        save_state(st)
        if unlocked:
            st["accessory"] = unlocked
            save_state(st)
            play_sound("level", st.get("volume", 60), st.get("sound", True))
            sparkle_burst(f"升级啦！Lv.{lv} · {LEVEL_TITLES.get(lv, '成长中')} 解锁新配饰",
                          face_key="happy", hold=3200)
        return lv, unlocked

    def angry_poke():
        """连续快戳：鼓腮扭头不理人，过一会儿消气。"""
        if face.get("angry_until", 0) > time.time():
            return
        face["angry_until"] = time.time() + 6
        face["key"] = "angry"
        face["until"] = time.time() + 6
        play_sound("angry", st.get("volume", 60), st.get("sound", True))
        redraw("哼！一直戳我会闹脾气的～")
        root.after(6000, lambda: (face.update(angry_until=0, key=None, until=0),
                                  redraw("好啦好啦，不生气了 ♥")))

    def do_trick():
        """右键菜单：表演一套小舞蹈（蹦跳 + 转圈 + 比心）。"""
        seq = [("happy", "看我跳舞～"), ("run", ""), ("pat", ""), ("heart", "比心收尾 ♥")]
        def play(i):
            if i >= len(seq):
                redraw()
                return
            k, txt = seq[i]
            face["key"] = k
            face["until"] = time.time() + 0.9
            redraw(txt, fade=False)
            if i == 0:
                play_sound("happy", st.get("volume", 60), st.get("sound", True))
            root.after(900, lambda: play(i + 1))
        play(0)

    def feed():
        """小投喂：啃零食开心打滚，喂多了圆滚滚（累计次数）。"""
        st["feed"] = int(st.get("feed", 0) or 0) + 1
        add_exp(2, "feed")
        play_sound("feed", st.get("volume", 60), st.get("sound", True))
        n = st["feed"]
        if n % 5 == 0:
            msg = "吃太多啦，圆滚滚了～ ♥"
        elif n % 3 == 0:
            msg = "好吃！再来一口～"
        else:
            msg = "啊呜，谢谢投喂！"
        flash("happy", msg, hold=2200)

    def wish():
        """深夜长按彩蛋：星光许愿动画 + 温柔台词。"""
        hour = datetime.now().hour
        if not (22 <= hour or hour < 5):
            flash("heart", "星光只在夜深时降临哦～")
            return
        play_sound("level", st.get("volume", 60), st.get("sound", True))
        sparkle_burst("夜深了，和我一起许个愿吧 ✨ 愿你今晚睡个好觉",
                      face_key="heart", hold=3800)

    def check_tasks():
        if not st.get("task_link", True):
            return
        snap = task_snapshot()
        if not snap:
            return
        prev = link["snap"]
        if prev is not None:
            # 完成（只认新增完成，且有冷却）
            if snap["done"] > prev["done"] and _can("done", 30):
                n = snap["done"] - prev["done"]
                add_exp(2 * n, "done")
                play_sound("happy", st.get("volume", 60), st.get("sound", True))
                flash("happy", f"太棒啦！完成 {n} 件 ✅")
            # 全部清零（从有待办 → 0，且本来有事项）
            elif prev["pending"] > 0 and snap["pending"] == 0 \
                    and snap["total"] > 0 and _can("clear", 120):
                add_exp(5, "clear")
                celebrate()
            # 逾期：只提示新冒出来的逾期项
            over_ids = {x.get("id") for x in snap["overdue"]}
            new_over = [x for x in snap["overdue"]
                        if x.get("id") not in link["seen_over"]]
            if new_over and _can("over", 600):
                flash("sad", f"有 {len(new_over)} 件事过期啦，抱抱～")
            link["seen_over"] = over_ids
            # 即将到期：只提示新进入窗口的
            soon_ids = {x.get("id") for x in snap["soon"]}
            new_soon = [x for x in snap["soon"]
                        if x.get("id") not in link["seen_soon"]]
            if new_soon and not new_over and _can("soon", 600):
                flash("normal", f"还有 {len(new_soon)} 件事快到时间啦")
            link["seen_soon"] = soon_ids
        else:
            # 首次快照只建基线，不弹（避免启动就把历史逾期全报一遍）
            link["seen_over"] = {x.get("id") for x in snap["overdue"]}
            link["seen_soon"] = {x.get("id") for x in snap["soon"]}
        link["snap"] = snap

    # ---------------- 浮窗统一「点外部关闭」管理 ----------------
    _outside_bindings = {}  # win_id -> (close_fn, bound_cb)

    def stop_outside(win=None):
        """取消指定窗口的外部点击监听；不传 win 则清空所有。"""
        to_remove = []
        for win_id, (close_fn, cb) in _outside_bindings.items():
            if win is not None and win_id != id(win):
                continue
            try:
                root.unbind_all("<ButtonPress-1>", cb)
            except Exception:
                pass
            to_remove.append(win_id)
        for wid in to_remove:
            _outside_bindings.pop(wid, None)

    def watch_outside(win, close_fn):
        """点击窗口外部时关闭该窗口；支持多窗口共存。"""
        win_id = id(win)
        # 先取消旧绑定
        if win_id in _outside_bindings:
            old_cb = _outside_bindings[win_id][1]
            try:
                root.unbind_all("<ButtonPress-1>", old_cb)
            except Exception:
                pass
            del _outside_bindings[win_id]

        def on_press(e):
            try:
                wx = win.winfo_rootx()
                wy = win.winfo_rooty()
                ww = win.winfo_width()
                wh = win.winfo_height()
            except Exception:
                return
            inside = (wx <= e.x_root <= wx + ww and
                      wy <= e.y_root <= wy + wh)
            if not inside:
                close_fn()

        _outside_bindings[win_id] = (close_fn, on_press)
        root.bind_all("<ButtonPress-1>", on_press, add="+")

    # ---------------- 今日卡片 ----------------
    card = {"win": None}

    def close_card(_e=None):
        w = card["win"]
        if w is not None:
            card["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass

    def complete_next_task():
        """完成下一件待办：读取第一件事，标记 done，更新数据，给宠物反馈。"""
        try:
            d = json.load(open(data_file(), encoding="utf-8"))
            items = d.get("items", [])
            pending = [x for x in items if not x.get("done")]
            if not pending:
                show_bubble("今天所有事都做完啦～")
                return
            # 选未完成的第一个（按创建时间倒序）
            target = pending[0]
            tid = target.get("id")
            _today = time.strftime("%Y-%m-%d")
            for it in items:
                if it.get("id") == tid:
                    if it.get("type") in ("habit", "limit"):
                        # 习惯/约束只打卡当天，不永久完成
                        days = it.setdefault("checkinDays", [])
                        if _today not in days:
                            days.append(_today)
                    else:
                        it["done"] = True
                        it["doneAt"] = int(time.time() * 1000)
                    break
            d["items"] = items
            # 原子写，避免半写损坏数据
            _df = data_file()
            _tmp = _df + ".pet-tmp"
            with open(_tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
                f.flush()
                os.replace(_tmp, _df)
            add_exp(2, "done_quick")
            play_sound("happy", st.get("volume", 60), st.get("sound", True))
            flash("happy", f"搞定啦！{str(target.get('title', '任务'))[:12]} ✅")
            # 刷新卡片
            if card["win"] is not None:
                try:
                    close_card()
                    root.after(300, show_card)
                except Exception:
                    pass
        except Exception as e:
            print("快速完成失败:", e)
            show_bubble("操作失败，请稍后再试")

    def task_stats():
        """任务统计概览：已完成/未完成/逾期数量。"""
        snap = task_snapshot()
        if not snap:
            show_bubble("还读不到任务数据，可能是轻记没启动")
            return
        pending = snap["pending"]
        done = snap["done"]
        overdue = len(snap["overdue"])
        lines = [f"完成 {done} 件，还剩 {pending} 件"]
        if overdue:
            lines.append(f"⚠ {overdue} 件已逾期，要加油啦")
        show_bubble(" · ".join(lines), 5000)

    def show_card():
        if card["win"] is not None:
            close_card()
            return
        items, total, raw = load_items()
        done = len(raw.get("items", [])) - len(items)
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF", highlightthickness=0)

        w = 236
        h = 54 + 30 * max(1, min(5, len(items)))
        px = max(8, min(root.winfo_x() - (w - cw()) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")

        wrap = tk.Frame(win, bg="#FFFFFF")
        wrap.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(wrap, bg="#FFFFFF")
        head.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(head, text="今天", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(side="left")
        tk.Label(head, text=f"{done}/{total}", font=("Microsoft YaHei UI", 9),
                 fg="#A6B4AE", bg="#FFFFFF").pack(side="right")

        body = tk.Frame(wrap, bg="#FFFFFF")
        body.pack(fill="both", expand=True, padx=14)
        if not items:
            tk.Label(body, text="今天没有待办啦", font=("Microsoft YaHei UI", 9),
                     fg="#A6B4AE", bg="#FFFFFF").pack(anchor="w", pady=8)
        for it in items[:5]:
            row = tk.Frame(body, bg="#FFFFFF")
            row.pack(fill="x", pady=2)
            tk.Label(row, text="●", font=("Segoe UI", 7), fg="#%02X%02X%02X" % accent,
                     bg="#FFFFFF").pack(side="left")
            tk.Label(row, text=str(it.get("title", ""))[:15],
                     font=("Microsoft YaHei UI", 9), fg="#26332D",
                     bg="#FFFFFF", anchor="w").pack(side="left", padx=7)

        tk.Button(wrap, text="打开轻记 ›", font=("Microsoft YaHei UI", 9),
                  bg="#F3FBF6", fg="#2F8F76", relief="flat", bd=0,
                  activebackground="#E7F8F2", cursor="hand2",
                  command=lambda: (close_card(), open_main())).pack(
            fill="x", padx=12, pady=(4, 10))
        # 卡片可点掉：Esc / 点卡片空白处关闭，避免只能靠菜单再点一次
        win.bind("<Escape>", lambda e: close_card())
        win.bind("<ButtonPress-1>", lambda e: close_card())
        win.protocol("WM_DELETE_WINDOW", close_card)
        card["win"] = win
        watch_outside(win, close_card)
    chat = {"win": None}

    def ask_key():
        from tkinter import simpledialog
        k = simpledialog.askstring(
            "DeepSeek API Key", "粘贴你的 DeepSeek API Key（sk- 开头）：",
            parent=root, show="*")
        if k:
            st["ai_key"] = k.strip()
            save_state(st)
            redraw("记住钥匙了")

    def chat_close(_e=None):
        w = chat["win"]
        if w is not None:
            chat["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass

    def chat_show():
        if chat["win"] is not None:
            # 已打开就不再抢前台，安静地保持现状
            try:
                if chat["win"].winfo_exists():
                    return
            except Exception:
                pass
            chat["win"] = None
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF")
        w, h = 300, 320
        px = max(8, min(root.winfo_x() - (w - cw()) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")

        head = tk.Frame(win, bg="#FFFFFF")
        head.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(head, text="问问小轻", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(side="left")
        tk.Label(head, text="DeepSeek", font=("Microsoft YaHei UI", 8),
                 fg="#A6B4AE", bg="#FFFFFF").pack(side="right")

        box = tk.Text(win, height=6, wrap="word", bd=0, bg="#F8FBF9",
                      fg="#26332D", font=("Microsoft YaHei UI", 9),
                      padx=8, pady=6, highlightthickness=1,
                      highlightbackground="#E8EFEB")
        box.pack(fill="both", expand=True, padx=12)
        welcome = ("有什么想问的？点下面的示例，或自己输入。\n"
                   f"亲密度 ♥{int(st.get('love', 0) or 0)}\n")
        if not st.get("ai_enabled", True):
            welcome = "AI 功能已关闭。右键桌宠 → 开启 AI 问答 可重新打开。\n"
        box.insert("end", welcome)
        box.configure(state="disabled")

        prompts = [
            ("我今天还剩什么？", "我今天还剩哪些事没做？"),
            ("帮我排个优先级", "帮我把今天的事按优先级排一下"),
            ("鼓励我一下", "我今天有点累，鼓励我一下"),
        ]
        pg = tk.Frame(win, bg="#FFFFFF")
        pg.pack(fill="x", padx=12, pady=(4, 0))
        for i, (shown, full) in enumerate(prompts):
            b = tk.Button(pg, text=shown, font=("Microsoft YaHei UI", 8),
                          bg="#F3FBF6", fg="#2F8F76", relief="flat", bd=0,
                          cursor="hand2", wraplength=84, justify="left",
                          command=lambda _q=full: (entry.delete(0, "end"),
                                                   entry.insert(0, _q)))
            b.grid(row=i // 2, column=i % 2, padx=(0, 6), pady=(0, 5), sticky="w")

        row = tk.Frame(win, bg="#FFFFFF")
        row.pack(fill="x", padx=12, pady=(4, 8))
        entry = tk.Entry(row, font=("Microsoft YaHei UI", 9), bd=0,
                         bg="#F2F6F4", highlightthickness=1,
                         highlightbackground="#E8EFEB")
        entry.pack(side="left", fill="x", expand=True, ipady=4)

        def say(text, replace_last=False):
            box.configure(state="normal")
            if replace_last:
                box.delete("end-2l", "end-1c")
            box.insert("end", "\n" + text + "\n")
            box.see("end")
            box.configure(state="disabled")

        def send(_e=None):
            q = entry.get().strip()[:500]
            if not q:
                return
            if not st.get("ai_enabled", True):
                say("AI 功能现在是关着的，右键桌宠 → 开启 AI 问答 就能用啦")
                return
            key = st.get("ai_key") or ""
            if not key:
                say("还没有 API Key，右键桌宠 → 设置 API Key")
                ask_key()
                return
            entry.delete(0, "end")
            say("我：" + q)
            say("小轻：…")
            history = chat.setdefault("history", [])
            history.append({"role": "user", "content": q})
            del history[:-12]

            def work():
                ans, err = ask_deepseek(key, q, history=list(history))
                if ans:
                    history.append({"role": "assistant", "content": ans})
                    del history[:-12]
                root.after(0, lambda: say("小轻：" + (ans if ans else str(err)),
                                          replace_last=True))

            import threading
            threading.Thread(target=work, daemon=True).start()

        entry.bind("<Return>", send)
        tk.Button(row, text="问", font=("Microsoft YaHei UI", 9), bg="#F3FBF6",
                  fg="#2F8F76", relief="flat", bd=0, padx=10, cursor="hand2",
                  command=send).pack(side="left", padx=(6, 0))
        win.bind("<Escape>", lambda e: chat_close())
        win.protocol("WM_DELETE_WINDOW", chat_close)
        chat["win"] = win
        # 不再 focus_force / focus_set：用户可能在别的窗口工作，不能抢走键盘焦点
        watch_outside(win, chat_close)

    def open_main():
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(None, "轻记")
            if hwnd:
                u.ShowWindow(hwnd, 9)
                u.SetForegroundWindow(hwnd)
                return
        except Exception:
            pass
        try:
            if getattr(sys, "frozen", False):
                # 打包版：同一个 exe 走 --no-splash，桌宠唤起不播开屏动画
                cmd = [sys.executable, "--no-splash"]
                cwd = str(_app_dir())
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else Path(sys.executable))
                cmd = [runner, str(HERE / "main.py"), "--no-splash"]
                cwd = str(ROOT)
            subprocess.Popen(cmd, cwd=cwd, close_fds=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as e:
            print("打开主界面失败:", e)

    # ---------------- 显示 / 穿透 / 缩放 / 透明度 / 位置 ----------------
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
        show_bubble("鼠标穿透已开启 · Ctrl+Alt+P 恢复点击" if v else "可以点我啦")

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
        win.protocol("WM_DELETE_WINDOW", alpha_close)
        alpha_win["win"] = win
        watch_outside(win, alpha_close)

    sound_win = {"win": None}

    def sound_close(_e=None):
        w = sound_win["win"]
        if w is not None:
            sound_win["win"] = None
            stop_outside(w)
            try:
                w.destroy()
            except Exception:
                pass

    def volume_dialog():
        if sound_win["win"] is not None:
            try:
                if sound_win["win"].winfo_exists():
                    return
            except Exception:
                pass
            sound_win["win"] = None
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF", highlightthickness=0)
        w, h = 230, 120
        px = max(8, min(root.winfo_x() - (w - cw()) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")
        tk.Label(win, text="奶声音量", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(anchor="w", padx=14, pady=(10, 0))

        def on_vol(v):
            st["volume"] = int(v)
            save_state(st)

        sc = tk.Scale(win, from_=0, to=100, orient="horizontal",
                      length=200, bg="#FFFFFF", fg="#2F8F76",
                      highlightthickness=0, command=on_vol)
        sc.set(int(st.get("volume", 60)))
        sc.pack(padx=12, pady=4)
        tk.Button(win, text="试听", font=("Microsoft YaHei UI", 9),
                  bg="#F3FBF6", fg="#2F8F76", relief="flat", cursor="hand2",
                  command=lambda: play_sound("happy", st.get("volume", 60), True)).pack(
            pady=(0, 6))
        win.bind("<Escape>", lambda e: sound_close())
        win.protocol("WM_DELETE_WINDOW", sound_close)
        sound_win["win"] = win
        watch_outside(win, sound_close)

    def toggle_sound():
        v = not st.get("sound", True)
        st["sound"] = v
        save_state(st)
        show_bubble("音效已开启" if v else "已静音，安静陪你")

    def toggle_roam():
        v = not st.get("roam", True)
        st["roam"] = v
        save_state(st)
        show_bubble("溜达已开启" if v else "乖乖待着不溜达")

    def toggle_time_tips():
        v = not st.get("time_tips", True)
        st["time_tips"] = v
        save_state(st)
        show_bubble("时间提醒已开启" if v else "时间提醒已关闭")

    def toggle_accessory():
        """在已解锁的配饰间循环：无 → 围巾 → 帽子 → 无。"""
        lv = level_of(st.get("exp", 0))
        opts = [""]
        if lv >= ACCESSORY_AT.get(2, 99):
            opts.append("scarf")
        if lv >= ACCESSORY_AT.get(4, 99):
            opts.append("hat")
        cur = st.get("accessory", "")
        nxt = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
        st["accessory"] = nxt
        save_state(st)
        redraw(fade=False)
        show_bubble({"": "摘下配饰", "scarf": "戴上小围巾～", "hat": "戴上小黄帽～"}[nxt])

    def growth_info():
        lv = level_of(st.get("exp", 0))
        nxt = next_level_exp(st.get("exp", 0))
        title = LEVEL_TITLES.get(lv, "成长中")
        exp = st.get("exp", 0)
        progress = f"{exp}/{nxt}" if nxt else "满级"
        show_bubble(f"Lv.{lv} {title} · 经验 {progress}\n好感 ♥{st.get('love', 0)} · 投喂 {st.get('feed', 0)} 次",
                    6000)

    def upload_mascot():
        from tkinter import filedialog
        p = filedialog.askopenfilename(
            title="选一张图片当形象（png / jpg）", parent=root,
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp")])
        if not p:
            return
        try:
            if os.path.getsize(p) > 8 * 1024 * 1024:
                show_bubble("图片太大啦（上限 8MB）")
                return
            dst = state_path().parent / "custom_mascot.png"
            make_custom_image(p, dst)
            st["custom_mascot"] = str(dst)
            st["mascot"] = mascot_name
            save_state(st)
            _stop_gif()
            redraw("新形象，喜欢吗？")
        except Exception as e:
            show_bubble("这张图读不了，换一张试试")

    def restore_mascot():
        st["custom_mascot"] = ""
        save_state(st)
        _stop_gif()
        redraw("回到原来的我～")

    def cycle(_e=None):
        nonlocal mascot_name
        i = MASCOTS.index(mascot_name) if mascot_name in MASCOTS else -1
        mascot_name = MASCOTS[(i + 1) % len(MASCOTS)]
        st["mascot"] = mascot_name
        st["custom_mascot"] = ""
        save_state(st)
        _stop_gif()
        redraw(LABELS.get(mascot_name, ""))

    def toggle_top():
        nonlocal topmost
        topmost = not topmost
        root.attributes("-topmost", topmost)
        st["topmost"] = topmost
        save_state(st)

    def toggle_ai():
        nonlocal ai_enabled
        ai_enabled = not ai_enabled
        st["ai_enabled"] = ai_enabled
        save_state(st)
        redraw("AI 已开启" if ai_enabled else "AI 已关闭")

    def toggle_task_link():
        v = not st.get("task_link", True)
        st["task_link"] = v
        save_state(st)
        show_bubble("任务陪伴已开启" if v else "任务陪伴已关闭")

    def toggle_idle_motion():
        v = not st.get("idle_motion", True)
        st["idle_motion"] = v
        save_state(st)
        show_bubble("待机小动作已开启" if v else "待机小动作已关闭")

    def quit_app():
        close_bubble()
        _stop_gif()
        save_state(st)
        release_lock()
        root.destroy()

    # ---------------- 标准化右键菜单 ----------------
    def build_rows():
        lv = level_of(st.get("exp", 0))
        rows = [
            ("item", f"Lv.{lv} {LEVEL_TITLES.get(lv, '')} · 成长", growth_info),
            ("item", "👋 摸头", single_click),
            ("item", "投喂小零食", feed),
            ("item", "表演一段舞蹈", do_trick),
            ("item", "星光许愿（深夜）", wish),
            ("sep", "", None),
            ("item", "今日待办", show_card),
            ("item", "快速完成下一件", complete_next_task),
            ("item", "任务统计", task_stats),
            ("item", "打开轻记", open_main),
            ("item", "问问小轻", chat_show),
            ("sep", "", None),
            ("item", "显示桌宠" if st.get("hidden") else "隐藏桌宠", toggle_hidden),
            ("item", "关闭鼠标穿透" if st.get("clickthrough") else "鼠标穿透：开", toggle_click),
            ("item", f"透明度 {int(st.get('alpha', 100))}%", alpha_dialog),
            ("item", f"音量 {int(st.get('volume', 60))}%" + ("" if st.get("sound", True) else " · 静音"), volume_dialog),
            ("item", "关闭音效" if st.get("sound", True) else "开启音效", toggle_sound),
            ("sep", "", None),
            ("item", "放大 ＋", lambda: zoom_by(10)),
            ("item", "缩小 －", lambda: zoom_by(-10)),
            ("item", "重置位置", reset_pos),
            ("item", "配饰：摘/围巾/帽", toggle_accessory),
            ("sep", "", None),
            ("item", "换一只形象", cycle),
            ("item", "上传形象…", upload_mascot),
        ]
        if st.get("custom_mascot"):
            rows.append(("item", "恢复默认形象", restore_mascot))
        rows += [
            ("sep", "", None),
            ("item", "置顶开关", toggle_top),
            ("item", "溜达：关" if not st.get("roam", True) else "溜达：开", toggle_roam),
            ("item", "时间提醒：关" if not st.get("time_tips", True) else "时间提醒：开", toggle_time_tips),
            ("item", "设置 API Key", ask_key),
            ("item", "关闭 AI 问答" if ai_enabled else "开启 AI 问答", toggle_ai),
            ("item", "任务陪伴：关" if not st.get("task_link", True) else "任务陪伴：开", toggle_task_link),
            ("item", "待机小动作：关" if not st.get("idle_motion", True) else "待机小动作：开", toggle_idle_motion),
            ("sep", "", None),
            ("danger", "退出桌宠", quit_app),
        ]
        return rows

    # 注意：不要在函数定义完成前调用 build_rows()——它引用了后面才定义的
    # single_click 等函数，过早调用会 NameError 导致桌宠启动即崩溃。
    # 菜单实际显示走 menu_show() -> build_rows()，那时所有函数均已定义。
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

        def redraw_menu():
            ph = ImageTk.PhotoImage(render_menu(cur_rows, hover["i"], accent))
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

    # ---------------- 拖拽：回弹 + 边缘吸附 ----------------
    drag = {"down": (0, 0), "win": (0, 0), "moved": False, "last": (0, 0)}

    def elastic_to(tx, ty, ox=0, oy=0):
        """松开后沿拖拽方向轻微 overshoot 再弹回目标。"""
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
        # "啪"落地：压扁一下再回弹（0.9 → 0.45 → 0）
        def land(i):
            if i >= 3:
                redraw(squash=0)
                return
            redraw(squash=[0.9, 0.45, 0][i], fade=False)
            root.after(70, lambda: land(i + 1))
        root.after(110, lambda: land(0))

    def on_press(e):
        wake()
        cancel_click()
        # 连戳检测：1 秒内 4 次点击 → 闹脾气（不涨经验）
        now = time.time()
        taps = [t for t in click_job.get("taps", []) if now - t < 1.0]
        taps.append(now)
        click_job["taps"] = taps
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

    def single_click():
        """单击摸头：涨亲密度/经验 + 开心表情；连戳则闹脾气。"""
        drag["moved"] = False
        click_job["id"] = None
        if len(click_job.get("taps", [])) >= 4:
            click_job["taps"] = []
            angry_poke()
            return
        lv, unlocked = add_exp(1, "pat")
        love = st["love"]
        play_sound("tap", st.get("volume", 60), st.get("sound", True))
        # 亲密度越高，台词越丰富
        greetings = [
            "嗯？",           # 0-4
            "喵～",           # 5-9
            "好舒服～",       # 10-19
            "最喜欢你了 ♥",   # 20-29
            "你是我的全世界！",  # 30+
        ]
        idx = min(love // 5, len(greetings) - 1)
        key = "heart" if love % 5 == 0 else "happy"
        msg = greetings[idx] if love >= 5 else ""
        if love % 10 == 0 and love > 0:
            flash("heart", f"Lv.{lv}  milestone！{msg}", 2800)
        elif msg:
            flash(key, msg, 1800)
        else:
            flash(key)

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
            # overshoot 幅度取最后一段拖拽方向，最多 6px
            ox = max(-6, min(6, (drag["last"][0] - drag["down"][0]) * 0.08))
            oy = max(-6, min(6, (drag["last"][1] - drag["down"][1]) * 0.08))
            elastic_to(gx, gy, ox, oy)
        else:
            # 延迟判定：250ms 内没有第二次点击才算单击（给双击留窗口）
            cancel_click()
            click_job["id"] = root.after(250, single_click)

    def on_double(e):
        cancel_click()
        click_job["double"] = True   # 抑制随后第二次释放的单击判定
        close_card()
        # 双击时有概率触发可爱反应，不总是直接开聊天
        roll = random.random()
        if roll < 0.2:
            flash("heart", random.choice(["抱抱！", "贴贴～", "啾咪 💕"]))
        elif roll < 0.35:
            flash("pat", random.choice(["蹭蹭你～", "摸摸头～"]))
        chat_show()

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

    # ---------------- 待机小动作 / 光标靠近 / 打盹 ----------------
    def blink():
        if face["key"]:
            return
        face["key"] = "box"
        face["until"] = time.time() + 0.16
        redraw(fade=False)
        root.after(180, maybe_restore_face)

    def wobble():
        bx, by = root.winfo_x(), root.winfo_y()
        for i, (ox, oy) in enumerate([(3, 0), (-2, 1), (0, 0)]):
            root.after(i * 110, lambda ox=ox, oy=oy: root.geometry(
                f"+{bx + ox}+{by + oy}"))

    def time_tips():
        """护眼/饭点/深夜温柔提醒：按小时段，每类一天最多一次。"""
        if not st.get("time_tips", True) or idle["sleep"]:
            return
        now_dt = datetime.now()
        hour = now_dt.hour
        day = now_dt.strftime("%Y-%m-%d")
        tip = None
        key = None
        if hour in (11, 12, 17, 18):
            tip, key = "到饭点啦，记得好好吃饭～", "meal"
        elif hour == 23 or hour < 2:
            tip, key = "夜深了，早点休息，别熬太晚哦", "night"
        elif 9 <= hour <= 18:
            tip, key = "歇会儿眼睛啦 ✨ 看看远处", "eye"
        if not tip:
            return
        last = link["last_tips"].get(key)
        if last == day:
            return
        link["last_tips"][key] = day
        if _can("tip_" + key, 3600):
            flash("heart", tip, 3200)

    def idle_tick():
        try:
            now = time.time()
            # 光标靠近：歪头好奇；走远慢慢恢复（带滞回，避免抖）
            mx, my = cursor_pos()
            if mx is not None:
                d2 = (mx - (root.winfo_x() + cw() / 2)) ** 2 + \
                     (my - (root.winfo_y() + ch() / 2)) ** 2
                if not idle["near"] and d2 < 130 ** 2 and not idle["sleep"] \
                        and not face["key"]:
                    idle["near"] = True
                    face["key"] = "box"
                    face["until"] = now + 3.0
                    redraw(fade=True)
                elif idle["near"] and d2 > 210 ** 2:
                    idle["near"] = False
                    maybe_restore_face()
            # 追光标溜达：空闲 45s+ 且开了开关，宠物朝光标水平方向小步挪（一次 8px）
            if st.get("roam", True) and not idle["sleep"] and not face["key"] \
                    and now - idle["last"] > 45 and now - link["last_roam"] > 6 \
                    and mx is not None:
                link["last_roam"] = now
                cx = root.winfo_x() + cw() / 2
                step = 8 if mx > cx + 30 else (-8 if mx < cx - 30 else 0)
                if step:
                    nx, ny = clamp_to_screens(root.winfo_x() + step, root.winfo_y(),
                                              cw(), ch())
                    root.geometry(f"+{int(nx)}+{int(ny)}")
            # 时间提示（护眼/饭点/深夜）
            time_tips()
            # 随机低频小动作（2-8 分钟一次），不打扰办公
            if st.get("idle_motion", True) and not idle["sleep"] \
                    and now >= idle["next"] and not face["key"]:
                idle["next"] = now + random.uniform(120, 480)
                act = random.choice(["blink", "wobble", "nuzzle", "yawn"])
                if act == "blink":
                    blink()
                elif act == "wobble":
                    wobble()
                elif act == "nuzzle":
                    flash("pat", "蹭蹭～", 1500)
                else:
                    flash("sleep", "打个哈欠…", 1400)
            # 打盹：空闲 3 分钟
            if not idle["sleep"] and now - idle["last"] > 180:
                idle["sleep"] = True
                st["sleeping"] = True
                st["mood"] = "sleepy"
                save_state(st)
                play_sound("sleep", st.get("volume", 60), st.get("sound", True))
                flash("sleep", "我先眯一会儿…", 2200)
        except Exception:
            pass
        root.after(3000, idle_tick)

    # ---------------- 快循环：全局热键 + 表情恢复 ----------------
    def hotkey_tick():
        ctrl = key_held(0x11)    # VK_CONTROL
        alt = key_held(0x12)     # VK_MENU
        if ctrl and alt:
            VK_P, VK_H, VK_R = 0x50, 0x48, 0x52
            for name, vk, fn in (("p", VK_P, toggle_click),
                                 ("h", VK_H, toggle_hidden),
                                 ("r", VK_R, reset_pos)):
                held = key_held(vk)
                if held and not latch[name]:
                    fn()
                latch[name] = held
        else:
            for name in latch:
                latch[name] = False
        maybe_restore_face()
        root.after(180, hotkey_tick)

    # ---------------- 任务联动轮询（较慢，省资源） ----------------
    def task_tick():
        try:
            check_tasks()
        except Exception:
            pass
        root.after(5000, task_tick)

    for seq in ("<Motion>", "<ButtonPress-1>", "<B1-Motion>"):
        root.bind(seq, lambda e: wake(), add="+")

    if st.get("hidden", False):
        root.withdraw()

    root.after(180, hotkey_tick)
    root.after(1500, task_tick)
    root.after(3000, idle_tick)
    root.mainloop()


if __name__ == "__main__":
    main()
