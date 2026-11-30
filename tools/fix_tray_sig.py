# -*- coding: utf-8 -*-
"""修托盘：pystray 的菜单回调签名是 (icon, item)，之前写成了 Flet 事件签名。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

s = s.replace('''    def tray_show(hwnd=None, icon=None, item=None):''',
              '''    def tray_show(icon=None, item=None):''')
s = s.replace('''    def tray_quit(hwnd=None, icon=None, item=None):''',
              '''    def tray_quit(icon=None, item=None):''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("tray signature fixed")
