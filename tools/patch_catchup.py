# -*- coding: utf-8 -*-
"""漏提醒聚合补发 + 过期过滤：过期太久的不再打扰，只进「逾期」展示。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

old = '''            if ra <= now and (now - ra).total_seconds() > 120:
                out.append((it, ra))
        out.sort(key=lambda x: x[1])
        return out'''
new = '''            late = (now - ra).total_seconds()
            if 120 < late <= 72 * 3600:
                # 过期超过 72 小时的不再补弹，避免一开机被积压刷屏
                out.append((it, ra))
        out.sort(key=lambda x: x[1])
        return out

    def catchup_summary(missed):
        """把漏掉的提醒拼成一句话，代替逐个弹窗。"""
        if len(missed) == 1:
            return f"「{missed[0][0].get('title', '')}」的提醒没赶上"
        return f"有 {len(missed)} 条提醒没赶上，点开轻记看看"'''
assert old in s
s = s.replace(old, new, 1)

old2 = '''                show_bubble(f"有 {len(missed)} 条提醒没赶上，点开轻记看看",
                            "补发", mascot_path(state.mascot), "catchup",
                            accent=UI["primary"])'''
new2 = '''                show_bubble(catchup_summary(missed), "补发",
                            mascot_path(state.mascot), "catchup",
                            accent=UI["primary"])'''
assert old2 in s
s = s.replace(old2, new2, 1)

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("catchup ok")
