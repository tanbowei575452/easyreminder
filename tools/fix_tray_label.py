# -*- coding: utf-8 -*-
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()
old = '''            pystray.MenuItem("退 提醒还在", None, enabled=False),'''
new = '''            pystray.MenuItem("关闭窗口后仍在托盘提醒", None, enabled=False),'''
if old in s:
    s = s.replace(old, new, 1)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("label fixed:", old not in s)
