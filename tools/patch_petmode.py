# -*- coding: utf-8 -*-
"""桌宠模式：窗口收成一个小吉祥物，点它展开今日小卡片，双击回主界面。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# ---- 状态字段 ----
s = s.replace('''        self.mascot_hidden = False
        self.mascot_love = 0''', '''        self.mascot_hidden = False
        self.mascot_love = 0
        self.pet_mode = False''')

s = s.replace('''            "mascot_hidden": self.mascot_hidden,
            "mascot_love": self.mascot_love,''', '''            "mascot_hidden": self.mascot_hidden,
            "mascot_love": self.mascot_love,
            "pet_mode": self.pet_mode,''')

s = s.replace('''        self.mascot_hidden = bool(d.get("mascot_hidden", False))''',
'''        self.mascot_hidden = bool(d.get("mascot_hidden", False))
        self.pet_mode = bool(d.get("pet_mode", False))''')

# ---- 桌宠视图与切换 ----
anchor = '''    def build_glow():'''
addon = '''    pet = {"open": False, "w": 230, "h": 320}

    def pet_toggle_panel(show=None):
        pet["open"] = (not pet["open"]) if show is None else bool(show)
        rebuild_all()

    def enter_pet():
        state.pet_mode = True
        state.save()
        pet["open"] = False
        try:
            page.window.always_on_top = True
            page.window.width = pet["w"]
            page.window.height = pet["h"]
            safe_update()
        except Exception as e:
            print(f"切桌宠失败: {e}")
        rebuild_all()
        mascot_talk("我下来啦，点我看看今天的事")

    def exit_pet():
        state.pet_mode = False
        state.save()
        try:
            page.window.always_on_top = bool(pinned.get("v"))
        except Exception:
            pass
        apply_ui_size()
        rebuild_all()

    def pet_row(it):
        t = TYPES.get(it.get("type", "todo"), TYPES["todo"])

        def done(e):
            it["done"] = True
            it["doneAt"] = int(time.time() * 1000)
            state.save()
            rebuild_all()
            mascot_react("happy", 1.6, "又搞定一件")

        return ft.Container(
            content=ft.Row([
                ft.Container(
                    content=ft.Icon(ft.icons.CHECK, size=10, color="#FFFFFF"),
                    width=16, height=16, border_radius=8,
                    bgcolor=t["color"], alignment=ft.alignment.center,
                    on_click=done, ink=True,
                ),
                ft.Container(width=7),
                txt(it.get("title", ""), 10.5, UI["text"], max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS, expand=True),
            ], spacing=0, width=178,
                vertical_alignment=ft.CrossAxisAlignment.CENTER),
            height=28, padding=ft.padding.symmetric(horizontal=8),
            bgcolor="#FFFFFF", border_radius=8,
            on_click=lambda e, _it=it: open_editor(_it) if not pet["open"] else None,
            ink=True,
        )

    def build_pet_view():
        items = [x for x in state.items if not x.get("done")]
        items.sort(key=lambda x: (not x.get("pinned", False), -x.get("createdAt", 0)))
        total = len(state.items)
        done = sum(1 for x in state.items if x.get("done"))

        rows = [pet_row(it) for it in items[:4]]
        if not rows:
            rows = [txt("今天没有待办啦", 10, UI["text_faint"],
                        text_align=ft.TextAlign.CENTER, width=178)]

        card = ft.Container(
            content=ft.Column([
                ft.Row([
                    txt("今天", 11, UI["text"], ft.FontWeight.W_700),
                    ft.Container(width=6),
                    txt(f"{done}/{total}", 9, UI["text_faint"]),
                    ft.Container(expand=True),
                    ft.Container(
                        content=ft.Icon(ft.icons.OPEN_IN_FULL, size=12,
                                        color=UI["primary"]),
                        width=22, height=22, border_radius=11,
                        bgcolor=UI["primary_soft"], alignment=ft.alignment.center,
                        tooltip="展开主界面", on_click=lambda e: exit_pet(), ink=True,
                    ),
                ], spacing=0, width=196,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=6),
                ft.Column(rows, spacing=4, width=196),
                ft.Container(height=6),
                ft.ProgressBar(value=(done / total) if total else 0, bar_height=3,
                               color=UI["primary"], bgcolor=a(UI["primary"], 0.15),
                               border_radius=2, width=196),
            ], spacing=0),
            width=212, padding=ft.padding.all(10),
            bgcolor=a("#FFFFFF", 0.97), border_radius=14,
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=18, color=a("#123A2E", 0.16),
                                offset=ft.Offset(0, 6)),
            visible=pet["open"],
        )

        def pet_tap(e):
            pet_toggle_panel()

        def pet_double(e):
            exit_pet()

        src = mascot_path(state.mascot) or mascot_path("heart")
        mascot = ft.GestureDetector(
            content=ft.Image(src=src, width=96, height=118,
                             fit=ft.ImageFit.CONTAIN) if src else ft.Container(),
            on_tap=pet_tap,
            on_double_tap=pet_double,
            on_secondary_tap=lambda e: exit_pet(),
        )

        return ft.Container(
            content=ft.Column([
                ft.WindowDragArea(
                    content=ft.Container(
                        content=ft.Row([
                            ft.Container(width=26, height=3, border_radius=2,
                                         bgcolor=a("#26332D", 0.10)),
                            ft.Container(expand=True),
                            ft.Container(
                                content=ft.Icon(ft.icons.CLOSE, size=11,
                                                color=UI["text_faint"]),
                                width=18, height=18, border_radius=9,
                                alignment=ft.alignment.center,
                                tooltip="回到主界面",
                                on_click=lambda e: exit_pet(), ink=True,
                            ),
                        ], spacing=0, width=206,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        height=22, padding=ft.padding.symmetric(horizontal=8),
                        alignment=ft.alignment.center,
                    ),
                    width=pet["w"], height=22, maximizable=False,
                ),
                card,
                ft.Container(expand=True),
                ft.Container(content=mascot, alignment=ft.alignment.center,
                             on_click=pet_tap, ink=False),
            ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=pet["w"], height=pet["h"] - 2,
            padding=ft.padding.symmetric(vertical=2),
            gradient=ft.LinearGradient(
                begin=ft.alignment.top_left, end=ft.alignment.bottom_right,
                colors=[a(UI["primary_soft"], 0.55), a("#FFFFFF", 0.0), a(UI["primary"], 0.10)],
            ),
            border_radius=18,
        )

    def build_glow():'''
if anchor in s:
    s = s.replace(anchor, addon, 1)

# rebuild_all：桌宠模式走另一套内容
s = s.replace('''    def rebuild_all():
        strip_host.width, strip_host.height = WIN_W, STRIP_H
        strip_host.content = build_strip()''', '''    def rebuild_all():
        if state.pet_mode:
            strip_host.width, strip_host.height = 0, 0
            strip_host.content = None
            body_host.width, body_host.height = pet["w"], pet["h"]
            body_host.controls.clear()
            body_host.controls.append(build_pet_view())
            return
        strip_host.width, strip_host.height = WIN_W, STRIP_H
        strip_host.content = build_strip()''')

# 顶栏加桌宠入口
s = s.replace('''                strip_icon(ft.icons.DELETE_OUTLINE, "最近删除",
                           lambda e: open_sheet("最近删除", build_trash_body)),''',
'''                strip_icon(ft.icons.DELETE_OUTLINE, "最近删除",
                           lambda e: open_sheet("最近删除", build_trash_body)),
                strip_icon(ft.icons.PETS, "桌宠模式", lambda e: enter_pet()),''')

# 图标区宽度 +1 个图标
s = s.replace('''            left=WIN_W - 12 - (24 * 3 + 4), top=(STRIP_H - 24) // 2,
            width=(24 * 3 + 4), height=24,''',
'''            left=WIN_W - 12 - (24 * 4 + 6), top=(STRIP_H - 24) // 2,
            width=(24 * 4 + 6), height=24,''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("pet mode ok; refs:", s.count("pet_mode"), s.count("build_pet_view"))
