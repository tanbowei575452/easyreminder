# -*- coding: utf-8 -*-
"""桌宠 v3：只留吉祥物本体，四周完全透明（Tk transparentcolor + 洋红色键）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

# 尺寸 & 色键
s = s.replace('KEY = (243, 251, 246)        # 底色（浅薄荷），跟主界面一致',
              'KEY = (255, 0, 255)          # 色键（洋红）：这个颜色的像素会被系统抠成透明')
s = s.replace('W, H = 152, 196              # 窗口尺寸',
              'W, H = 132, 152              # 窗口尺寸（只包住吉祥物）')

# 整段 render_pet 换成「只画吉祥物」
start = s.index('def render_pet(')
end = s.index('def main():')
NEW = '''def render_pet(mascot, done=0, total=0, accent=(238, 147, 177), hint=""):
    """只画吉祥物本体：透明的地方留成色键，窗口就是一只宠物。"""
    canvas = Image.new("RGBA", (W * 3, H * 3), (0, 0, 0, 0))
    mpath = ASSETS / f"{mascot}.png"
    try:
        m = Image.open(mpath).convert("RGBA")
        target_h = (H - 10) * 3
        k = target_h / float(m.height)
        m = m.resize((max(1, int(m.width * k)), target_h), Image.LANCZOS)
        # 边缘 alpha 硬一下：避免半透明像素和色键混出粉色毛边
        r, g, b, a = m.split()
        a = a.point(lambda v: 255 if v >= 120 else 0)
        m = Image.merge("RGBA", (r, g, b, a))
        canvas.alpha_composite(m, ((canvas.width - m.width) // 2,
                                   canvas.height - m.height))
    except Exception as e:
        print("画吉祥物失败:", e)

    canvas = canvas.resize((W, H), Image.LANCZOS)
    flat = Image.new("RGB", (W, H), KEY)
    flat.paste(canvas, (0, 0), canvas)
    return flat


'''
s = s[:start] + NEW + s[end:]

# 窗口恢复色键透明
s = s.replace('''    root.configure(bg="#F7FDFA")''',
'''    root.attributes("-transparentcolor", "#ff00ff")
    root.configure(bg="#ff00ff")''')
s = s.replace('''    canvas = tk.Canvas(root, width=W, height=H, bg="#F7FDFA",''',
              '''    canvas = tk.Canvas(root, width=W, height=H, bg="#ff00ff",''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("pet v3 ok:", s.count("transparentcolor"), s.count("色键"))
