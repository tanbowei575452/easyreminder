# -*- coding: utf-8 -*-
"""主界面不再进桌宠视图（桌宠已独立）。"""
import io
import re

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

s2 = re.sub(r"self\.pet_mode = bool\(d\.get\(\"pet_mode\", [^)]*\)\)",
            "self.pet_mode = False   # 桌宠已独立成 pet_app.py，主界面不再进桌宠视图",
            s)

io.open(P, "w", encoding="utf-8", newline="\n").write(s2)
print("replaced:", s != s2)
