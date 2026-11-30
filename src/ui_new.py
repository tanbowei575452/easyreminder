def main(page: ft.Page):
    """轻记 · 主界面（严格按概念图重做）

    布局：
      ┌──────────────────────────────────────────┐
      │ 轻记  把要做的事，轻轻放下        [图标]  │  ← 顶部工具栏 48px
      ├──────────────────────────┬───────────────┤
      │                          │               │
      │   任务卡片列表            │   ● 蓝色     │  ← 右侧圆钮栏 56px
      │                          │   ● 绿色     │
      │                          │   ● 紫色     │
      │                          │   ● 青色     │
      │                          │               │
      │                  [吉祥物] │               │
      └──────────────────────────┴───────────────┘
    """
    page.title = "轻记"
    page.padding = 0
    page.bgcolor = UI["bg"]
    page.theme_mode = ft.ThemeMode.LIGHT

    scale = _screen_dpi_scale()
    FRAME_DX, FRAME_DY = 12, 31
    MINI_W, MINI_H = 78, 400
    FULL_W, FULL_H = 1100, 700
    ui_mode = {"v": "full"}

    def apply_window_mode(full):
        try:
            if full:
                page.window.min_width = int((800 + FRAME_DX) * scale)
                page.window.min_height = int((560 + FRAME_DY) * scale)
                page.window.width = int((FULL_W + FRAME_DX) * scale)
                page.window.height = int((FULL_H + FRAME_DY) * scale)
            else:
                page.window.min_width = int((MINI_W + FRAME_DX) * scale)
                page.window.min_height = int((MINI_H + FRAME_DY) * scale)
                page.window.width = int((MINI_W + FRAME_DX) * scale)
                page.window.height = int((MINI_H + FRAME_DY) * scale)
        except Exception as e:
            print(f"调整窗口失败: {e}")

    apply_window_mode(True)

    # ---------------- 状态 ----------------
    state = AppState()
    loaded = load_state()
    file_existed = DATA_FILE.exists()
    if loaded:
        state.from_dict(loaded)
    if not state.tags:
        state.tags = [
            {"id": "t_imp", "name": "重要", "color": "#E8A76B"},
            {"id": "t_wk", "name": "工作", "color": "#6FA8DC"},
            {"id": "t_lf", "name": "生活", "color": "#71C98D"},
        ]

    MIRROR_KEY = "qingji_state_json"

    async def _mirror_save(payload):
        try:
            await page.client_storage.set_async(MIRROR_KEY, payload)
        except Exception:
            pass

    SAVE_HOOK["fn"] = lambda p: page.run_task(_mirror_save, p)

    # ---------------- 工具函数 ----------------
    def ff():
        return FONT_PRESETS.get(state.font, FONT_PRESETS["system"])["family"]

    def safe_update():
        try:
            page.update()
        except Exception:
            pass

    @contextlib.contextmanager
    def batch_update():
        try:
            yield
        finally:
            safe_update()

    toast_text = ft.Text("", size=12.5, color="#FFFFFF", weight=ft.FontWeight.W_500)
    toast_box = ft.Container(
        content=toast_text,
        bgcolor="#2F3540",
        padding=ft.padding.symmetric(horizontal=18, vertical=9),
        border_radius=18, opacity=0, visible=False,
        animate_opacity=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
    )

    def show_toast(msg):
        toast_text.value = msg
        toast_box.opacity = 1
        toast_box.visible = True
        safe_update()

        async def hide():
            await asyncio.sleep(1.8)
            toast_box.opacity = 0
            safe_update()
            await asyncio.sleep(0.25)
            toast_box.visible = False
            safe_update()

        page.run_task(hide)

    # ============================================================
    # 顶部工具栏（高 48，左右内边距 24，图标 16 / 热区 36 / 间距 8）
    # ============================================================
    def icon_button(icon, tip, on_click, active=False):
        return ft.Container(
            content=ft.Icon(icon, size=16, color=UI["primary"] if active else UI["text_sub"]),
            width=36, height=36, border_radius=9,
            bgcolor=UI["primary_soft"] if active else None,
            alignment=ft.alignment.center,
            tooltip=tip, on_click=on_click, ink=True,
        )

    def build_toolbar():
        return ft.Container(
            content=ft.Row([
                ft.Text("轻记", size=16, weight=ft.FontWeight.W_600,
                        color=UI["text"], font_family=ff()),
                ft.Text("把要做的事，轻轻放下", size=12, color=UI["text_faint"],
                        font_family=ff()),
                ft.Container(
                    content=ft.Row([
                        icon_button(ft.icons.SETTINGS_OUTLINED, "设置",
                                    lambda e: open_panel("设置", build_settings_body)),
                        icon_button(ft.icons.CHECKROOM_OUTLINED, "外观",
                                    lambda e: open_panel("外观", build_appearance_body)),
                        icon_button(ft.icons.DELETE_OUTLINE, "最近删除",
                                    lambda e: open_panel("最近删除", build_trash_body)),
                        icon_button(ft.icons.CLOSE_FULLSCREEN, "收起到小浮窗",
                                    lambda e: toggle_mode()),
                    ], spacing=8),
                    expand=True,
                ),
            ], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER,
               alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
            height=48,
            padding=ft.padding.symmetric(horizontal=24),
        )

    def build_rail():
        """右侧竖排圆钮（宽 56，圆钮 40，间距 12）。"""
        return ft.Container(
            content=ft.Column([
                ft.Container(expand=True),
                build_round_buttons(),
                ft.Container(expand=True),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            width=56,
        )

    def build_round_buttons(size=40, spacing=12):
        spec = [
            ("todo", ft.icons.ADD_TASK, "记个待办"),
            ("habit", ft.icons.REPEAT, "养个习惯"),
            ("limit", ft.icons.BLOCK, "设个约束"),
            ("course", ft.icons.SCHOOL_OUTLINED, "排个课程"),
        ]
        out = []
        for k, icon, tip in spec:
            out.append(ft.Container(
                content=ft.Icon(icon, size=18, color="#FFFFFF"),
                width=size, height=size, border_radius=size // 2,
                bgcolor=TYPES[k]["color"],
                alignment=ft.alignment.center, tooltip=tip,
                shadow=ft.BoxShadow(blur_radius=12, color="#00000012",
                                    offset=ft.Offset(0, 4)),
                on_click=lambda e, _k=k: quick_add(_k), ink=True,
            ))
        return ft.Column(out, spacing=spacing,
                         horizontal_alignment=ft.CrossAxisAlignment.CENTER)

    # ============================================================
    # 列表与空状态
    # ============================================================
    list_host = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)

    def build_empty():
        mascot = mascot_path("box")
        left = ft.Container(
            content=ft.Image(src=mascot, width=200, height=200, fit=ft.ImageFit.CONTAIN)
            if mascot else ft.Container(width=1),
            width=220, alignment=ft.alignment.center,
        )
        right = ft.Column([
            ft.Text("这里还很安静", size=20, weight=ft.FontWeight.W_600,
                    color=UI["text"], font_family=ff()),
            ft.Container(height=8),
            ft.Text("把第一件事交给轻记吧", size=13, color=UI["text_sub"],
                    font_family=ff()),
            ft.Container(height=22),
            ft.Container(
                content=ft.Text("开始记录", size=13, weight=ft.FontWeight.W_600,
                                color="#FFFFFF", font_family=ff()),
                padding=ft.padding.symmetric(horizontal=26, vertical=11),
                bgcolor=UI["primary"], border_radius=22,
                alignment=ft.alignment.center,
                shadow=ft.BoxShadow(blur_radius=16, color="#5BB8A840",
                                    offset=ft.Offset(0, 6)),
                on_click=lambda e: open_editor(None), ink=True,
            ),
        ], spacing=0, alignment=ft.MainAxisAlignment.CENTER)

        return ft.Container(
            content=ft.Row([left, ft.Container(width=36), right],
                           spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            alignment=ft.alignment.centerLeft,
            padding=ft.padding.only(left=40, top=20),
            expand=True,
        )

    def build_item_card(it):
        """单条任务卡（高 56，圆角 12，白底，轻阴影）。"""
        t = TYPES.get(it.get("type", "todo"), TYPES["todo"])
        done = bool(it.get("done"))
        font = ff()

        def toggle_done(e):
            it["done"] = not done
            state.save()
            render_list()

        check = ft.Container(
            content=ft.Icon(ft.icons.CHECK, size=14, color="#FFFFFF")
            if done else None,
            width=20, height=20, border_radius=10,
            bgcolor=UI["primary"] if done else None,
            border=ft.border.all(1.5, UI["primary"] if done else "#D5DAE0"),
            alignment=ft.alignment.center,
            on_click=toggle_done, ink=True,
        )

        title = ft.Text(
            it.get("title", ""), size=13.5, color=UI["text_faint"] if done else UI["text"],
            font_family=font,
            decoration=ft.TextDecoration.LINE_THROUGH if done else None,
            expand=True,
        )

        tag = ft.Container(
            content=ft.Text(t["name"], size=11, color=t["color"], font_family=font),
            padding=ft.padding.symmetric(horizontal=9, vertical=3),
            bgcolor=t["bg"], border_radius=8,
        )

        return ft.Container(
            content=ft.Row([check, title, tag], spacing=14,
                           vertical_alignment=ft.CrossAxisAlignment.CENTER),
            height=56, padding=ft.padding.symmetric(horizontal=16),
            bgcolor=UI["card"], border_radius=12,
            shadow=ft.BoxShadow(blur_radius=8, color="#00000008",
                                offset=ft.Offset(0, 2)),
            on_click=lambda e: open_editor(it), ink=True,
        )

    def render_list():
        list_host.controls.clear()
        items = [x for x in state.items]
        items.sort(key=lambda x: (bool(x.get("done")),
                                  not x.get("pinned", False),
                                  -x.get("createdAt", 0)))
        if not items:
            list_host.controls.append(build_empty())
        else:
            for it in items:
                list_host.controls.append(build_item_card(it))
        safe_update()

    # ============================================================
    # 主布局
    # ============================================================
    content_host = ft.Stack([], expand=True)

    def build_full_ui():
        main_area = ft.Container(
            content=ft.Column([
                build_toolbar(),
                ft.Container(
                    content=list_host,
                    padding=ft.padding.only(left=40, right=8),
                    expand=True,
                ),
            ], spacing=0, expand=True),
            expand=True,
        )
        body = ft.Row([
            main_area,
            build_rail(),
        ], spacing=0, expand=True,
            vertical_alignment=ft.CrossAxisAlignment.STRETCH)
        return ft.Stack([body, toast_box], expand=True)

    def build_mini_ui():
        mascot = mascot_path("normal")
        col = []
        if mascot:
            col += [ft.Image(src=mascot, width=54, height=54, fit=ft.ImageFit.CONTAIN),
                    ft.Container(height=6)]
        col += [
            build_round_buttons(size=40, spacing=11),
            ft.Container(height=10),
            ft.Container(
                content=ft.Icon(ft.icons.OPEN_IN_FULL, size=15, color=UI["primary"]),
                width=34, height=28, border_radius=14,
                bgcolor=UI["primary_soft"], alignment=ft.alignment.center,
                tooltip="展开", on_click=lambda e: toggle_mode(), ink=True,
            ),
        ]
        return ft.Container(
            content=ft.Column(col, spacing=0,
                              alignment=ft.MainAxisAlignment.CENTER,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            expand=True, alignment=ft.alignment.center,
            padding=ft.padding.symmetric(vertical=12),
        )

    def rebuild():
        content_host.controls.clear()
        content_host.controls.append(
            build_full_ui() if ui_mode["v"] == "full" else build_mini_ui()
        )
        safe_update()

    def toggle_mode():
        to_full = ui_mode["v"] == "mini"
        ui_mode["v"] = "full" if to_full else "mini"
        apply_window_mode(to_full)
        rebuild()
        if to_full:
            render_list()

    root = ft.Column([content_host], expand=True)

    # ============================================================
    # 面板（单实例复用）
    # ============================================================
    backdrop = ft.Container(
        left=0, top=0, right=0, bottom=0,
        bgcolor="#00000055", opacity=0, visible=False,
        animate_opacity=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
        on_click=lambda e: close_panel(),
    )
    panel_title = ft.Text("", size=17, weight=ft.FontWeight.W_600,
                          color=UI["text"], font_family=ff())
    panel_body = ft.Container(expand=True)

    panel = ft.Container(
        right=0, top=0, bottom=0, width=460,
        bgcolor=UI["card"],
        border=ft.border.only(left=ft.BorderSide(1, UI["divider"])),
        padding=ft.padding.all(24),
        offset=ft.Offset(1, 0), visible=False,
        animate_offset=ft.Animation(240, ft.AnimationCurve.EASE_OUT),
        content=ft.Column([
            ft.Row([
                panel_title,
                ft.Container(expand=True),
                ft.Container(
                    content=ft.Icon(ft.icons.CLOSE, size=18, color=UI["text_sub"]),
                    width=32, height=32, border_radius=8,
                    alignment=ft.alignment.center,
                    on_click=lambda e: close_panel(), ink=True,
                ),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(height=14),
            panel_body,
        ], spacing=0, expand=True),
    )

    def open_panel(title, body_builder):
        panel_title.value = title
        panel_title.font_family = ff()
        panel_body.content = body_builder()
        panel.offset = ft.Offset(1, 0)
        panel.visible = True
        backdrop.visible = True
        backdrop.opacity = 0
        safe_update()

        async def anim():
            await asyncio.sleep(0.01)
            panel.offset = ft.Offset(0, 0)
            backdrop.opacity = 1
            safe_update()

        page.run_task(anim)

    def close_panel():
        panel.offset = ft.Offset(1, 0)
        backdrop.opacity = 0
        safe_update()

        async def hide():
            await asyncio.sleep(0.26)
            panel.visible = False
            backdrop.visible = False
            safe_update()

        page.run_task(hide)

    # ============================================================
    # 编辑器
    # ============================================================
    form = {"id": None, "type": "todo", "prio": "q2",
            "limitPeriod": "month", "limitCount": 1, "show_opt": False}

    f_title = ft.TextField(hint_text="想做什么呢…", max_length=40, border_radius=10,
                           bgcolor=UI["bg"], border_color=UI["divider"],
                           focused_border_color=UI["primary"], text_size=13.5)
    f_reminder = ft.TextField(hint_text="08:00", width=110, border_radius=10,
                              bgcolor=UI["bg"], border_color=UI["divider"],
                              focused_border_color=UI["primary"], text_size=13.5)
    f_num = ft.TextField(value="1", width=60, text_align=ft.TextAlign.CENTER,
                         border_radius=10, bgcolor=UI["bg"], border_color=UI["divider"],
                         focused_border_color=UI["primary"], text_size=13.5)

    type_row = ft.Row(spacing=8, wrap=True)
    prio_row = ft.Row(spacing=8, wrap=True)
    unit_row = ft.Row(spacing=6)
    weekday_row = ft.Row(spacing=6)
    period_row = ft.Row(spacing=8, wrap=True)
    count_row = ft.Row(spacing=8, wrap=True)
    opt_host = ft.Container(visible=False)

    def chip(text, active, color, on_click, w=None):
        return ft.Container(
            content=ft.Text(text, size=12.5,
                            color=color if active else UI["text_sub"],
                            weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_500,
                            font_family=ff()),
            padding=ft.padding.symmetric(horizontal=12, vertical=8),
            bgcolor=(color + "22") if active else UI["bg"],
            border=ft.border.all(1, color if active else UI["divider"]),
            border_radius=9, width=w,
            on_click=on_click, ink=True,
        )

    def refresh_type():
        type_row.controls.clear()
        for k, v in TYPES.items():
            type_row.controls.append(
                chip(v["name"], form["type"] == k, v["color"],
                     lambda e, _k=k: pick_type(_k)))

    def pick_type(k):
        form["type"] = k
        refresh_type()
        rebuild_editor()

    def refresh_prio():
        prio_row.controls.clear()
        for k in QUADRANT_ORDER:
            q = QUADRANTS[k]
            prio_row.controls.append(
                chip(q["name"], form["prio"] == k, q["color"],
                     lambda e, _k=k: pick_prio(_k)))

    def pick_prio(k):
        form["prio"] = k
        refresh_prio()

    def refresh_unit():
        unit_row.controls.clear()
        for k, name in UNITS.items():
            unit_row.controls.append(
                chip(name, form.get("unit", "day") == k, UI["primary"],
                     lambda e, _k=k: pick_unit(_k)))

    def pick_unit(k):
        form["unit"] = k
        refresh_unit()

    def refresh_weekday():
        weekday_row.controls.clear()
        for i in range(1, 8):
            on = i in form.get("weekdays", [])
            weekday_row.controls.append(
                chip(WSHORT[i], on, UI["primary"], lambda e, _i=i: toggle_wd(_i), w=40))

    def toggle_wd(i):
        wds = form.setdefault("weekdays", [])
        if i in wds:
            wds.remove(i)
        else:
            wds.append(i)
        wds.sort()
        refresh_weekday()

    def refresh_period():
        period_row.controls.clear()
        for k, v in LIMIT_PERIODS.items():
            period_row.controls.append(
                chip(v["name"], form["limitPeriod"] == k, TYPES["limit"]["color"],
                     lambda e, _k=k: pick_period(_k)))

    def pick_period(k):
        form["limitPeriod"] = k
        refresh_period()

    def refresh_count():
        count_row.controls.clear()
        for n in LIMIT_QUICK:
            label = "完全不做" if n == 0 else f"{n} 次"
            count_row.controls.append(
                chip(label, form["limitCount"] == n, TYPES["limit"]["color"],
                     lambda e, _n=n: pick_count(_n)))

    def pick_count(n):
        form["limitCount"] = n
        refresh_count()

    def label(txt):
        return ft.Text(txt, size=12, color=UI["text_sub"],
                       weight=ft.FontWeight.W_500, font_family=ff())

    def build_editor_body():
        refresh_type()
        refresh_prio()
        refresh_unit()
        refresh_weekday()
        refresh_period()
        refresh_count()

        t = form["type"]
        blocks = [
            label("名称"),
            f_title,
            ft.Container(height=6),
            label("类型"),
            type_row,
        ]

        if t == "habit":
            blocks += [
                ft.Container(height=6), label("每日提醒时间（可选）"), f_reminder,
            ]
        elif t == "course":
            blocks += [
                ft.Container(height=6), label("上课的星期"), weekday_row,
            ]
        elif t == "limit":
            blocks += [
                ft.Container(height=6), label("周期"), period_row,
                ft.Container(height=6), label("这个周期最多几次"), count_row,
            ]
        else:
            blocks += [
                ft.Container(height=6), label("持续多久"),
                ft.Row([f_num, unit_row], spacing=8),
            ]

        optional_inner = ft.Column([
            ft.Container(height=6), label("优先级"), prio_row,
        ], spacing=6)

        def toggle_opt(e):
            form["show_opt"] = not form["show_opt"]
            rebuild_editor()

        opt_host.visible = form["show_opt"]
        opt_host.content = optional_inner

        blocks += [
            ft.Container(height=10),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.TUNE, size=14, color=UI["text_faint"]),
                    ft.Text("可选设置", size=12, color=UI["text_sub"], font_family=ff()),
                    ft.Container(expand=True),
                    ft.Icon(ft.icons.EXPAND_LESS if form["show_opt"] else ft.icons.EXPAND_MORE,
                            size=16, color=UI["text_faint"]),
                ], spacing=6),
                padding=ft.padding.symmetric(horizontal=12, vertical=9),
                bgcolor=UI["bg"], border_radius=9,
                on_click=toggle_opt, ink=True,
            ),
            opt_host,
            ft.Container(height=16),
            ft.Container(
                content=ft.Text("保存", size=13.5, weight=ft.FontWeight.W_600,
                                color="#FFFFFF", font_family=ff()),
                padding=ft.padding.symmetric(vertical=12),
                bgcolor=UI["primary"], border_radius=10,
                alignment=ft.alignment.center,
                on_click=lambda e: save_form(), ink=True,
            ),
            ft.Container(height=8),
        ]

        return ft.Column(blocks, spacing=6, scroll=ft.ScrollMode.AUTO, expand=True)

    def rebuild_editor():
        panel_body.content = build_editor_body()
        safe_update()

    def quick_add(type_key):
        reset_form()
        form["type"] = type_key
        open_editor_impl(None, prefill_type=type_key)

    def reset_form():
        form.update({
            "id": None, "type": "todo", "prio": "q2",
            "limitPeriod": "month", "limitCount": 1, "show_opt": False,
            "unit": "day", "weekdays": [],
        })
        f_title.value = ""
        f_reminder.value = ""
        f_num.value = "1"

    def open_editor(item=None):
        reset_form()
        if item:
            form["id"] = item.get("id")
            form["type"] = item.get("type", "todo")
            form["prio"] = quadrant_of(item)
            form["limitPeriod"] = item.get("limitPeriod", "month")
            form["limitCount"] = int(item.get("limitCount", 1) or 0)
            form["unit"] = item.get("durationUnit", "day") or "day"
            form["weekdays"] = list(item.get("weekdays", []))
            f_title.value = item.get("title", "")
            f_reminder.value = item.get("reminderTime", "")
            f_num.value = str(item.get("durationNum", 1))
        open_panel("修改事项" if item else "新建事项", build_editor_body)

    def open_editor_impl(item, prefill_type=None):
        open_panel("新建事项", build_editor_body)

    def save_form():
        title = (f_title.value or "").strip()
        if not title:
            show_toast("先给这件事起个名字")
            return
        pq = QUADRANTS.get(form["prio"], QUADRANTS["q2"])
        data = {
            "title": title,
            "type": form["type"],
            "important": pq["important"],
            "urgent": pq["urgent"],
        }
        t = form["type"]
        if t == "habit":
            data["reminderTime"] = f_reminder.value or ""
        elif t == "course":
            data["weekdays"] = list(form.get("weekdays", []))
        elif t == "limit":
            data["limitPeriod"] = form["limitPeriod"]
            data["limitCount"] = form["limitCount"]
        else:
            try:
                n = max(1, int(f_num.value or 1))
            except ValueError:
                n = 1
            data["durationNum"] = n
            data["durationUnit"] = form.get("unit", "day")

        if form["id"]:
            for it in state.items:
                if it["id"] == form["id"]:
                    it.update(data)
                    break
            msg = "已保存"
        else:
            new_item = {"id": uid(), "done": False, "pinned": False,
                        "createdAt": int(time.time() * 1000)}
            new_item.update(data)
            state.items.insert(0, new_item)
            msg = "已添加"
        state.save()
        close_panel()
        render_list()
        show_toast(msg)

    # ============================================================
    # 设置面板
    # ============================================================
    def build_appearance_body():
        font = ff()
        cards = []
        for k, v in THEMES.items():
            active = state.theme == k
            cards.append(ft.Container(
                content=ft.Column([
                    ft.Container(width=32, height=32, border_radius=16,
                                 bgcolor=v["primary"]),
                    ft.Text(v["name"], size=11.5, color=UI["text_sub"], font_family=font),
                ], spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(horizontal=10, vertical=10),
                bgcolor=UI["card"], border_radius=10,
                border=ft.border.all(2, v["primary"] if active else UI["divider"]),
                on_click=lambda e, _k=k: switch_theme(_k), ink=True,
            ))
        return ft.Column([
            label("主题颜色"),
            ft.Row(cards, spacing=8, wrap=True),
        ], spacing=10, scroll=ft.ScrollMode.AUTO)

    def switch_theme(k):
        state.theme = k
        state.save()
        accent = THEMES[k]["primary"]
        UI["primary"] = accent
        UI["primary_soft"] = THEMES[k]["accent_soft"]
        page.bgcolor = THEMES[k]["bg"]
        rebuild()
        render_list()
        close_panel()
        show_toast(f"已换成「{THEMES[k]['name']}」")

    def build_settings_body():
        tag_list = ft.Column(spacing=6)
        for t in state.tags:
            tag_list.controls.append(ft.Row([
                ft.Container(width=10, height=10, border_radius=5, bgcolor=t["color"]),
                ft.Text(t["name"], size=12.5, color=UI["text"], font_family=ff()),
            ], spacing=8))

        return ft.Column([
            label("数据"),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.FOLDER_OUTLINED, size=16, color=UI["primary"]),
                    ft.Text("数据存储位置", size=12.5, color=UI["text"], font_family=ff()),
                ], spacing=8),
                padding=ft.padding.symmetric(horizontal=12, vertical=10),
                bgcolor=UI["bg"], border_radius=9,
            ),
            ft.Text(str(DATA_FILE), size=10.5, color=UI["text_faint"],
                    font_family=ff(), selectable=True),
            ft.Container(height=10),
            label("我的标签"),
            tag_list,
            ft.Container(height=10),
            label("关于"),
            ft.Text("轻记 · 把要做的事，轻轻放下", size=11.5,
                    color=UI["text_faint"], font_family=ff()),
        ], spacing=8, scroll=ft.ScrollMode.AUTO)

    def build_trash_body():
        if not state.trash:
            return ft.Container(
                content=ft.Text("回收站是空的", size=12.5, color=UI["text_faint"],
                                font_family=ff()),
                padding=ft.padding.symmetric(vertical=40),
            )
        rows = []
        for it in state.trash:
            rows.append(ft.Container(
                content=ft.Row([
                    ft.Text(it.get("title", ""), size=12.5, color=UI["text"],
                            font_family=ff(), expand=True),
                    ft.Container(
                        content=ft.Text("恢复", size=11.5, color=UI["primary"],
                                        font_family=ff()),
                        padding=ft.padding.symmetric(horizontal=10, vertical=5),
                        bgcolor=UI["primary_soft"], border_radius=7,
                        on_click=lambda e, _it=it: restore(_it), ink=True,
                    ),
                ], spacing=8),
                padding=ft.padding.symmetric(vertical=8),
                border=ft.border.only(bottom=ft.BorderSide(1, UI["divider"])),
            ))
        return ft.Column(rows, spacing=0, scroll=ft.ScrollMode.AUTO)

    def restore(item):
        state.trash.remove(item)
        item["createdAt"] = int(time.time() * 1000)
        state.items.insert(0, item)
        state.save()
        close_panel()
        render_list()
        show_toast("已恢复")

    # ============================================================
    # 启动
    # ============================================================
    page.overlay.append(backdrop)
    page.overlay.append(panel)
    page.add(root)

    rebuild()
    render_list()

    async def _startup():
        await asyncio.sleep(0.6)
        apply_window_mode(True)

    page.run_task(_startup)

    async def _restore_mirror():
        if file_existed:
            return
        try:
            raw = await page.client_storage.get_async(MIRROR_KEY)
        except Exception:
            return
        if not raw:
            return
        try:
            state.from_dict(json.loads(raw))
        except Exception:
            return
        state.save()
        render_list()

    page.run_task(_restore_mirror)
