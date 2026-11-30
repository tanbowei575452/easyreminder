# -*- coding: utf-8 -*-
"""把 main.py 里的提醒段落换成「只弹浮窗」的版本（去掉窗口内遮罩卡片）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

start = s.index("    # ---------------- 到点提醒（遮罩 + 卡片 + 提示音） ----------------")
endmark = "    page.run_task(_reminder_loop)"
end = s.index(endmark) + len(endmark)

NEW = '''    # ---------------- 到点提醒：只弹屏幕角落的浮窗 ----------------
    import queue as _queue
    bubble_q = _queue.Queue()
    bubble_state = {"open": False, "until": 0.0}

    def bubble_busy():
        if not bubble_state["open"]:
            return False
        if time.time() > bubble_state["until"]:
            bubble_state["open"] = False
            return False
        return True

    async def _bubble_loop():
        """浮窗里的「完成 / 稍后 / 知道了」通过队列回到主线程处理。"""
        while True:
            await asyncio.sleep(0.6)
            try:
                while True:
                    msg = bubble_q.get_nowait()
                    if not isinstance(msg, dict):
                        continue
                    bubble_state["open"] = False
                    act = msg.get("action")
                    if msg.get("id") == "catchup":
                        missed = missed_reminders()
                        if act == "snooze" and missed:
                            snooze_all(missed)
                        elif missed:
                            dismiss_catchup(missed)
                        continue
                    item = None
                    for it in state.items:
                        if it.get("id") == msg.get("id"):
                            item = it
                            break
                    if item is None:
                        continue
                    if act == "done":
                        remind_done(item)
                    elif act == "snooze":
                        remind_snooze(item)
            except _queue.Empty:
                pass
            except Exception as e:
                print(f"浮窗回调出错: {e}")

    page.run_task(_bubble_loop)

    def fire_reminder(item, when):
        bubble_state["open"] = True
        bubble_state["until"] = time.time() + 65
        show_bubble(item.get("title", ""), when, state.mascot,
                    item.get("id", ""), bubble_q)
        play_chime()
        if state.sys_toast and system_toast_allowed():
            system_toast("轻记 · 该做这件事啦", f"{item.get('title', '')}（{when}）")
        flash_taskbar()

    def remind_done(item):
        item["done"] = True
        item["doneAt"] = int(time.time() * 1000)
        state.save()
        render_panel()

    def remind_snooze(item):
        nxt = datetime.now() + timedelta(minutes=10)
        item["remindAt"] = nxt.strftime("%Y-%m-%d %H:%M")
        item["firedAt"] = ""
        state.save()
        render_panel()

    def _due_now(it, now):
        """该提醒了吗？返回 (是否, 展示文案, 去重键)。"""
        fired = str(it.get("firedAt") or "")
        t = it.get("type")
        if t in ("habit", "course"):
            hm = (it.get("reminderTime") or "").strip()
            if not hm:
                return False, "", ""
            try:
                hh, mm = [int(x) for x in hm.split(":")[:2]]
            except Exception:
                return False, "", ""
            if not (0 <= hh < 24 and 0 <= mm < 60):
                return False, "", ""
            if t == "course":
                wds = [int(x) for x in (it.get("weekdays") or []) if str(x).isdigit()]
                if wds and now.isoweekday() not in wds:
                    return False, "", ""
            target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            delta = (now - target).total_seconds()
            key = now.strftime("%Y-%m-%d") + " " + hm
            if 0 <= delta < 90 and fired != key:
                return True, (f"每天 {hm}" if t == "habit" else f"{hm} 上课"), key
            return False, "", ""

        ra = parse_remind(it.get("remindAt"))
        if not ra:
            return False, "", ""
        delta = (now - ra).total_seconds()
        key = ra.strftime("%Y-%m-%d %H:%M")
        if 0 <= delta < 120 and fired != key:
            return True, ra.strftime("%m-%d %H:%M"), key
        return False, "", ""

    def check_reminders():
        if bubble_busy():
            return
        now = datetime.now()
        for it in state.items:
            if it.get("done"):
                continue
            due, when, key = _due_now(it, now)
            if due:
                it["firedAt"] = key
                state.save()
                fire_reminder(it, when)
                return

    # ---- 错过补发：程序没开着的时候到点的提醒，启动后用浮窗提一次 ----
    def missed_reminders(now=None):
        now = now or datetime.now()
        out = []
        for it in state.items:
            if it.get("done"):
                continue
            ra = parse_remind(it.get("remindAt"))
            if not ra:
                continue
            key = ra.strftime("%Y-%m-%d %H:%M")
            if str(it.get("firedAt") or "") == key:
                continue
            if ra <= now and (now - ra).total_seconds() > 120:
                out.append((it, ra))
        out.sort(key=lambda x: x[1])
        return out

    def dismiss_catchup(missed):
        for it, ra in missed:
            it["firedAt"] = ra.strftime("%Y-%m-%d %H:%M")
        state.save()
        render_panel()

    def snooze_all(missed):
        nxt = datetime.now() + timedelta(minutes=10)
        for it, ra in missed:
            it["remindAt"] = nxt.strftime("%Y-%m-%d %H:%M")
            it["firedAt"] = ""
        state.save()
        render_panel()

    async def _catch_up():
        await asyncio.sleep(6)
        try:
            missed = missed_reminders()
            if missed and not bubble_busy():
                bubble_state["open"] = True
                bubble_state["until"] = time.time() + 65
                show_bubble(f"有 {len(missed)} 条提醒没赶上，点开轻记看看",
                            "补发", state.mascot, "catchup", bubble_q)
                play_chime(1)
                flash_taskbar()
        except Exception as e:
            print(f"补发提醒出错: {e}")

    page.run_task(_catch_up)

    async def _reminder_loop():
        await asyncio.sleep(4)
        while True:
            try:
                check_reminders()
            except Exception as e:
                print(f"提醒检查出错: {e}")
            await asyncio.sleep(15)

    page.run_task(_reminder_loop)'''

s = s[:start] + NEW + s[end:]
s = s.replace("root_stack = ft.Stack([col, toast_host, remind_host], width=WIN_W, height=WIN_H)",
              "root_stack = ft.Stack([col, toast_host], width=WIN_W, height=WIN_H)")
s = s.replace("        remind_host.width, remind_host.height = WIN_W, WIN_H\n", "")
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("rewritten; remind_host left:", s.count("remind_host"))
