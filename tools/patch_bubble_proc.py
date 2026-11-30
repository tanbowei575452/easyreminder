# -*- coding: utf-8 -*-
"""把 main.py 里的浮窗实现换成「独立小进程 + 结果文件」的版本。

原因：tkinter 在子线程里 mainloop 不出窗口（本机实测），而独立进程的主线程就没问题。
顺手把吉祥物图片也传进去。
"""
import io
import re

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

start = s.index("# ============================================================\n"
                "# 屏幕右下角的置顶小浮窗")
end = s.index("AUTO_KEY = r\"Software\\Microsoft\\Windows\\CurrentVersion\\Run\"")

NEW = '''# ============================================================
# 屏幕右下角的置顶小浮窗：起一个独立小进程去画（tkinter 在子线程里不出窗口）
# ============================================================
BUBBLE_OUT = DATA_DIR / "bubble_out.txt"
BUBBLE_ACCENT = "#EE93B1"


def show_bubble(title, when, mascot=None, item_id="", accent=None):
    """拉起 bubble.py 弹浮窗；用户点选后结果写进 BUBBLE_OUT。"""
    try:
        global BUBBLE_ACCENT
        if accent:
            BUBBLE_ACCENT = accent
        import json as _json
        import subprocess
        payload = _json.dumps({
            "title": title,
            "when": when,
            "id": item_id,
            "out": str(BUBBLE_OUT),
            "mascot": mascot or "",
            "accent": BUBBLE_ACCENT,
        }, ensure_ascii=False)

        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--bubble", payload]
        else:
            exe = sys.executable
            pyw = Path(exe).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else Path(exe))
            script = str(Path(__file__).resolve().parent / "bubble.py")
            cmd = [runner, script, payload]

        subprocess.Popen(cmd, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception as e:
        print(f"浮窗启动失败: {e}")
        return False


def read_bubble_result():
    """读掉浮窗写回的结果，返回 (action, item_id) 或 (None, None)。"""
    try:
        if not BUBBLE_OUT.exists():
            return None, None
        txt = BUBBLE_OUT.read_text(encoding="utf-8").strip()
        try:
            BUBBLE_OUT.unlink()
        except Exception:
            pass
        if not txt or "|" not in txt:
            return None, None
        action, _, item_id = txt.partition("|")
        return action.strip(), item_id.strip()
    except Exception:
        return None, None


'''

s = s[:start] + NEW + s[end:]

# 主程序里的队列换成轮询结果文件
s = s.replace('''    import queue as _queue
    bubble_q = _queue.Queue()
    bubble_state = {"open": False, "until": 0.0}''',
'''    bubble_state = {"open": False, "until": 0.0}''')

old_loop_start = s.index("    async def _bubble_loop():")
old_loop_end = s.index("    page.run_task(_bubble_loop)") + len("    page.run_task(_bubble_loop)")
NEW_LOOP = '''    async def _bubble_loop():
        """浮窗里点的「完成 / 稍后 / 知道了」通过一个结果文件回到主程序。"""
        while True:
            await asyncio.sleep(0.5)
            try:
                action, item_id = read_bubble_result()
                if not action:
                    continue
                bubble_state["open"] = False
                if item_id == "catchup":
                    missed = missed_reminders()
                    if action == "snooze" and missed:
                        snooze_all(missed)
                    elif missed:
                        dismiss_catchup(missed)
                    continue
                item = None
                for it in state.items:
                    if it.get("id") == item_id:
                        item = it
                        break
                if item is None:
                    continue
                if action == "done":
                    remind_done(item)
                elif action == "snooze":
                    remind_snooze(item)
            except Exception as e:
                print(f"浮窗回调出错: {e}")

    page.run_task(_bubble_loop)'''
s = s[:old_loop_start] + NEW_LOOP + s[old_loop_end:]

# fire_reminder / catch_up 里的调用签名
s = s.replace('''        show_bubble(item.get("title", ""), when, state.mascot,
                    item.get("id", ""), bubble_q)''',
'''        show_bubble(item.get("title", ""), when,
                    mascot_path(state.mascot), item.get("id", ""),
                    accent=UI["primary"])''')
s = s.replace('''                show_bubble(f"有 {len(missed)} 条提醒没赶上，点开轻记看看",
                            "补发", state.mascot, "catchup", bubble_q)''',
'''                show_bubble(f"有 {len(missed)} 条提醒没赶上，点开轻记看看",
                            "补发", mascot_path(state.mascot), "catchup",
                            accent=UI["primary"])''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched; bubble_q left:", s.count("bubble_q"), "| queue left:", s.count("_queue"))
