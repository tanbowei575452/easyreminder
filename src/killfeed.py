# -*- coding: utf-8 -*-
"""轻记 · 双击完成后的「击杀反馈」独立小窗。

两种运行方式：
  1) 单发：python killfeed.py '{...}'        —— 画一次后退出（兼容/兜底）
  2) 常驻：python killfeed.py --daemon       —— 预热窗口与音效，轮询触发文件，
     主程序只需写一个 json 就能在约 30ms 内显示，消除每次重新起进程的延迟。

反馈窗：屏幕正中偏下、置顶、鼠标穿透，既不是主界面控件也不依赖桌宠。
"""
import io
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

KEY = "#FF00FF"          # 透明色键
W, H = 430, 96           # 卡片尺寸（逻辑像素）
_POLL_MS = 25            # 常驻进程轮询间隔：延迟主要来自这里


# ---------------------------------------------------------------- 路径
def _queue_dir():
    """触发文件目录：与 DATA_DIR 同源（便携版在 exe 同级 .qingji_data）。"""
    try:
        app = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) \
            else Path(__file__).resolve().parent.parent
        d = app / ".qingji_data" / "killfeed_queue"
    except Exception:
        d = Path(os.path.abspath(".")) / ".qingji_data" / "killfeed_queue"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return d


# ---------------------------------------------------------------- 音效
_WAV = None


def _synth_kill_wav():
    """运行时合成一声短促的「击杀确认」：金属脆响 + 两记高音回弹。"""
    global _WAV
    if _WAV is not None:
        return _WAV
    import random
    import wave
    sr = 44100
    dur = 0.42
    n = int(sr * dur)
    pcm = bytearray()
    for i in range(n):
        t = i / float(sr)
        click = math.exp(-t * 95) if t < 0.06 else 0.0
        e1 = math.exp(-(t - 0.018) * 17) if t >= 0.018 else 0.0
        e2 = math.exp(-(t - 0.10) * 13) if t >= 0.10 else 0.0
        v = (0.26 * click * (random.random() * 2 - 1)
             + 0.34 * e1 * math.sin(2 * math.pi * 1420 * t)
             + 0.20 * e2 * math.sin(2 * math.pi * 2080 * t))
        if t < 0.12:
            v += 0.16 * math.exp(-t * 30) * math.sin(2 * math.pi * 265 * t)
        v = max(-1.0, min(1.0, v))
        pcm.extend(struct.pack("<h", int(v * 21000)))
    buf = io.BytesIO()
    w = wave.open(buf, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(bytes(pcm))
    w.close()
    _WAV = buf.getvalue()
    return _WAV


def _play_sound():
    try:
        import winsound
        winsound.PlaySound(_synth_kill_wav(),
                           winsound.SND_MEMORY | winsound.SND_ASYNC)
    except Exception:
        pass


# ---------------------------------------------------------------- Win32
def _alpha(hwnd, pct):
    """保留透明色键的同时叠加整体不透明度。"""
    try:
        import ctypes
        u = ctypes.windll.user32
        fn = u.SetLayeredWindowAttributes
        fn.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ubyte, ctypes.c_ulong]
        fn.restype = ctypes.c_int
        fn(ctypes.c_void_p(hwnd), 0xFF00FF,
           int(max(0, min(100, pct)) * 255 / 100), 0x01 | 0x02)
    except Exception:
        pass


def _clickthrough(hwnd):
    """鼠标穿透：反馈窗绝不挡住用户正在点的东西，也不抢焦点。"""
    try:
        import ctypes
        u = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_TRANSPARENT = 0x00000020
        WS_EX_NOACTIVATE = 0x08000000
        WS_EX_TOOLWINDOW = 0x00000080
        get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        get.argtypes = [ctypes.c_void_p, ctypes.c_int]
        get.restype = ctypes.c_ssize_t
        put.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        put.restype = ctypes.c_ssize_t
        st = get(ctypes.c_void_p(hwnd), GWL_EXSTYLE)
        put(ctypes.c_void_p(hwnd), GWL_EXSTYLE,
            st | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
    except Exception:
        pass


def _dpi_aware():
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _parent_alive(ppid):
    """父进程（主程序）是否还活着，死了就退出，避免留下孤儿常驻进程。"""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        # 64 位句柄必须声明 restype，否则会被截断成 32 位
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, False, int(ppid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259                       # STILL_ACTIVE
    except Exception:
        return True


# ---------------------------------------------------------------- 画布
def _make_canvas(root, accent, bg="#171A1F", head=""):
    """一次绘制所有静态元素，返回可更新的画布/文字句柄。

    bg / head 由主题或自定义主题传入，让完成弹窗跟着皮肤走。
    """
    from tkinter import font as tkfont
    import tkinter as tk
    cv = tk.Canvas(root, width=W, height=H, bg=KEY,
                   highlightthickness=0, bd=0)
    cv.pack()
    try:
        f_head = tkfont.Font(family="Microsoft YaHei UI", size=9, weight="bold")
        f_title = tkfont.Font(family="Microsoft YaHei UI", size=15, weight="bold")
        f_num = tkfont.Font(family="Segoe UI", size=17, weight="bold")
    except Exception:
        f_head, f_title, f_num = ("Segoe UI", 9, "bold"), ("Segoe UI", 15, "bold"), ("Segoe UI", 17, "bold")

    pts = [18, 2, W - 18, 2, W - 2, 18, W - 2, H - 18,
           W - 18, H - 2, 18, H - 2, 2, H - 18, 2, 18]
    panel = cv.create_polygon(pts, fill=bg or "#171A1F", outline=accent, width=2)
    top = cv.create_line(24, 7, W - 24, 7, fill=accent, width=2)
    cx, cy, d = 36, H // 2, 16
    cv.create_polygon([cx, cy - d, cx + d, cy, cx, cy + d, cx - d, cy],
                      fill=accent, outline="")
    cv.create_line(cx - 7, cy + 1, cx - 2, cy + 6, cx + 8, cy - 7,
                   fill="#FFFFFF", width=3, capstyle=tk.ROUND, joinstyle=tk.ROUND)
    head = cv.create_text(66, 32, text=head or "TASK ELIMINATED · 完成",
                          font=f_head, fill=accent, anchor="w")
    title = cv.create_text(66, 60, text="完成", font=f_title,
                           fill="#FFFFFF", anchor="w")
    num = cv.create_text(W - 20, 52, text="+1", font=f_num,
                         fill="#FF4655", anchor="e")
    for k in range(3):
        x0 = W - 84 + k * 9
        cv.create_line(x0, H - 14, x0 + 10, H - 24,
                       fill="#2E323A", width=2)
    bar = cv.create_rectangle(66, H - 11, W - 24, H - 9,
                              fill=accent, outline="")
    return cv, {"top": top, "head": head, "title": title, "num": num,
                "bar": bar, "panel": panel}


def _update_card(cv, ids, title, accent, head="", bg=""):
    try:
        cv.itemconfigure(ids["title"], text=title)
        cv.itemconfigure(ids["top"], fill=accent)
        cv.itemconfigure(ids["head"], fill=accent)
        if head:
            cv.itemconfigure(ids["head"], text=head)
        if bg:
            cv.itemconfigure(ids["panel"], fill=bg)
        cv.itemconfigure(ids["bar"], fill=accent)
    except Exception:
        pass


# ---------------------------------------------------------------- 动画
class _Animator:
    """复用同一个隐藏窗口反复播放；用 gen 令牌取消上一次未播完的动画。"""

    HOLD, EXIT = 1.75, 2.15

    def __init__(self, root, cv, ids, hwnd, x, y):
        self.root, self.cv, self.ids = root, cv, ids
        self.hwnd, self.x, self.y = hwnd, x, y
        self.gen = 0

    def show(self, title, accent, sound, head="", bg=""):
        self.gen += 1
        gen = self.gen
        _update_card(self.cv, self.ids, title, accent, head, bg)
        try:
            self.root.deiconify()
            self.root.geometry("%dx%d+%d+%d" % (W, H, self.x, self.y + 26))
        except Exception:
            pass
        _alpha(self.hwnd, 0)
        if sound:
            _play_sound()
        self.start = time.time()
        self._tick(gen)

    def _tick(self, gen):
        if gen != self.gen:
            return
        el = time.time() - self.start
        if el >= self.EXIT:
            try:
                self.root.withdraw()
            except Exception:
                pass
            return
        if el < 0.20:
            p = el / 0.20
            alpha, off = int(100 * p), int(26 * (1 - p))
        elif el < self.HOLD:
            p = max(0.0, 1 - (el - 0.20) / (self.HOLD - 0.20))
            alpha, off = 100, 0
            self.cv.coords(self.ids["bar"], 66, H - 11,
                           66 + int((W - 90) * p), H - 9)
        else:
            p = (el - self.HOLD) / (self.EXIT - self.HOLD)
            alpha, off = int(100 * (1 - p)), -int(12 * p)
        _alpha(self.hwnd, alpha)
        try:
            self.root.geometry("%dx%d+%d+%d" % (W, H, self.x, self.y + off))
        except Exception:
            pass
        self.root.after(16, lambda: self._tick(gen))


# ---------------------------------------------------------------- 单发模式
def run_killfeed(payload_json):
    try:
        payload = json.loads(payload_json)
    except Exception:
        payload = {}
    title = str(payload.get("title", "") or "完成")[:26]
    accent = str(payload.get("accent", "") or "#2B2B2B")
    head = str(payload.get("head", "") or "")
    bg = str(payload.get("bg", "") or "")
    sound = bool(payload.get("sound", True))
    _dpi_aware()
    _synth_kill_wav()                    # 预热，避免第一声发不出来
    try:
        import tkinter as tk
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=KEY)
        root.attributes("-transparentcolor", KEY)
        cv, ids = _make_canvas(root, accent, bg, head)
        root.update_idletasks()
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        x = max(0, (sw - W) // 2)
        y = max(0, sh - H - 132)
        root.geometry("%dx%d+%d+%d" % (W, H, x, y + 26))
        root.update_idletasks()
        hwnd = root.winfo_id()
        _clickthrough(hwnd)
        anim = _Animator(root, cv, ids, hwnd, x, y)
        root.after(0, lambda: anim.show(title, accent, sound, head, bg))
        # 播完自动退出
        root.after(int((anim.EXIT + 0.15) * 1000), root.destroy)
        root.mainloop()
        return 0
    except Exception:
        return 1


# ---------------------------------------------------------------- 常驻模式
def run_daemon():
    """预热窗口 + 音效后常驻，轮询触发文件即时显示。"""
    _dpi_aware()
    _synth_kill_wav()
    try:
        import tkinter as tk
    except Exception:
        return 1
    qdir = _queue_dir()
    stop_file = qdir / "stop"
    # 清掉上次遗留的触发文件，避免启动瞬间连播；刚写入的不动，
    # 否则主程序在守护进程启动前后写入的反馈会被无条件删掉。
    try:
        _now = time.time()
        for f in qdir.glob("*.json"):
            try:
                if _now - f.stat().st_mtime > 60:
                    f.unlink()
            except Exception:
                pass
    except Exception:
        pass
    try:
        if stop_file.exists():
            stop_file.unlink()
    except Exception:
        pass

    ppid = os.getppid()
    try:
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=KEY)
        root.attributes("-transparentcolor", KEY)
        cv, ids = _make_canvas(root, "#2B2B2B")
        root.update_idletasks()
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        x = max(0, (sw - W) // 2)
        y = max(0, sh - H - 132)
        root.geometry("%dx%d+%d+%d" % (W, H, x, y))
        root.update_idletasks()
        hwnd = root.winfo_id()
        _clickthrough(hwnd)
        _alpha(hwnd, 0)
        root.withdraw()             # 隐藏待命，不干扰任何界面
        anim = _Animator(root, cv, ids, hwnd, x, y)
    except Exception:
        return 1

    last_check = 0.0

    def poll():
        nonlocal last_check
        try:
            if stop_file.exists():
                try:
                    stop_file.unlink()
                except Exception:
                    pass
                try:
                    root.destroy()
                except Exception:
                    pass
                return
            now = time.time()
            if now - last_check > 1.5:
                last_check = now
                if not _parent_alive(ppid):
                    try:
                        root.destroy()
                    except Exception:
                        pass
                    return
            for f in sorted(qdir.glob("*.json")):
                try:
                    payload = json.loads(f.read_text(encoding="utf-8"))
                    f.unlink()
                except Exception:
                    try:
                        f.unlink()
                    except Exception:
                        pass
                    continue
                anim.show(
                    str(payload.get("title", "") or "完成")[:26],
                    str(payload.get("accent", "") or "#2B2B2B"),
                    bool(payload.get("sound", True)),
                    str(payload.get("head", "") or ""),
                    str(payload.get("bg", "") or ""),
                )
        except Exception:
            pass
        root.after(_POLL_MS, poll)

    root.after(_POLL_MS, poll)
    root.mainloop()
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--daemon":
        sys.exit(run_daemon())
    sys.exit(run_killfeed(sys.argv[1] if len(sys.argv) > 1 else "{}"))
