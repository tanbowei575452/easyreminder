# -*- coding: utf-8 -*-
"""吉祥物互动 stage2：换装 / 右键菜单 / 拖拽 / 亲密度 / 打盹 / 久坐提醒。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# mascot_state 初始化补字段
s = s.replace('mascot_state = {"busy": False, "clicks": 0}',
              'mascot_state = {"busy": False, "clicks": 0, "last_act": time.time(),\n'
              '                    "last_nudge": time.time(), "sleeping": False, "drag": None}')

# 在 mascot_pat 后面追加新能力
anchor = '''        else:
            mascot_react("heart", 1.6, "嘻嘻，好痒")'''
addon = '''        else:
            mascot_react("heart", 1.6, "嘻嘻，好痒")

    def mascot_all_names():
        names = list(MASCOT_NAMES)
        for m in (state.my_mascots or []):
            if m.get("name"):
                names.append(m.get("name"))
        return names

    def mascot_next():
        """双击：在吉祥物里换一个。"""
        names = mascot_all_names()
        if not names:
            return
        try:
            i = names.index(state.mascot)
        except ValueError:
            i = -1
        state.mascot = names[(i + 1) % len(names)]
        state.save()
        mascot_state["last_act"] = time.time()
        refresh_mascot()
        mascot_talk("换成「%s」啦" % MASCOT_LABELS.get(state.mascot, "我的"))

    def mascot_hide(on):
        state.mascot_hidden = bool(on)
        state.save()
        refresh_mascot()
        if on:
            show_toast("先收起来了，想找它去「外观 → 吉祥物」打开")

    def mascot_menu_close():
        menu = refs.get("mascot_menu")
        if menu is not None:
            menu.visible = False
            safe_update()

    def mascot_menu_open():
        menu = refs.get("mascot_menu")
        if menu is None:
            return
        x, y = mascot_xy()
        menu.left = max(4, x - 96)
        menu.top = max(4, y - 120)
        menu.visible = True
        safe_update()

    def mascot_menu_row(text, on_click):
        return ft.Container(
            content=txt(text, 10, UI["text"]),
            height=26, padding=ft.padding.symmetric(horizontal=10),
            alignment=ft.alignment.center_left,
            on_click=on_click, ink=True,
        )

    def make_mascot_menu():
        menu = ft.Container(
            content=ft.Column([
                mascot_menu_row("说句话", lambda e: (mascot_menu_close(),
                                                    mascot_talk())),
                mascot_menu_row("换一个", lambda e: (mascot_menu_close(),
                                                    mascot_next())),
                mascot_menu_row("藏起来", lambda e: (mascot_menu_close(),
                                                    mascot_hide(True))),
                mascot_menu_row("打开皮肤", lambda e: (mascot_menu_close(),
                                                     open_sheet("外观", build_appearance_body))),
            ], spacing=0, width=94),
            width=94, bgcolor="#FFFFFF", border_radius=10, padding=ft.padding.symmetric(vertical=4),
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=16, color=a("#123A2E", 0.18),
                                offset=ft.Offset(0, 6)),
            visible=False,
        )
        refs["mascot_menu"] = menu
        return menu

    def mascot_drag_start(e):
        m = refs.get("mascot")
        if m is not None:
            mascot_state["drag"] = (m.left or 0, m.top or 0)

    def mascot_drag_move(e):
        m = refs.get("mascot")
        if m is None:
            return
        m.left = (m.left or 0) + (e.delta_x or 0)
        m.top = (m.top or 0) + (e.delta_y or 0)
        safe_update()

    def mascot_drag_end(e):
        m = refs.get("mascot")
        if m is None:
            return
        cx = (m.left or 0) + 40
        cy = (m.top or 0) + 50
        left = cx < BODY_W / 2.0
        top = cy < BODY_H / 2.0
        state.mascot_pos = ("t" if top else "b") + ("l" if left else "r")
        state.save()
        refresh_mascot()

    def mascot_love_add():
        state.mascot_love = int(state.mascot_love or 0) + 1
        if state.mascot_love % 5 == 0:
            state.save()
        if state.mascot_love == 10:
            mascot_talk("我们好像熟起来了")
        elif state.mascot_love == 30:
            mascot_react("heart", 2.0, "三十次啦，奖励你一个比心")
        elif state.mascot_love == 60:
            mascot_talk("已经离不开我了吧")

    async def _mascot_loop():
        await asyncio.sleep(6)
        while True:
            await asyncio.sleep(30)
            try:
                idle = time.time() - mascot_state.get("last_act", time.time())
                was = mascot_state.get("sleeping")
                mascot_state["sleeping"] = idle > 480
                if was != mascot_state["sleeping"]:
                    refresh_mascot()
                if time.time() - mascot_state.get("last_nudge", time.time()) > 2700:
                    mascot_state["last_nudge"] = time.time()
                    mascot_talk("起来动动，坐太久啦")
                    play_chime(1)
            except Exception as e:
                print(f"吉祥物循环出错: {e}")

    page.run_task(_mascot_loop)'''
if anchor in s:
    s = s.replace(anchor, addon)

# 互动时刷新 last_act / 亲密度
s = s.replace('''    def mascot_talk(text=None):
        try:''', '''    def mascot_talk(text=None):
        mascot_state["last_act"] = time.time()
        if not text:
            mascot_love_add()
        try:''')

# body 里加右键菜单
s = s.replace('''            make_mascot(),
            speech_host,
        ], width=BODY_W, height=BODY_H)''', '''            make_mascot(),
            make_mascot_menu(),
            speech_host,
        ], width=BODY_W, height=BODY_H)''')

# 吉祥物页签：显示/隐藏开关
s = s.replace('''            content = ft.Column([
                ft.Row(chips, spacing=8, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=8),
                upload,''', '''            content = ft.Column([
                ft.Row(chips, spacing=8, wrap=True, width=SHEET_INNER_W),
                ft.Container(height=8),
                upload,
                ft.Container(height=8),
                switch_row("显示在主界面", "藏起来的吉祥物也能在这里叫回来",
                           not state.mascot_hidden,
                           lambda e: mascot_hide(not e.control.value)),''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("stage2 ok; mascot_menu:", s.count("mascot_menu"), "| _mascot_loop:", s.count("_mascot_loop"))
