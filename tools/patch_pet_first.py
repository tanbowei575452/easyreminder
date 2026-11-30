# -*- coding: utf-8 -*-
"""把桌宠做成「第一界面」：启动即是桌宠、可拖到屏幕任意处、点它看今日、双击开主界面。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# ---- 状态：桌宠坐标 ----
s = s.replace('''        self.pet_mode = False''', '''        self.pet_mode = True
        self.pet_x = -1
        self.pet_y = -1''')
s = s.replace('''            "pet_mode": self.pet_mode,''', '''            "pet_mode": self.pet_mode,
            "pet_x": self.pet_x,
            "pet_y": self.pet_y,''')
s = s.replace('''        self.pet_mode = bool(d.get("pet_mode", False))''','''        self.pet_mode = bool(d.get("pet_mode", True))
        try:
            self.pet_x = int(d.get("pet_x", -1))
            self.pet_y = int(d.get("pet_y", -1))
        except Exception:
            self.pet_x, self.pet_y = -1, -1''')

# ---- 窗口位置工具 + 桌宠尺寸 ----
s = s.replace('''    pet = {"open": False, "w": 230, "h": 320}''',
'''    pet = {"open": False, "w": 180, "h": 210, "ow": 250, "oh": 350}

    def _win_pos():
        try:
            import ctypes
            import ctypes.wintypes as wt
            u = ctypes.windll.user32
            hwnd = u.FindWindowW(None, page.title)
            r = wt.RECT()
            u.GetWindowRect(hwnd, ctypes.byref(r))
            return r.left, r.top
        except Exception:
            return 0, 0

    def _screen_size():
        try:
            import ctypes
            u = ctypes.windll.user32
            u.SetProcessDPIAware()
            return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        except Exception:
            return 1920, 1080

    def pet_place_default():
        sw, sh = _screen_size()
        try:
            page.window.left = int(sw - pet["w"] - 60)
            page.window.top = int(sh - pet["h"] - 120)
        except Exception:
            pass

    def pet_restore_pos():
        if state.pet_x >= 0 and state.pet_y >= 0:
            try:
                page.window.left = int(state.pet_x)
                page.window.top = int(state.pet_y)
            except Exception:
                pass
        else:
            pet_place_default()

    def pet_drag_start(e):
        x, y = _win_pos()
        pet["from"] = (x, y)

    def pet_drag_move(e):
        fx, fy = pet.get("from", (0, 0))
        x, y = _win_pos()
        try:
            page.window.left = int(x + (e.delta_x or 0))
            page.window.top = int(y + (e.delta_y or 0))
            safe_update()
        except Exception:
            pass

    def pet_drag_end(e):
        x, y = _win_pos()
        state.pet_x, state.pet_y = x, y
        state.save()''')

# ---- 桌宠视图：去掉顶部横条，整只可拖，点一下展开卡片 ----
old_view_start = s.index("    def build_pet_view():")
old_view_end = s.index("    def build_glow():")
NEW_VIEW = '''    def build_pet_view():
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
                        tooltip="打开主界面", on_click=lambda e: exit_pet(), ink=True,
                    ),
                ], spacing=0, width=214,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=6),
                ft.Column(rows, spacing=4, width=214),
                ft.Container(height=6),
                ft.ProgressBar(value=(done / total) if total else 0, bar_height=3,
                               color=UI["primary"], bgcolor=a(UI["primary"], 0.15),
                               border_radius=2, width=214),
            ], spacing=0),
            width=230, padding=ft.padding.all(10),
            bgcolor=a("#FFFFFF", 0.97), border_radius=14,
            border=ft.border.all(1, a("#26332D", 0.06)),
            shadow=ft.BoxShadow(blur_radius=18, color=a("#123A2E", 0.16),
                                offset=ft.Offset(0, 6)),
            visible=pet["open"],
        )

        src = mascot_path(state.mascot) or mascot_path("heart")
        mascot = ft.GestureDetector(
            content=ft.Image(src=src, width=96, height=118,
                             fit=ft.ImageFit.CONTAIN) if src else ft.Container(),
            on_tap=lambda e: pet_toggle_panel(),
            on_double_tap=lambda e: exit_pet(),
            on_secondary_tap=lambda e: exit_pet(),
            on_pan_start=pet_drag_start,
            on_pan_update=pet_drag_move,
            on_pan_end=pet_drag_end,
        )

        return ft.Container(
            content=ft.Column([
                card,
                ft.Container(expand=True),
                ft.Container(content=mascot, alignment=ft.alignment.center),
            ], spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=pet["ow"] if pet["open"] else pet["w"],
            height=pet["oh"] if pet["open"] else pet["h"],
            padding=ft.padding.symmetric(vertical=4),
            gradient=ft.LinearGradient(
                begin=ft.alignment.top_left, end=ft.alignment.bottom_right,
                colors=[a(UI["primary_soft"], 0.45), a("#FFFFFF", 0.0),
                        a(UI["primary"], 0.10)],
            ),
            border_radius=18,
        )

'''
s = s[:old_view_start] + NEW_VIEW + s[old_view_end:]

# ---- 展开卡片时窗口跟着变大 ----
s = s.replace('''    def pet_toggle_panel(show=None):
        pet["open"] = (not pet["open"]) if show is None else bool(show)
        rebuild_all()''',
'''    def pet_toggle_panel(show=None):
        pet["open"] = (not pet["open"]) if show is None else bool(show)
        try:
            x, y = _win_pos()
            w = pet["ow"] if pet["open"] else pet["w"]
            h = pet["oh"] if pet["open"] else pet["h"]
            # 从右下往左上展开，避免面板跑出屏幕
            page.window.left = int(x - (w - pet["w"]))
            page.window.top = int(y - (h - pet["h"]))
            page.window.width = int(w)
            page.window.height = int(h)
            safe_update()
        except Exception as e:
            print(f"桌宠尺寸切换失败: {e}")
        rebuild_all()''')

s = s.replace('''        try:
            page.window.always_on_top = True
            page.window.width = pet["w"]
            page.window.height = pet["h"]
            safe_update()
        except Exception as e:
            print(f"切桌宠失败: {e}")
        rebuild_all()''','''        try:
            page.window.always_on_top = True
            page.window.width = pet["w"] if not pet["open"] else pet["ow"]
            page.window.height = pet["h"] if not pet["open"] else pet["oh"]
            safe_update()
        except Exception as e:
            print(f"切桌宠失败: {e}")
        rebuild_all()''')

# ---- 启动：桌宠模式就按桌宠尺寸/位置起来 ----
s = s.replace('''    page.add(root)
    rebuild_all()''','''    page.add(root)
    rebuild_all()

    async def _pet_boot():
        await asyncio.sleep(0.8)
        if state.pet_mode:
            try:
                page.window.always_on_top = True
                page.window.width = pet["w"] if not pet["open"] else pet["ow"]
                page.window.height = pet["h"] if not pet["open"] else pet["oh"]
                safe_update()
                await asyncio.sleep(0.35)
            except Exception:
                pass
            pet_restore_pos()
            safe_update()

    page.run_task(_pet_boot)''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("pet-first ok:", s.count("pet_boot"), s.count("build_pet_view"))
