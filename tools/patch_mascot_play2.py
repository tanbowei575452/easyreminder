# -*- coding: utf-8 -*-
"""把吉祥物互动一次做全：双击换装 / 打盹醒来 / 右键菜单 / 拖到角落 / 亲密度 / 情绪 / 久坐提醒。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# ---------- 1. 状态字段 ----------
old_state = '''        self.my_mascots = []
        self.ui_size = "m"'''
new_state = '''        self.my_mascots = []
        self.mascot_pos = "br"
        self.mascot_hidden = False
        self.mascot_love = 0
        self.ui_size = "m"'''
if old_state in s:
    s = s.replace(old_state, new_state)

old_to = '''            "my_mascots": self.my_mascots,
            "ui_size": self.ui_size,'''
new_to = '''            "my_mascots": self.my_mascots,
            "mascot_pos": self.mascot_pos,
            "mascot_hidden": self.mascot_hidden,
            "mascot_love": self.mascot_love,
            "ui_size": self.ui_size,'''
if old_to in s:
    s = s.replace(old_to, new_to)

old_from = '''        self.my_mascots = [m for m in (d.get("my_mascots") or [])
                           if isinstance(m, dict) and m.get("name")]'''
new_from = '''        self.my_mascots = [m for m in (d.get("my_mascots") or [])
                           if isinstance(m, dict) and m.get("name")]
        self.mascot_pos = d.get("mascot_pos", "br") if d.get("mascot_pos") in (
            "br", "bl", "tr", "tl") else "br"
        self.mascot_hidden = bool(d.get("mascot_hidden", False))
        try:
            self.mascot_love = int(d.get("mascot_love", 0))
        except Exception:
            self.mascot_love = 0'''
if old_from in s:
    s = s.replace(old_from, new_from)

# ---------- 2. mascot 位置/隐藏/情绪 ----------
old_mk = '''    def make_mascot():
        src = mascot_path(state.mascot) or mascot_path("heart")
        m = ft.Container(
            content=ft.Image(src=src, width=76, height=98, fit=ft.ImageFit.CONTAIN)
            if src else ft.Container(),
            left=WIN_W - 84, top=BODY_H - 102, width=80, height=100,
            alignment=ft.alignment.bottom_right,
            tooltip="点我一下",
            on_click=lambda e: mascot_talk(),
            on_long_press=lambda e: mascot_pat(),
        )
        refs["mascot"] = m
        return m'''
new_mk = '''    def mascot_xy():
        """按角落算吉祥物坐标（拖拽结束时也用它吸回角落）。"""
        pad_x, pad_y = 8, 8
        pos = state.mascot_pos
        x = pad_x if pos in ("bl", "tl") else WIN_W - 84 - pad_x
        y = pad_y if pos in ("tr", "tl") else BODY_H - 102 - pad_y
        return x, y

    def mascot_src_now():
        """当前该显示哪张图：隐藏 > 逾期情绪 > 打盹 > 用户选的那张。"""
        if state.mascot_hidden:
            return None
        idle = time.time() - mascot_state.get("last_act", time.time())
        if mascot_state.get("sleeping") and idle > 480:
            return mascot_path("sleep") or mascot_path(state.mascot)
        late = sum(1 for x in state.items
                   if not x.get("done") and
                   (parse_remind(x.get("remindAt")) or datetime.max) < datetime.now())
        if late >= 2:
            return mascot_path("sad") or mascot_path(state.mascot)
        return mascot_path(state.mascot) or mascot_path("heart")

    def refresh_mascot():
        m = refs.get("mascot")
        if m is None:
            return
        x, y = mascot_xy()
        m.left, m.top = x, y
        src = mascot_src_now()
        m.visible = bool(src)
        m.content = ft.GestureDetector(
            content=ft.Image(src=src, width=76, height=98,
                             fit=ft.ImageFit.CONTAIN) if src else ft.Container(),
            on_tap=lambda e: mascot_talk(),
            on_double_tap=lambda e: mascot_next(),
            on_secondary_tap=lambda e: mascot_menu_open(),
            on_long_press_start=lambda e: mascot_pat(),
            on_pan_start=lambda e: mascot_drag_start(e),
            on_pan_update=lambda e: mascot_drag_move(e),
            on_pan_end=lambda e: mascot_drag_end(e),
        )
        safe_update()

    def make_mascot():
        m = ft.Container(width=80, height=100,
                         alignment=ft.alignment.bottom_right, tooltip="点一下 · 双击换装 · 右键菜单")
        refs["mascot"] = m
        mascot_state["last_act"] = time.time()
        refresh_mascot()
        return m'''
if old_mk in s:
    s = s.replace(old_mk, new_mk)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("stage1 ok")
