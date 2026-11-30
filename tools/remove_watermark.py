# -*- coding: utf-8 -*-
"""裁掉吉祥物图片右下角的「豆包AI生成」水印。"""
import os
from PIL import Image

DIR = r"C:\Users\SCEACE\Easyreminder\assets\mascot"


def clean(name):
    p = os.path.join(DIR, name + ".png")
    if not os.path.exists(p):
        print(f"{name}: 不存在")
        return
    img = Image.open(p).convert("RGBA")
    w, h = img.size

    # 水印在右下角，且是一块独立的浅灰文字。
    # 做法：把右下角区域里的半透明浅色像素清成全透明。
    px = img.load()
    cleared = 0
    for y in range(int(h * 0.82), h):
        for x in range(int(w * 0.62), w):
            r, g, b, a = px[x, y]
            # 浅灰文字（RGB 都比较高、接近中性色）
            if a > 0 and r > 150 and g > 150 and b > 150 and abs(r - g) < 30 and abs(g - b) < 30:
                px[x, y] = (r, g, b, 0)
                cleared += 1

    # 再按 alpha 重新裁剪
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    img.save(p, "PNG", optimize=True)
    print(f"{name}: 清除 {cleared} 像素, 新尺寸 {img.size}")


if __name__ == "__main__":
    for f in os.listdir(DIR):
        if f.endswith(".png"):
            clean(f[:-4])
