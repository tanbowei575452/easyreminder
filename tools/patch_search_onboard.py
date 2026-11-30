# -*- coding: utf-8 -*-
"""首次启动新手提示 + 全局搜索。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# ---------- 1. 状态字段 ----------
s = s.replace('''        self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图''',
'''        self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图
        self.onboarded = False''')
s = s.replace('''            "pet_mode": self.pet_mode,''',
'''            "pet_mode": self.pet_mode,
            "onboarded": self.onboarded,''')
s = s.replace('''        self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图
        try:
            self.pet_x''','''        self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图
        self.onboarded = bool(d.get("onboarded", False))
        try:
            self.pet_x''')

# ---------- 2. 新手提示 + 搜索 ----------
anchor = '''    def build_settings_body():'''
addon = '''    def build_onboarding():
        steps = [
            ("1", "按四象限记下来", "在「今日」里切换重要 / 紧急，点右边圆钮或 + 新建"),
            ("2", "给它一个提醒", "填日期和时间，到点会弹浮窗，按 A 直接完成"),
            ("3", "让它在桌面陪你", "点右上角爪印切到桌宠，双击桌宠回到这里"),
        ]
        rows = []
        for num, title, desc in steps:
            rows.append(ft.Row([
                ft.Container(
                    content=txt(num, 9, "#FFFFFF", ft.FontWeight.W_700),
                    width=18, height=18, border_radius=9, bgcolor=UI["primary"],
                    alignment=ft.alignment.center),
                ft.Container(width=8),
                ft.Column([
                    txt(title, 10.5, UI["text"], ft.FontWeight.W_600),
                    txt(desc, 9, UI["text_faint"], width=SHEET_INNER_W - 70),
                ], spacing=1),
            ], spacing=0, width=SHEET_INNER_W,
                vertical_alignment=ft.CrossAxisAlignment.START))
            rows.append(ft.Container(height=8))

        def dismiss(e):
            state.onboarded = True
            state.save()
            close_sheet()

        return ft.Column([
            ft.Container(
                content=ft.Row([
                    ft.Image(src=mascot_path(state.mascot) or mascot_path("heart"),
                             width=54, height=64, fit=ft.ImageFit.CONTAIN),
                    ft.Container(width=10),
                    ft.Column([
                        txt("欢迎来到轻记", 13, UI["text"], ft.FontWeight.W_700),
                        ft.Container(height=2),
                        txt("三步就能开始用", 9.5, UI["text_faint"]),
                    ], spacing=0),
                ], spacing=0, width=SHEET_INNER_W - 20,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=10, vertical=8),
                bgcolor="#F8FBF9", border_radius=12, width=SHEET_INNER_W),
            ft.Container(height=12),
            ft.Column(rows, spacing=0, width=SHEET_INNER_W),
            ft.Container(height=10),
            ft.Container(
                content=txt("开始使用", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                width=SHEET_INNER_W, height=34, border_radius=10,
                bgcolor=UI["primary"], alignment=ft.alignment.center,
                on_click=dismiss, ink=True),
        ], spacing=0, width=SHEET_INNER_W)

    # ---------- 全局搜索 ----------
    search_q = ft.TextField(
        hint_text="搜索事项…", width=SHEET_INNER_W - 40, height=34, text_size=11,
        border_radius=10, bgcolor="#F7FAF8", border_color="#E8EFEB",
        focused_border_color=UI["primary"],
        content_padding=ft.padding.symmetric(horizontal=10, vertical=6),
        hint_style=ft.TextStyle(size=11, color=UI["text_faint"]),
        on_change=lambda e: search_refresh())
    search_list = ft.Column(spacing=6, width=SHEET_INNER_W,
                            scroll=ft.ScrollMode.AUTO, expand=True)

    def search_refresh():
        kw = (search_q.value or "").strip()
        search_list.controls.clear()
        if not kw:
            search_list.controls.append(txt("输入关键词，标题和类型都会被搜到", 9.5,
                                            UI["text_faint"]))
        else:
            hit = [x for x in state.items
                   if kw in str(x.get("title", ""))
                   or kw in TYPES.get(x.get("type", "todo"), {}).get("name", "")]
            if not hit:
                search_list.controls.append(txt(f"没有找到「{kw}」", 9.5,
                                                UI["text_faint"]))
            for it in hit[:30]:
                t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
                search_list.controls.append(ft.Container(
                    content=ft.Row([
                        ft.Container(width=7, height=7, border_radius=4,
                                     bgcolor=t["color"]),
                        ft.Container(width=7),
                        txt(it.get("title", ""), 10.5,
                            UI["text_faint"] if it.get("done") else UI["text"],
                            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS,
                            expand=True),
                        txt(t["name"], 8.5, t["color"]),
                    ], spacing=0, width=SHEET_INNER_W - 20,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER),
                    height=32, padding=ft.padding.symmetric(horizontal=8),
                    bgcolor="#F8FBF9", border_radius=9,
                    on_click=lambda e, _it=it: (close_sheet(), open_editor(_it)),
                    ink=True,
                ))
        safe_update()

    def open_search(e=None):
        search_q.value = ""
        search_refresh()
        open_sheet("搜索", lambda: ft.Column([
            search_q, ft.Container(height=8), search_list,
        ], spacing=0, width=SHEET_INNER_W))

    def build_settings_body():'''
assert anchor in s
s = s.replace(anchor, addon, 1)

# ---------- 3. 顶栏加搜索图标 ----------
s = s.replace('''                strip_icon(ft.icons.SETTINGS_OUTLINED, "设置",''',
'''                strip_icon(ft.icons.SEARCH, "搜索", lambda e: open_search()),
                strip_icon(ft.icons.SETTINGS_OUTLINED, "设置",''')
s = s.replace('''            left=WIN_W - 12 - (24 * 4 + 6), top=(STRIP_H - 24) // 2,
            width=(24 * 4 + 6), height=24,''',
'''            left=WIN_W - 12 - (24 * 5 + 8), top=(STRIP_H - 24) // 2,
            width=(24 * 5 + 8), height=24,''')

# ---------- 4. 首次启动弹提示 ----------
s = s.replace('''    page.run_task(_restore_mirror)''',
'''    page.run_task(_restore_mirror)

    async def _first_run():
        await asyncio.sleep(0.9)
        if not state.onboarded:
            try:
                open_sheet("新手引导", build_onboarding)
            except Exception as e:
                print(f"新手引导失败: {e}")

    page.run_task(_first_run)''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("search+onboarding ok:", s.count("def open_search"), s.count("_first_run"))
