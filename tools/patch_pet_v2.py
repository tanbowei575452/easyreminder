# -*- coding: utf-8 -*-
"""桌宠第二版视觉：薄荷渐变底 + 白色圆角卡（不做色键透明，稳）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

s = s.replace(
    'KEY = (255, 0, 255)          # 色键（洋红），用不到这么艳的颜色',
    'KEY = (243, 251, 246)        # 底色（浅薄荷），跟主界面一致')

old_tail = '''    img = img.resize((W, H), Image.LANCZOS)
    flat = Image.new("RGB", (W, H), KEY)
    flat.paste(img, (0, 0), img)
    return flat'''
new_tail = '''    img = img.resize((W, H), Image.LANCZOS)

    # 底：浅薄荷竖向渐变，看起来像一块小卡片，而不是白方块
    bg = Image.new("RGB", (W, H), (247, 253, 250))
    bd = ImageDraw.Draw(bg)
    for i in range(H):
        t = i / float(H - 1)
        col = (int(247 + (226 - 247) * t),
               int(253 + (244 - 253) * t),
               int(250 + (238 - 250) * t))
        bd.line([(0, i), (W, i)], fill=col)
    flat = bg.convert("RGBA")
    flat.alpha_composite(img, (0, 0))
    return flat.convert("RGB")'''
if old_tail in s:
    s = s.replace(old_tail, new_tail)

s = s.replace('''    root.attributes("-transparentcolor", "#ff00ff")
    root.configure(bg="#ff00ff")''', '''    root.configure(bg="#F7FDFA")''')
s = s.replace('''    canvas = tk.Canvas(root, width=W, height=H, bg="#ff00ff",''',
              '''    canvas = tk.Canvas(root, width=W, height=H, bg="#F7FDFA",''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched:", s.count("transparentcolor"), s.count("渐变"))
