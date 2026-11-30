# -*- coding: utf-8 -*-
"""系统托盘驻留 + 双击切换主界面（pystray + pillow）。"""
import io

MAIN = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(MAIN, encoding="utf-8").read()

# 1) 顶条关闭按钮 = 收到托盘（已在 patch_v1 里改过 win_close），这里补托盘本体
anchor = '''    def win_minimize(e=None):'''
addon = '''    def tray_show(hwnd=None, icon=None, item=None):
        """托盘双击：把主窗口叫回来。"""
        try:
            page.window.minimized = False
            safe_update()
            page.window.to_front()
        except Exception:
            pass

    def tray_quit(hwnd=None, icon=None, item=None):
        try:
            if icon is not None:
                icon.stop()
        except Exception:
            pass
        try:
            page.window.close()
        except Exception:
            pass

    def start_tray():
        try:
            import threading
            import pystray
            from PIL import Image as PILImage
        except Exception as e:
            print(f"[轻记] 托盘不可用（未装 pystray）：{e}")
            return
        icon_path = Path(MASCOT_DIR) / f"{state.mascot}.png"
        if not icon_path.exists():
            icon_path = Path(MASCOT_DIR) / "heart.png"

        def build_icon():
            try:
                img = PILImage.open(icon_path).convert("RGBA")
                bg = PILImage.new("RGBA", img.size, (255, 255, 255, 255))
                bg.alpha_composite(img)
                return bg.resize((64, 64))
            except Exception:
                return PILImage.new("RGB", (64, 64), (63, 201, 160))

        menu = pystray.Menu(
            pystray.MenuItem("打开轻记", tray_show, default=True),
            pystray.MenuItem("退 提醒还在", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", tray_quit),
        )
        try:
            icon = pystray.Icon("qingji", build_icon(), "轻记", menu)
            threading.Thread(target=icon.run, daemon=True).start()
            refs["tray_ok"] = True
            print("[轻记] 托盘已就绪")
        except Exception as e:
            print(f"[轻记] 托盘启动失败: {e}")

    def win_minimize(e=None):'''
assert anchor in s
s = s.replace(anchor, addon, 1)

# 2) 初始化后启动托盘
anchor2 = '''    page.add(root)
    rebuild_all()'''
addon2 = '''    page.add(root)
    rebuild_all()
    start_tray()

    try:
        page.window.prevent_close = False
    except Exception:
        pass'''
if anchor2 in s:
    s = s.replace(anchor2, addon2, 1)

io.open(MAIN, "w", encoding="utf-8", newline="\n").write(s)
print("tray ok:", s.count("start_tray"))
