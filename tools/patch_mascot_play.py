# -*- coding: utf-8 -*-
"""把吉祥物气泡挂进 body，并给「完成事项」加上吉祥物反应。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

# 1) body 里加 speech_host
old = """            build_dock(),
            make_mascot(),
        ], width=BODY_W, height=BODY_H)"""
new = """            build_dock(),
            make_mascot(),
            speech_host,
        ], width=BODY_W, height=BODY_H)"""
if old in s:
    s = s.replace(old, new)

# 2) 面板重排时同步气泡位置
old2 = """        if m is not None:
            m.left, m.top = WIN_W - 84, BODY_H - 102"""
new2 = """        if m is not None:
            m.left, m.top = WIN_W - 84, BODY_H - 102
        try:
            speech_host.left = WIN_W - 84 - 150
            speech_host.top = BODY_H - 96
        except Exception:
            pass"""
if old2 in s:
    s = s.replace(old2, new2)

# 3) 勾选完成时吉祥物开心一下
old3 = """            state.save()
            render_panel()
            show_toast("完成啦" if it["done"] else "已改回未完成")"""
new3 = """            state.save()
            render_panel()
            if it["done"]:
                mascot_react("happy", 1.8, "又搞定一件，真棒")
            else:
                show_toast("已改回未完成")"""
if old3 in s:
    s = s.replace(old3, new3)

# 4) 提醒里点完成也开心一下
old4 = """        state.save()
        render_panel()

    def remind_snooze(item):"""
new4 = """        state.save()
        render_panel()
        mascot_react("happy", 1.6, "这件事搞定啦")

    def remind_snooze(item):"""
if old4 in s:
    s = s.replace(old4, new4)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("patched; speech_host:", s.count("speech_host"), "| mascot_react:", s.count("mascot_react"))
