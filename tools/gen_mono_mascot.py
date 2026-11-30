"""生成默认黑白简约桌宠「小墨」的静态表情素材。

只用灰阶，透明背景，尺寸 512×512。生成结果放在 assets/mascot/mono/。
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "mascot" / "mono"
OUT.mkdir(parents=True, exist_ok=True)

S = 512
INK = "#1A1A1A"
PAPER = "#FAFAFA"
SHADE = "#E2E2E2"
BLUSH = "#D2D2D2"


def new():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def body(d):
    # 小耳朵
    d.polygon([(150, 158), (128, 62), (222, 122)], fill=PAPER, outline=INK)
    d.line([(150, 158), (128, 62), (222, 122)], fill=INK, width=11, joint="curve")
    d.polygon([(362, 158), (384, 62), (290, 122)], fill=PAPER, outline=INK)
    d.line([(362, 158), (384, 62), (290, 122)], fill=INK, width=11, joint="curve")
    # 圆团身体
    d.ellipse([86, 116, 426, 456], fill=PAPER, outline=INK, width=12)
    # 脚下阴影
    d.ellipse([166, 432, 346, 466], fill=SHADE)
    # 腮红
    d.ellipse([142, 296, 194, 322], fill=BLUSH)
    d.ellipse([318, 296, 370, 322], fill=BLUSH)


def eyes_open(d):
    d.ellipse([184, 238, 218, 286], fill=INK)
    d.ellipse([294, 238, 328, 286], fill=INK)
    d.ellipse([192, 244, 202, 254], fill="#FFFFFF")
    d.ellipse([302, 244, 312, 254], fill="#FFFFFF")


def eyes_blink(d):
    d.arc([184, 244, 218, 280], start=200, end=340, fill=INK, width=10)
    d.ellipse([294, 238, 328, 286], fill=INK)
    d.ellipse([302, 244, 312, 254], fill="#FFFFFF")


def eyes_happy(d):
    d.arc([184, 248, 218, 282], start=200, end=340, fill=INK, width=10)
    d.arc([294, 248, 328, 282], start=200, end=340, fill=INK, width=10)


def eyes_sleep(d):
    d.arc([184, 250, 218, 278], start=20, end=160, fill=INK, width=10)
    d.arc([294, 250, 328, 278], start=20, end=160, fill=INK, width=10)


def mouth_flat(d):
    d.arc([232, 318, 280, 344], start=20, end=160, fill=INK, width=8)


def mouth_smile(d):
    d.arc([226, 308, 286, 356], start=20, end=160, fill=INK, width=9)
    d.ellipse([244, 334, 268, 354], fill="#EFEFEF", outline=INK, width=5)


def heart(d, cx, cy, scale=1.0):
    pts = []
    for i in range(0, 360, 12):
        import math
        t = math.radians(i)
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) -
              2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * scale, cy + y * scale))
    d.polygon(pts, fill="#FFFFFF", outline=INK)
    d.line(pts + [pts[0]], fill=INK, width=6, joint="curve")


def save(name, draw_fn):
    im, d = new()
    body(d)
    draw_fn(d)
    p = OUT / f"{name}.png"
    im.save(p)
    print(f"saved {p}")


def normal(d):
    eyes_open(d)
    mouth_flat(d)


def blink(d):
    eyes_blink(d)
    mouth_flat(d)


def happy(d):
    eyes_happy(d)
    mouth_smile(d)
    d.line([(108, 190), (128, 168)], fill=INK, width=7)
    d.line([(404, 190), (384, 168)], fill=INK, width=7)


def love(d):
    eyes_happy(d)
    mouth_smile(d)
    heart(d, 352, 210, 1.5)


def sleep(d):
    eyes_sleep(d)
    mouth_flat(d)
    d.text((366, 150), "z", fill=INK)
    d.text((392, 122), "z", fill=INK)


if __name__ == "__main__":
    save("mono_01", normal)
    save("mono_02", blink)
    save("mono_03", happy)
    save("mono_04", love)
    save("mono_05", sleep)
