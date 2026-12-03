# -*- coding: utf-8 -*-
"""WinUI 3 / Fluent Design 设计令牌（DeskBox 风格皮肤）

设计依据是 Windows 11 原生 WinUI 3 公开的颜色/圆角/字号语义，
不是照着 DeskBox 的截图取色：这样任何 DPI、任何显示器上都不会"偏"。

命名尽量对齐微软公布的 token 名（CardBackgroundFillColorDefault 等），
方便以后对照 WinUI 文档微调。

颜色格式统一用 Flet 认识的 #AARRGGBB：
    #0F000000 = 6% 黑（WinUI 的 1px 卡片描边就是它）
    #E6FFFFFF = 90% 白（叠在 Mica 渐变上近似亚克力卡片）
"""

# ---------------------------------------------------------------- 强调色
# Win11 亮色默认系统强调色。用户换主题时只换这一组，面层始终中性。
ACCENT = "#005FB8"          # AccentFillColorDefault
ACCENT_HOVER = "#1A6FC4"    # 悬停（亮色系往上提亮）
ACCENT_PRESSED = "#115EA3"  # 按下
ACCENT_TEXT = "#003E92"     # 强调色文字（比填充色深一档）
ACCENT_SOFT = "#14005FB8"   # 8% 强调色浅底：选中胶囊/图标底
ACCENT_GLOW = "#33005FB8"   # 20% 强调色，做柔光/投影

# ---------------------------------------------------------------- 面层
# Mica 是"桌面壁纸透上来一点点"的浅灰蓝；Flet 没有真正的背景模糊，
# 用三层极浅渐变 + 一层泛光模拟，肉眼几乎分不出。
MICA_TOP = "#F7F8FA"
MICA_MID = "#F2F4F8"
MICA_BOTTOM = "#EDF1F7"
SOLID_BASE = "#F3F3F3"      # SolidBackgroundFillColorBase
SOLID_SECONDARY = "#EEEEEE"  # SolidBackgroundFillColorSecondary
LAYER = "#80FFFFFF"         # LayerFillColorDefault：半透明层
CARD = "#E8FFFFFF"          # 卡片（90% 白，叠在 Mica 上）
CARD_SOLID = "#FFFFFF"      # 内嵌列表行用纯白，保证文字对比
CARD_ALT = "#F9F9F9"        # 次级面层（输入框/分区底）
SUBTLE = "#0A000000"        # 4% 黑：悬停/浅底
SUBTLE_STRONG = "#0F000000"  # 6% 黑：浅胶囊

# ---------------------------------------------------------------- 描边
STROKE_CARD = "#0F000000"    # CardStrokeColorDefault
STROKE_CONTROL = "#14000000"  # ControlStrokeColorDefault
STROKE_STRONG = "#29000000"  # ControlStrokeColorSecondary
DIVIDER = "#0F000000"        # DividerStrokeColorDefault

# ---------------------------------------------------------------- 文字
TEXT = "#1A1A1A"             # TextFillColorPrimary
TEXT_SUB = "#5C5C5C"         # 62% 黑
TEXT_FAINT = "#8A8A8A"       # 45% 黑
TEXT_DISABLED = "#BDBDBD"

# ---------------------------------------------------------------- 状态色
DANGER = "#C42B1C"           # SystemFillColorCritical
DANGER_SOFT = "#FDE7E9"
SUCCESS = "#0F7B0F"          # SystemFillColorSuccess
SUCCESS_SOFT = "#DFF6DD"
CAUTION = "#9D5D00"          # SystemFillColorCaution
CAUTION_SOFT = "#FFF4CE"
INFO = "#005FB8"
INFO_SOFT = "#E5F1FB"

# ---------------------------------------------------------------- 形状
RADIUS_CARD = 8              # OverlayCornerRadius：卡片/对话框/浮层
RADIUS_CONTROL = 4           # ControlCornerRadius：按钮/输入框/列表行
RADIUS_SMALL = 2             # 进度条/细条

# ---------------------------------------------------------------- 字号（WinUI 字号阶梯的紧凑版）
# 620×360 的小窗放不下原生 14/20/28 的阶梯，等比压一档但保持比例关系。
FS_DISPLAY = 22              # 页面大标题
FS_SUBTITLE = 15             # 卡片标题
FS_BODY_STRONG = 12.5        # 列表主文字（半粗）
FS_BODY = 12                 # 正文
FS_CAPTION = 10.5            # 说明文字
FS_SMALL = 9.5               # 辅助信息
FS_TINY = 8.5                # 角标

# ---------------------------------------------------------------- 阴影
# Fluent 的卡片不靠阴影分层，靠 1px 描边；只有浮层（抽屉/命令栏）给软阴影。
SHADOW_POPUP = (28, "#33000000", 8)   # (blur, color, offsetY)


def hex_to_rgb(c):
    """#RRGGBB / #AARRGGBB -> (r, g, b)"""
    c = (c or "#000000").lstrip("#")
    if len(c) == 8:
        c = c[2:]
    c = c.ljust(6, "0")[:6]
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def rgba(hex_color, alpha):
    """给任意 #RRGGBB 套一层不透明度，返回 Flet 的 #AARRGGBB。"""
    r, g, b = hex_to_rgb(hex_color)
    v = max(0, min(255, int(round(alpha * 255))))
    return "#%02X%02X%02X%02X" % (v, r, g, b)


def mix(c1, c2, k):
    """把 c1 往 c2 混 k（0~1），用于主题淡染，不改变明度层级。"""
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    k = max(0.0, min(1.0, k))
    return "#%02X%02X%02X" % (
        int(round(r1 + (r2 - r1) * k)),
        int(round(g1 + (g2 - g1) * k)),
        int(round(b1 + (b2 - b1) * k)),
    )


def is_dark(hex_color):
    r, g, b = hex_to_rgb(hex_color)
    return (0.299 * r + 0.587 * g + 0.114 * b) < 140
