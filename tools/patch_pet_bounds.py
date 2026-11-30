# -*- coding: utf-8 -*-
"""桌宠多显示器边界检测：记住的坐标跑出屏幕就拉回来。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

anchor = '''    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    x = max(0, min(int(st.get("x", sw - W - 40)), sw - W))
    y = max(0, min(int(st.get("y", sh - H - 90)), sh - H))
    root.geometry(f"{W}x{H}+{x}+{y}")'''

new = '''    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    x, y = clamp_to_screens(int(st.get("x", sw - W - 40)),
                            int(st.get("y", sh - H - 90)), W, H)
    root.geometry(f"{W}x{H}+{x}+{y}")'''

if anchor in s:
    s = s.replace(anchor, new, 1)

anchor2 = "LOCK_PATH = "
helper = '''def _screens():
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
    """把窗口拉回某块屏幕内：完全跑出屏幕才纠正，跨屏摆放保持原样。"""
    rects = _screens()
    if not rects:
        sw, sh = 1920, 1080
        return max(0, min(x, sw - w)), max(0, min(y, sh - h))
    for (l, t, r, b) in rects:
        if x + w > l and x < r and y + h > t and y < b:
            # 至少有一部分在屏幕上：只保证标题/身体可见
            return x, y
    l, t, r, b = rects[0]
    return max(l, min(x, r - w)), max(t, min(y, b - h))


LOCK_PATH = '''
s = s.replace(anchor2, helper, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("bounds ok:", s.count("clamp_to_screens"))
