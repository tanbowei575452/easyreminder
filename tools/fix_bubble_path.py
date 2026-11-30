# -*- coding: utf-8 -*-
"""把 BUBBLE_OUT 改成惰性路径函数（DATA_DIR 定义在后）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

s = s.replace(
    'BUBBLE_OUT = DATA_DIR / "bubble_out.txt"',
    'def bubble_out_path():\n'
    '    """浮窗把点击结果写在这里（DATA_DIR 定义在后面，所以用函数取）。"""\n'
    '    return DATA_DIR / "bubble_out.txt"')

s = s.replace('"out": str(BUBBLE_OUT),', '"out": str(bubble_out_path()),')

s = s.replace('''        if not BUBBLE_OUT.exists():
            return None, None
        txt = BUBBLE_OUT.read_text(encoding="utf-8").strip()
        try:
            BUBBLE_OUT.unlink()''',
'''        p = bubble_out_path()
        if not p.exists():
            return None, None
        txt = p.read_text(encoding="utf-8").strip()
        try:
            p.unlink()''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("BUBBLE_OUT left:", s.count("BUBBLE_OUT"))
