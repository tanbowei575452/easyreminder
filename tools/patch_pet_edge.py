# -*- coding: utf-8 -*-
"""去掉吉祥物边缘的粉色毛边：把缩放到最终尺寸后再做 alpha 硬边。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

old = '''        # 边缘 alpha 硬一下：避免半透明像素和色键混出粉色毛边
        r, g, b, a = m.split()
        a = a.point(lambda v: 255 if v >= 120 else 0)
        m = Image.merge("RGBA", (r, g, b, a))
        canvas.alpha_composite(m, ((canvas.width - m.width) // 2,
                                   canvas.height - m.height))'''
new = '''        canvas.alpha_composite(m, ((canvas.width - m.width) // 2,
                                   canvas.height - m.height))'''
if old in s:
    s = s.replace(old, new)

old2 = '''    canvas = canvas.resize((W, H), Image.LANCZOS)
    flat = Image.new("RGB", (W, H), KEY)
    flat.paste(canvas, (0, 0), canvas)
    return flat'''
new2 = '''    canvas = canvas.resize((W, H), Image.LANCZOS)
    # 缩到最终尺寸后再做 alpha 硬边，否则边缘会和洋红色键混出粉边
    r, g, b, a = canvas.split()
    a = a.point(lambda v: 255 if v >= 150 else 0)
    canvas = Image.merge("RGBA", (r, g, b, a))
    flat = Image.new("RGB", (W, H), KEY)
    flat.paste(canvas, (0, 0), canvas)
    return flat'''
if old2 in s:
    s = s.replace(old2, new2)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("edge fix ok")
