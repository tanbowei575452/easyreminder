# -*- coding: utf-8 -*-
"""单击/双击去抖：单击先等 250ms，双击就取消说话直接换装。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

s = s.replace('''            on_tap=lambda e: mascot_talk(),
            on_double_tap=lambda e: mascot_next(),''',
'''            on_tap=lambda e: mascot_tap(),
            on_double_tap=lambda e: mascot_double(),''')

anchor = '''    def mascot_all_names():'''
addon = '''    def mascot_tap():
        """单击：先等一小会儿，防止双击时又说又换。"""
        mascot_state["pending"] = True

        async def later():
            await asyncio.sleep(0.26)
            if mascot_state.get("pending"):
                mascot_state["pending"] = False
                mascot_talk()

        page.run_task(later)

    def mascot_double():
        mascot_state["pending"] = False
        mascot_next()

    def mascot_all_names():'''
if anchor in s:
    s = s.replace(anchor, addon, 1)

s = s.replace('"last_nudge": time.time(), "sleeping": False, "drag": None}',
              '"last_nudge": time.time(), "sleeping": False, "drag": None,\n'
              '                    "pending": False}')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("debounce ok")
