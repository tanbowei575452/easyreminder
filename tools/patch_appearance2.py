# -*- coding: utf-8 -*-
"""给「上传吉祥物」加上 capture 标记，并在浮窗页签里加主界面尺寸。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

old = '''    def pick_mascot_file():
        try:
            file_picker.pick_files'''
new = '''    def pick_mascot_file():
        try:
            capture["pick"] = "mascot"
            file_picker.pick_files'''
if old in s:
    s = s.replace(old, new)

# 浮窗页签：加「主界面大小」
anchor = '''        return ft.Column([
            label("浮窗位置"),
            pos_row,'''
replacement = '''        ui_row = ft.Row([
            opt_chip("小", state.ui_size == "s",
                     lambda e: pick_ui_size("s")),
            opt_chip("中", state.ui_size == "m",
                     lambda e: pick_ui_size("m")),
            opt_chip("大", state.ui_size == "l",
                     lambda e: pick_ui_size("l")),
        ], spacing=6, width=SHEET_INNER_W)

        return ft.Column([
            label("主界面大小"),
            ui_row,
            ft.Container(height=6),
            label("浮窗位置"),
            pos_row,'''
if anchor in s:
    s = s.replace(anchor, replacement)

# pick_ui_size 处理器
anchor2 = '''    def apply_ui_size():'''
replacement2 = '''    def pick_ui_size(k):
        state.ui_size = k
        state.save()
        apply_ui_size()

    def apply_ui_size():'''
if anchor2 in s:
    s = s.replace(anchor2, replacement2, 1)

# 启动时套用一次尺寸
anchor3 = '''    page.add(root)
    rebuild_all()'''
replacement3 = '''    page.add(root)
    rebuild_all()

    async def _apply_size_later():
        await asyncio.sleep(1.2)
        apply_ui_size()

    page.run_task(_apply_size_later)'''
if anchor3 in s:
    s = s.replace(anchor3, replacement3)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched; ui_size refs:", s.count('ui_size'))
