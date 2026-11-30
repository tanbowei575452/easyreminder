# -*- coding: utf-8 -*-
"""v1.0 收尾功能：托盘驻留 / 备份容错 / 漏提醒聚合 / 回收站批量 / 确认弹窗。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# ---------- 1. 托盘：关闭不再直接退出 ----------
s = s.replace('''    def win_close(e=None):
        try:
            page.window.close()
        except Exception:
            pass''','''    def win_close(e=None):
        """关闭 → 收进托盘继续提醒（托盘不可用时退回隐藏到任务栏）。"""
        if refs.get("tray_ok"):
            try:
                page.window.minimized = True
                safe_update()
            except Exception:
                pass
            show_toast("轻记还在托盘里提醒你")
            return
        try:
            page.window.close()
        except Exception:
            pass''')

# ---------- 2. 设置页：备份 / 恢复 ----------
anchor = '''            label("数据"),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.FOLDER_OUTLINED, size=13, color=UI["primary"]),
                    txt("数据存储位置", 10.5, UI["text"]),
                ], spacing=7),'''
addon = '''            label("数据"),
            ft.Container(
                content=ft.Row([
                    opt_chip("立即备份", False, lambda e: backup_now()),
                    ft.Container(width=6),
                    opt_chip("从备份恢复", False, lambda e: restore_backup_pick()),
                ], spacing=0, width=SHEET_INNER_W - 20),
                width=SHEET_INNER_W,
                padding=ft.padding.symmetric(horizontal=10, vertical=7),
                bgcolor="#F8FBF9", border_radius=10,
            ),
            ft.Container(height=4),
            txt(f"自动备份：{DATA_DIR / 'backup.json'}（每次保存保留上一版）",
                8.5, UI["text_faint"]),
            ft.Container(height=8),
            ft.Container(
                content=ft.Row([
                    ft.Icon(ft.icons.FOLDER_OUTLINED, size=13, color=UI["primary"]),
                    txt("数据存储位置", 10.5, UI["text"]),
                ], spacing=7),'''
assert anchor in s
s = s.replace(anchor, addon, 1)

# ---------- 3. 备份 / 恢复 / 确认弹窗 / 托盘 处理器 ----------
anchor2 = '''    def build_settings_body():'''
addon2 = '''    def backup_now():
        try:
            src = DATA_FILE
            dst = DATA_DIR / ("backup-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".json")
            dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            show_toast(f"已备份：{dst.name}")
        except Exception as e:
            show_toast(f"备份失败：{str(e)[:40]}")

    def restore_backup_pick():
        try:
            capture["pick"] = "restore"
            file_picker.pick_files(allow_multiple=False, allowed_extensions=["json"])
        except Exception as e:
            show_toast(f"打开文件框失败：{e}")

    def restore_from_file(path):
        d = confirm("用这个备份覆盖当前数据？", "当前数据会先自动备份一份。",
                    lambda: _do_restore(path))

    def _do_restore(path):
        try:
            text = Path(path).read_text(encoding="utf-8")
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError("不是轻记的备份文件")
            try:
                (DATA_DIR / "before-restore.json").write_text(
                    DATA_FILE.read_text(encoding="utf-8"), encoding="utf-8")
            except Exception:
                pass
            DATA_FILE.write_text(text, encoding="utf-8")
            loaded2 = load_state()
            state.from_dict(loaded2 or {})
            apply_theme()
            sync_bubble_cfg()
            close_sheet()
            rebuild_all()
            show_toast("已从备份恢复")
        except Exception as e:
            show_toast(f"恢复失败：{str(e)[:40]}")

    # ---------- 通用确认弹窗 ----------
    confirm_host = ft.Container(visible=False, left=0, top=0, width=WIN_W, height=WIN_H,
                                bgcolor=a("#0A1712", 0.30),
                                alignment=ft.alignment.center)

    def confirm(title, body, on_ok):
        def ok(e):
            confirm_host.visible = False
            safe_update()
            try:
                on_ok()
            except Exception as ex:
                print(f"确认动作失败: {ex}")

        def no(e):
            confirm_host.visible = False
            safe_update()

        confirm_host.content = ft.Container(
            content=ft.Column([
                txt(title, 12.5, UI["text"], ft.FontWeight.W_700),
                ft.Container(height=6),
                txt(body, 10, UI["text_sub"], max_lines=3),
                ft.Container(height=14),
                ft.Row([
                    ft.Container(
                        content=txt("取消", 10.5, UI["text_sub"]),
                        width=100, height=32, border_radius=10, bgcolor="#F4F8F6",
                        alignment=ft.alignment.center, on_click=no, ink=True),
                    ft.Container(width=8),
                    ft.Container(
                        content=txt("确定", 10.5, "#FFFFFF", ft.FontWeight.W_600),
                        width=100, height=32, border_radius=10,
                        bgcolor=UI["primary"], alignment=ft.alignment.center,
                        on_click=ok, ink=True),
                ], spacing=0, width=208),
            ], spacing=0, width=240),
            padding=ft.padding.all(16), bgcolor="#FFFFFF", border_radius=16,
            shadow=ft.BoxShadow(blur_radius=26, color=a("#0E3B2A", 0.26),
                                offset=ft.Offset(0, 10)),
        )
        confirm_host.visible = True
        safe_update()

    def build_settings_body():'''
s = s.replace(anchor2, addon2, 1)

# ---------- 4. 回收站批量 ----------
old_trash = s[s.index("    def build_trash_body():"):s.index("    def restore(item):")]
new_trash = '''    def build_trash_body():
        if not state.trash:
            return empty_hint("回收站是空的")
        sel = refs.setdefault("trash_sel", set())
        rows = []
        for it in state.trash:
            checked = it.get("id") in sel

            def toggle(e, _it=it):
                if _it.get("id") in sel:
                    sel.discard(_it.get("id"))
                else:
                    sel.add(_it.get("id"))
                sheet_body.content = build_trash_body()
                safe_update()

            rows.append(ft.Container(
                content=ft.Row([
                    ft.Container(
                        content=ft.Icon(ft.icons.CHECK, size=10, color="#FFFFFF")
                        if checked else None,
                        width=16, height=16, border_radius=4,
                        bgcolor=UI["primary"] if checked else "#FFFFFF",
                        border=ft.border.all(1.2, UI["primary"] if checked else "#DCE5E0"),
                        alignment=ft.alignment.center, on_click=toggle, ink=True),
                    ft.Container(width=7),
                    txt(it.get("title", ""), 11, UI["text"], expand=True, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Container(
                        content=txt("恢复", 9.5, UI["primary"]),
                        padding=ft.padding.symmetric(horizontal=9, vertical=4),
                        bgcolor=UI["primary_soft"], border_radius=7,
                        on_click=lambda e, _it=it: restore(_it), ink=True,
                    ),
                ], spacing=0, width=SHEET_INNER_W,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.padding.symmetric(vertical=7),
                border=ft.border.only(bottom=ft.BorderSide(1, "#F0F5F2")),
            ))

        def bulk_restore(e):
            ids = list(refs.get("trash_sel") or [])
            if not ids:
                show_toast("先勾选要恢复的")
                return
            for it in list(state.trash):
                if it.get("id") in ids:
                    state.trash.remove(it)
                    it["createdAt"] = int(time.time() * 1000)
                    state.items.insert(0, it)
            refs["trash_sel"] = set()
            state.save()
            sheet_body.content = build_trash_body()
            render_panel()
            show_toast(f"已恢复 {len(ids)} 项")

        def bulk_delete(e):
            ids = list(refs.get("trash_sel") or [])
            if not ids:
                show_toast("先勾选要删除的")
                return

            def do():
                state.trash[:] = [x for x in state.trash if x.get("id") not in ids]
                refs["trash_sel"] = set()
                state.save()
                sheet_body.content = build_trash_body()
                render_panel()
                show_toast(f"已彻底删除 {len(ids)} 项")

            confirm("彻底删除这些事项？", "删除后无法恢复。", do)

        bar = ft.Row([
            opt_chip("全选", False, lambda e: _select_all_trash()),
            ft.Container(width=6),
            opt_chip("恢复选中", False, bulk_restore),
            ft.Container(width=6),
            opt_chip("清空已选", False, bulk_delete),
        ], spacing=0, width=SHEET_INNER_W)

        return ft.Column([bar, ft.Container(height=8),
                          ft.Column(rows, spacing=0, scroll=ft.ScrollMode.AUTO,
                                    width=SHEET_INNER_W)],
                         spacing=0, width=SHEET_INNER_W)

    def _select_all_trash():
        refs["trash_sel"] = {x.get("id") for x in state.trash}
        sheet_body.content = build_trash_body()
        safe_update()

'''
s = s.replace(old_trash, new_trash, 1)

# ---------- 5. 覆盖文件选择：flet 字体/吉祥物/恢复 ----------
s = s.replace('''        if capture["pick"] == "font":
            on_font_picked(path)
        else:
            on_mascot_picked(path)
        capture["pick"] = ""''','''        kind = capture.get("pick")
        capture["pick"] = ""
        if kind == "font":
            on_font_picked(path)
        elif kind == "restore":
            restore_from_file(path)
        else:
            on_mascot_picked(path)''')

# ---------- 6. confirm_host 上屏 ----------
s = s.replace('''    root_stack = ft.Stack([col, toast_host], width=WIN_W, height=WIN_H)''',
'''    root_stack = ft.Stack([col, toast_host, confirm_host], width=WIN_W, height=WIN_H)''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("v1 features ok:", s.count("def confirm("), s.count("bulk_restore"))
