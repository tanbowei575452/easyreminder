# -*- coding: utf-8 -*-
"""把棋盘格背景的吉祥物 JPG 转成透明底 PNG，并裁掉多余留白。"""
import os
from PIL import Image, ImageFilter

SRC_DIR = r"C:\Users\SCEACE\Easyreminder\assets\mascot"
OUT_DIR = SRC_DIR


def is_bg(pixel, tol=18):
    """棋盘格背景：接近白的浅灰交织格。"""
    r, g, b = pixel[:3]
    return r > 235 and g > 235 and b > 235


def process(name):
    src = os.path.join(SRC_DIR, name + ".jpg")
    img = Image.open(src).convert("RGB")
    w, h = img.size
    px = img.load()

    # 用 flood fill 的思路：从四边向内扩散，只清除与边缘连通的浅色区域，
    # 这样吉祥物内部的白色高光不会被误删。
    from collections import deque
    visited = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg(px[x, y]):
                q.append((x, y)); visited[y * w + x] = 1
    for y in range(h):
        for x in (0, w - 1):
            if is_bg(px[x, y]) and not visited[y * w + x]:
                q.append((x, y)); visited[y * w + x] = 1

    mask = Image.new("L", (w, h), 255)
    mp = mask.load()
    while q:
        x, y = q.popleft()
        mp[x, y] = 0
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                if is_bg(px[nx, ny]):
                    visited[ny * w + nx] = 1
                    q.append((nx, ny))

    # 羽化边缘，避免锯齿
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))

    out = img.convert("RGBA")
    out.putalpha(mask)

    # 按 alpha 裁掉四周空白
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)

    # 统一缩放到 320px 高，控制体积
    tw = int(out.width * (320 / out.height))
    out = out.resize((tw, 320), Image.LANCZOS)

    dst = os.path.join(OUT_DIR, name + ".png")
    out.save(dst, "PNG", optimize=True)
    print(f"{name}.png  {out.size}  {os.path.getsize(dst) // 1024} KB")
    return dst


if __name__ == "__main__":
    for n in ["normal", "happy", "heart", "box", "sleep", "sad", "cry", "angry", "run", "pat"]:
        try:
            process(n)
        except Exception as e:
            print(f"{n} FAILED: {e}")
