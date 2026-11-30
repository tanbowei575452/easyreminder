# -*- coding: utf-8 -*-
"""把 main.py 里的 main() 函数整体替换成新版 UI。"""
import io
import re

MAIN = r"C:\Users\SCEACE\Easyreminder\src\main.py"
NEW_UI = r"C:\Users\SCEACE\Easyreminder\src\ui_new.py"

src = io.open(MAIN, encoding="utf-8").read()
new_main_body = io.open(NEW_UI, encoding="utf-8").read()

# main() 起点
start_marker = "def main(page: ft.Page):"
# 终点：_get_app 之前
end_marker = "def _get_app():"

i = src.index(start_marker)
j = src.index(end_marker)

head = src[:i]
tail = src[j:]

result = head + new_main_body.rstrip() + "\n\n\n" + tail
io.open(MAIN, "w", encoding="utf-8", newline="\n").write(result)
print(f"replaced main(): {j - i} chars -> {len(new_main_body)} chars")
print(f"total lines now: {result.count(chr(10)) + 1}")
