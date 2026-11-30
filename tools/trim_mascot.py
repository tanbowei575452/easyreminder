# -*- coding: utf-8 -*-
"""去掉吉祥物图片外围的白色贴纸描边。

原图是「贴纸」风格：主体外面有一圈白色轮廓 + 浅灰投影。
这里按「找到主体外接框」的思路，把外圈的白色描边裁掉。
"""
import os
from collections import deque

from PIL import Image

DIR = r"C:\Users\SCEACE\Easyreminder\assets\mascot"


def trim(name):
    p = os.path.join(DIR, name + ".png")
    if not os.path.exists(p):
        return
    img = Image.open(p).convert("RGBA")
    w, h = img.size
    px = img.load()

    # 从四边做 flood fill，清除「接近白色」的像素（白描边 + 灰投影）
    def is_whiteish(c):
        r, g, b, a = c
        if a < 10:
            return True
        return r > 200 and g > 200 and b > 200 and (max(r, g, b) - min(r, g, b)) < 22

    visited = bytearray(w * h)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            q.append((x, y))

    while q:
        x, y = q.popleft()
        idx = y * w + x
        if visited[idx]:
            continue
        visited[idx] = 1
        if not is_whiteish(px[x, y]):
            continue
        px[x, y] = (0, 0, 0, 0)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx]:
                q.append((nx, ny))

    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    img.save(p, "PNG", optimize=True)
    print(f"{name}: {w}x{h} -> {img.size}")


if __name__ == "__main__":
    for f in sorted(os.listdir(DIR)):
        if f.endswith(".png"):
            trim(f[:-4])
