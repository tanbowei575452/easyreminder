# -*- coding: utf-8 -*-
"""把土味 tk 菜单换成自绘的圆角白卡菜单（跟桌宠一个视觉）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

# ---- 渲染函数插在 render_pet 前面 ----
anchor = "def render_pet("
menu_render = '''MENU_W = 158
ROW_H = 30
SEP_H = 9
MPAD = 6


def render_menu(rows, hover=-1, accent=(238, 147, 177)):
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


def render_pet('''
s = s.replace(anchor, menu_render, 1)

# ---- 替换菜单构造与右键 ----
old_menu_start = s.index("    menu = tk.Menu(root, tearoff=0")
old_menu_end = s.index("    for w in (canvas, root):")
NEW_MENU = '''    rows = [
        ("item", "今日待办", show_card),
        ("item", "打开轻记", open_main),
        ("sep", "", None),
        ("item", "换一只", cycle),
        ("item", "置顶开关", toggle_top),
        ("sep", "", None),
        ("danger", "退出桌宠", quit_app),
    ]

    menu_win = {"win": None}

    def menu_close(_e=None):
        if menu_win["win"] is not None:
            try:
                menu_win["win"].destroy()
            except Exception:
                pass
            menu_win["win"] = None

    def menu_show(mx, my):
        menu_close()
        hover = {"i": -1}
        heights = [SEP_H if r[0] == "sep" else ROW_H for r in rows]
        total = MPAD * 2 + sum(heights)

        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-transparentcolor", "#ff00ff")
        win.configure(bg="#ff00ff")
        mx = min(mx, root.winfo_screenwidth() - MENU_W - 8)
        my = min(my, root.winfo_screenheight() - total - 8)
        win.geometry(f"{MENU_W}x{total}+{max(0, mx)}+{max(0, my)}")
        cv = tk.Canvas(win, width=MENU_W, height=total, bg="#ff00ff",
                       highlightthickness=0, bd=0)
        cv.pack()

        holder = {"img": None}

        def redraw():
            ph = ImageTk.PhotoImage(render_menu(rows, hover["i"], accent))
            holder["img"] = ph
            cv.delete("all")
            cv.create_image(0, 0, anchor="nw", image=ph)

        def row_at(y):
            yy = MPAD
            for i, h in enumerate(heights):
                if yy <= y < yy + h:
                    return i
                yy += h
            return -1

        def on_motion(e):
            i = row_at(e.y)
            if rows[i][0] == "sep" if i >= 0 else False:
                i = -1
            if i != hover["i"]:
                hover["i"] = i
                redraw()

        def on_click(e):
            i = row_at(e.y)
            if i < 0:
                return
            kind, _label, fn = rows[i]
            if kind == "sep" or fn is None:
                return
            menu_close()
            try:
                fn()
            except Exception as ex:
                print("菜单动作失败:", ex)

        cv.bind("<Motion>", on_motion)
        cv.bind("<Leave>", lambda e: (hover.update(i=-1), redraw()))
        cv.bind("<ButtonRelease-1>", on_click)
        win.bind("<Escape>", lambda e: menu_close())
        win.bind("<FocusOut>", lambda e: menu_close())
        redraw()
        try:
            win.focus_force()
        except Exception:
            pass
        menu_win["win"] = win

    def on_right(e):
        menu_show(e.x_root, e.y_root)

'''
s = s[:old_menu_start] + NEW_MENU + s[old_menu_end:]

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("menu ok:", s.count("render_menu"), s.count("menu_show"))
