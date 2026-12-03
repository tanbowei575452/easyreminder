# -*- coding: utf-8 -*-
"""轻记的独立提醒浮窗。

由主程序以小进程方式拉起（不依赖 Flet、不占主界面），置顶、无边框。
位置 / 整体大小 / 吉祥物大小 / 停留时间 都由皮肤设置传进来。

用法：
    python bubble.py '{"title": "...", "when": "...", "out": "...", "id": "...",
                       "pos": "br", "size": "m", "mascot_size": "m", "keep": 60}'
"""
import json
import sys

SIZE_K = {"s": 0.86, "m": 1.0, "l": 1.22}
MASCOT_PX = {"off": 0, "s": 48, "m": 68, "l": 92}

MOD_NAMES = {"shift": "Shift", "ctrl": "Control", "alt": "Alt"}
SPECIAL = {"enter": "Return", "space": "space", "esc": "Escape", "tab": "Tab",
           "backspace": "BackSpace", "delete": "Delete", "insert": "Insert",
           "home": "Home", "end": "End", "pageup": "Prior", "pagedown": "Next",
           "left": "Left", "right": "Right", "up": "Up", "down": "Down"}


def combo_label(combo):
    parts = [p for p in str(combo or "").split("+") if p]
    if not parts:
        return ""
    names = {"shift": "Shift", "ctrl": "Ctrl", "alt": "Alt"}
    out = [names.get(p, p.capitalize()) for p in parts[:-1]]
    last = parts[-1]
    out.append(last.upper() if len(last) == 1 else names.get(last, last.upper()))
    return "+".join(out)


def tk_sequence(combo):
    """把 'shift+a' / 'ctrl+f5' / 'enter' 翻成 tk 的 <Shift-a> 形式。"""
    parts = [p for p in str(combo or "").split("+") if p]
    if not parts:
        return None
    pre = ""
    for p in parts[:-1]:
        mod = MOD_NAMES.get(p)
        if mod:
            pre += mod + "-"
    key = parts[-1]
    key = SPECIAL.get(key, key.upper() if len(key) == 1 else key.upper())
    return f"<{pre}{key}>"


def run_bubble(payload_json):
    try:
        payload = json.loads(payload_json)
    except Exception:
        payload = {}

    title = str(payload.get("title", ""))
    when = str(payload.get("when", ""))
    out = str(payload.get("out", ""))
    item_id = str(payload.get("id", ""))
    mascot = str(payload.get("mascot", "") or "")
    accent = str(payload.get("accent", "#EE93B1") or "#EE93B1")
    bg = str(payload.get("bg", "") or "#FFFFFF")
    pos = str(payload.get("pos", "br") or "br")
    size = str(payload.get("size", "m") or "m")
    msize = str(payload.get("mascot_size", "m") or "m")
    # keep 来自外部 JSON，非法值不能让进程直接崩掉（原来 int() 在 try 外）
    try:
        keep = max(5, min(600, int(float(payload.get("keep", 60) or 60))))
    except Exception:
        keep = 60
    keys_raw = payload.get("keys")
    if not isinstance(keys_raw, dict):
        keys_raw = {}
    keys = {
        "done": str(keys_raw.get("done", "a") or "a"),
        "snooze": str(keys_raw.get("snooze", "d") or "d"),
        "dismiss": str(keys_raw.get("dismiss", "k") or "k"),
    }

    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    try:
        import tkinter as tk
        from tkinter import font as tkfont
    except Exception:
        return 1

    try:
        k = SIZE_K.get(size, 1.0)
        W, H = int(340 * k), int(166 * k)
        mpx = int(MASCOT_PX.get(msize, 68) * k)

        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=bg)

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        mx = int(26 * k)
        my = int(96 * k)

        def fs(base):
            return max(8, int(round(base * k)))

        try:
            f_head = tkfont.Font(family="Microsoft YaHei UI", size=fs(9), weight="bold")
            f_title = tkfont.Font(family="Microsoft YaHei UI", size=fs(10), weight="bold")
            f_body = tkfont.Font(family="Microsoft YaHei UI", size=fs(9))
        except Exception:
            f_head = ("Segoe UI", fs(9), "bold")
            f_title = ("Segoe UI", fs(10), "bold")
            f_body = ("Segoe UI", fs(9))

        outer = tk.Frame(root, bg=bg, highlightbackground="#E6EFEA",
                         highlightthickness=1)
        outer.pack(fill="both", expand=True)
        tk.Frame(outer, bg=accent, width=max(4, int(6 * k))).pack(side="left", fill="y")

        pad = max(8, int(12 * k))
        inner = tk.Frame(outer, bg=bg)
        inner.pack(side="left", fill="both", expand=True, padx=pad, pady=max(6, int(9 * k)))

        head = tk.Frame(inner, bg=bg)
        head.pack(fill="x")
        tk.Label(head, text="轻记 · 该做这件事啦", font=f_head, fg="#7C8C85",
                 bg=bg, anchor="w").pack(side="left")
        tk.Label(head, text=when, font=f_body, fg="#A6B4AE",
                 bg=bg, anchor="e").pack(side="right")

        body = tk.Frame(inner, bg=bg)
        body.pack(fill="both", expand=True, pady=(max(3, int(6 * k)), max(3, int(6 * k))))

        if mascot and mpx > 0:
            try:
                img = tk.PhotoImage(file=mascot)
                step = max(1, int(round(img.height() / float(mpx))))
                small = img.subsample(step, step)
                z = max(1, int(round(mpx / float(max(1, small.height())))))
                if z > 1:
                    small = small.zoom(z, z)
                lbl = tk.Label(body, image=small, bg=bg, bd=0)
                lbl.image = small
                lbl.pack(side="left", padx=(0, max(6, int(10 * k))))
            except Exception:
                pass

        tk.Label(body, text=title, font=f_title, fg="#26332D", bg=bg,
                 anchor="nw", justify="left",
                 wraplength=max(120, int((W - mpx - pad * 3) if mpx else (W - pad * 2)))
                 ).pack(side="left", fill="both", expand=True)

        btns = tk.Frame(inner, bg=bg)
        btns.pack(fill="x")

        def choose(action):
            try:
                with open(out, "w", encoding="utf-8") as f:
                    f.write(f"{action}|{item_id}")
            except Exception:
                pass
            try:
                root.destroy()
            except Exception:
                pass

        def mk(text, bg, fg, action, key=""):
            label = f"{text} ({combo_label(key)})" if key else text
            tk.Button(btns, text=label, font=f_body, bg=bg, fg=fg,
                      activebackground=bg, activeforeground=fg,
                      relief="flat", bd=0, padx=max(8, int(10 * k)),
                      pady=max(2, int(3 * k)), cursor="hand2",
                      command=lambda: choose(action)).pack(side="left", padx=(0, 6))

        mk("完成", accent, "#FFFFFF", "done", keys["done"])
        mk("稍后 10 分钟", "#F2F6F4", "#5C6B65", "snooze", keys["snooze"])
        mk("知道了", "#F2F6F4", "#8A978F", "dismiss", keys["dismiss"])

        for _act, _combo in (("done", keys["done"]), ("snooze", keys["snooze"]),
                             ("dismiss", keys["dismiss"])):
            seq = tk_sequence(_combo)
            if seq:
                root.bind(seq, lambda e, _a=_act: choose(_a))
                if "+" not in _combo:
                    root.bind(seq.upper(), lambda e, _a=_act: choose(_a))
        root.bind("<Escape>", lambda e: choose("dismiss"))
        # 不在弹出时抢键盘焦点：用户可能在别的窗口工作，提醒只安静地置顶显示。
        # 用户点一下浮窗后 Tk 自然获得焦点，快捷键（A/D/K）即可使用。
        # 内容先排好，再按实际需要的尺寸摆位置（不同字号/吉祥物大小都能自适应）
        root.update_idletasks()
        need_w = max(W, root.winfo_reqwidth())
        need_h = max(H, root.winfo_reqheight())
        spots = {
            "br": (sw - need_w - mx, sh - need_h - my),
            "bl": (mx, sh - need_h - my),
            "tr": (sw - need_w - mx, my),
            "tl": (mx, my),
        }
        x, y = spots.get(pos, spots["br"])
        root.geometry(f"{need_w}x{need_h}+{max(0, x)}+{max(0, y)}")
        root.update_idletasks()

        # 只置顶、不抢前台：点浮窗任意处后 Tk 自然获得焦点，快捷键即可使用。
        # 绝不调用 focus_force / SetForegroundWindow，否则会把用户从当前工作窗口弹出去。
        def soft_focus(_e=None):
            try:
                root.focus_set()
            except Exception:
                pass

        for w in (root, outer, inner, body, btns):
            w.bind("<Button-1>", soft_focus)

        root.after(max(5, keep) * 1000, lambda: choose("dismiss"))
        root.mainloop()
        return 0
    except Exception as e:
        try:
            with open(out, "w", encoding="utf-8") as f:
                f.write(f"error|{e}")
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(run_bubble(sys.argv[1] if len(sys.argv) > 1 else "{}"))
