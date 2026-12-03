# -*- coding: utf-8 -*-
"""轻记 · 开屏动画（独立进程，主窗口大小的透明覆盖层，绝不占用全屏）。

极简版：中心图标静显约 0.2s → 淡出退出。无文字、无 UI 元素绘制。
每次启动都播放，不依赖 onboarded 状态。
"""
import json
import os
import sys
import time
from pathlib import Path

KEY = "#FF00FF"


def _app_dir():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _paths():
    d = _app_dir() / ".qingji_data"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return d / "splash_ready", d / "splash_stop", d / "splash.lock"


def _is_splash_running():
    """检查是否已有开屏动画进程在运行。"""
    try:
        lock_file = _app_dir() / ".qingji_data" / "splash.lock"
        if lock_file.exists():
            import time
            mtime = lock_file.stat().st_mtime
            # 锁文件超过 10 秒未更新，视为过期
            if time.time() - mtime > 10:
                lock_file.unlink()
                return False
            return True
        return False
    except Exception:
        return False


def _icon_path():
    p = _app_dir() / "assets" / "icon.png"
    return p if p.exists() else None


def _alpha(hwnd, pct):
    try:
        import ctypes
        fn = ctypes.windll.user32.SetLayeredWindowAttributes
        fn.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ubyte, ctypes.c_ulong]
        fn.restype = ctypes.c_int
        fn(ctypes.c_void_p(hwnd), 0xFF00FF,
           int(max(0, min(100, pct)) * 255 / 100), 0x01 | 0x02)
    except Exception:
        pass


def _clickthrough(hwnd):
    try:
        import ctypes
        u = ctypes.windll.user32
        get = getattr(u, "GetWindowLongPtrW", None) or u.GetWindowLongW
        put = getattr(u, "SetWindowLongPtrW", None) or u.SetWindowLongW
        get.argtypes = [ctypes.c_void_p, ctypes.c_int]
        get.restype = ctypes.c_ssize_t
        put.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        put.restype = ctypes.c_ssize_t
        st = get(ctypes.c_void_p(hwnd), -20)
        put(ctypes.c_void_p(hwnd), -20,
            st | 0x00000020 | 0x08000000 | 0x00000080)
    except Exception:
        pass


def _load_logo(cv, size, root):
    """加载图标，返回 PhotoImage（调用方需持有引用防 GC）。失败返回 None。"""
    p = _icon_path()
    if not p:
        return None
    try:
        from PIL import Image, ImageTk
        im = Image.open(p).convert("RGBA")
        im.thumbnail((size, size), Image.LANCZOS)
        return ImageTk.PhotoImage(im)
    except Exception:
        pass
    try:
        import tkinter as tk
        return tk.PhotoImage(file=str(p), format="png")
    except Exception:
        pass
    return None


def run_splash(payload_json="{}"):
    try:
        payload = json.loads(payload_json)
    except Exception:
        payload = {}
    ready_file, stop_file, lock_file = _paths()

    # 单实例检查：避免多个开屏动画进程同时运行
    if _is_splash_running():
        return 0
    # 获取锁：写入 PID，确保原子性（Windows 上 rename 覆盖已存在文件会失败，
    # 之前失败被吞掉，极短时间重复启动就会出现两个开屏）
    try:
        tmp = lock_file.with_suffix(".lock.tmp")
        tmp.write_text(str(os.getpid()), encoding="utf-8")
        os.replace(tmp, lock_file)
    except Exception:
        pass

    try:
        if stop_file.exists():
            stop_file.unlink()
    except Exception:
        pass

    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    try:
        import tkinter as tk
    except Exception:
        return 0

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=KEY)
    root.attributes("-transparentcolor", KEY)

    try:
        dpr = root.winfo_fpixels("1m") / 3.7795 / 96.0
        if not (0.8 <= dpr <= 4.0):
            dpr = 1.0
    except Exception:
        dpr = 1.0

    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    s = dpr
    base_w = int(payload.get("w", 620) * s)
    base_h = int(payload.get("h", 360) * s)
    wx = max(0, (sw - base_w) // 2)
    wy = max(0, (sh - base_h) // 2)
    root.geometry("%dx%d+%d+%d" % (base_w, base_h, wx, wy))
    root.update_idletasks()
    cv = tk.Canvas(root, width=base_w, height=base_h, bg=KEY,
                   highlightthickness=0, bd=0)
    cv.pack()
    hwnd = root.winfo_id()
    _clickthrough(hwnd)

    cx0, cy0 = base_w // 2, base_h // 2
    icon_px = int(112 * s)

    photo = _load_logo(cv, icon_px, root)
    icon = None
    if photo is not None:
        icon = cv.create_image(cx0, cy0, image=photo, anchor="center")
    if icon is None:
        r = int(34 * s)
        icon = cv.create_oval(cx0 - r, cy0 - r, cx0 + r, cy0 + r,
                              fill="#34B892", outline="#FFFFFF", width=max(2, int(3 * s)))

    T_CENTER = 0.20   # 图标静显时长
    T_FADE = 1.50     # 开始淡出时间点
    fade_started = [None]

    def finish():
        try:
            stop_file.write_text("1", encoding="utf-8")
        except Exception:
            pass
        try:
            lock_file.unlink()
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass

    def tick():
        el = time.time() - t0
        try:
            if el < T_FADE:
                if el >= T_CENTER and fade_started[0] is None:
                    fade_started[0] = time.time()
                if fade_started[0] is not None:
                    p = (time.time() - fade_started[0]) / max(0.001, T_FADE - T_CENTER)
                    _alpha(hwnd, int(100 * (1 - min(1.0, p))))
            else:
                finish()
                return
        except Exception:
            finish()
            return
        root.after(16, tick)

    t0 = time.time()
    root.after(0, tick)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(run_splash(sys.argv[1] if len(sys.argv) > 1 else "{}"))
