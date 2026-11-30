# -*- coding: utf-8 -*-
"""给桌宠接上 DeepSeek：右键 → 问问它 / 设 API Key。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

# ---------- 1) 网络与提示词 ----------
anchor = "def render_menu("
addon = '''DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


def _today_brief(limit=5):
    items, total, raw = load_items()
    titles = [str(x.get("title", ""))[:12] for x in items[:limit]]
    done = total - len(items)
    head = f"总共 {total} 件，已完成 {done} 件，还剩 {len(items)} 件未完成。"
    if titles:
        head += "未完成的：" + "、".join(titles) + "。"
    return head


def ask_deepseek(key, question, model="deepseek-chat"):
    """调 DeepSeek 官方接口；返回 (回答, 错误)。"""
    import urllib.request
    import urllib.error
    payload = {
        "model": model,
        "messages": [
            {"role": "system",
             "content": "你是「轻记」桌面上的小宠物，名字叫小轻。"
                        "说话短、口语、温柔，最多三句，不用 Markdown。"
                        "用户问待办相关时，参考下面这份今天的清单："
                        + _today_brief()},
            {"role": "user", "content": question},
        ],
        "temperature": 0.7,
        "max_tokens": 260,
        "stream": False,
    }
    req = urllib.request.Request(
        DEEPSEEK_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = data["choices"][0]["message"]["content"].strip()
        return msg, None
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "ignore")
        except Exception:
            body = ""
        if e.code == 401:
            return None, "API Key 不对，右键 → 设置 API Key 改一下"
        if e.code == 402:
            return None, "DeepSeek 账户余额不够啦"
        if e.code == 429:
            return None, "问得太快，等一下下"
        return None, f"接口返回 {e.code}：{body[:80]}"
    except Exception as e:
        return None, f"连不上：{str(e)[:60]}"


def render_menu('''
s = s.replace(anchor, addon, 1)

# ---------- 2) 聊天窗口 ----------
anchor2 = "    def open_main():"
chat = '''    # ---------------- 问问小轻（DeepSeek） ----------------
    chat = {"win": None}

    def ask_key():
        from tkinter import simpledialog
        k = simpledialog.askstring(
            "DeepSeek API Key", "粘贴你的 DeepSeek API Key（sk- 开头）：",
            parent=root, show="*")
        if k:
            st["ai_key"] = k.strip()
            save_state(st)
            redraw("记住钥匙了")

    def chat_show():
        if chat["win"] is not None:
            try:
                chat["win"].focus_force()
            except Exception:
                pass
            return
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg="#FFFFFF")
        w, h = 300, 236
        px = max(8, min(root.winfo_x() - (w - W) // 2, sw - w - 8))
        py = max(8, root.winfo_y() - h - 6)
        win.geometry(f"{w}x{h}+{px}+{py}")

        head = tk.Frame(win, bg="#FFFFFF")
        head.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(head, text="问问小轻", font=("Microsoft YaHei UI", 10, "bold"),
                 fg="#26332D", bg="#FFFFFF").pack(side="left")
        tk.Label(head, text="DeepSeek", font=("Microsoft YaHei UI", 8),
                 fg="#A6B4AE", bg="#FFFFFF").pack(side="right")

        box = tk.Text(win, height=6, wrap="word", bd=0, bg="#F8FBF9",
                      fg="#26332D", font=("Microsoft YaHei UI", 9),
                      padx=8, pady=6, highlightthickness=1,
                      highlightbackground="#E8EFEB")
        box.pack(fill="both", expand=True, padx=12)
        box.insert("end", "有什么想问的？比如“我今天还剩什么”\\n")
        box.configure(state="disabled")

        row = tk.Frame(win, bg="#FFFFFF")
        row.pack(fill="x", padx=12, pady=8)
        entry = tk.Entry(row, font=("Microsoft YaHei UI", 9), bd=0,
                         bg="#F2F6F4", highlightthickness=1,
                         highlightbackground="#E8EFEB")
        entry.pack(side="left", fill="x", expand=True, ipady=4)

        def say(text):
            box.configure(state="normal")
            box.insert("end", "\\n" + text + "\\n")
            box.see("end")
            box.configure(state="disabled")

        def send(_e=None):
            q = entry.get().strip()
            if not q:
                return
            key = st.get("ai_key") or ""
            if not key:
                say("还没有 API Key，右键桌宠 → 设置 API Key")
                ask_key()
                return
            entry.delete(0, "end")
            say("我：" + q)
            say("…")

            def work():
                ans, err = ask_deepseek(key, q)
                root.after(0, lambda: say("小轻：" + (ans if ans else str(err))))

            import threading
            threading.Thread(target=work, daemon=True).start()

        entry.bind("<Return>", send)
        tk.Button(row, text="问", font=("Microsoft YaHei UI", 9), bg="#F3FBF6",
                  fg="#2F8F76", relief="flat", bd=0, padx=10, cursor="hand2",
                  command=send).pack(side="left", padx=(6, 0))
        win.bind("<Escape>", lambda e: (win.destroy(), chat.update(win=None)))
        chat["win"] = win
        entry.focus_set()

    def open_main():'''
if anchor2 in s:
    s = s.replace(anchor2, chat, 1)

# ---------- 3) 菜单加两项 ----------
s = s.replace('''        ("sep", "", None),
        ("item", "换一只", cycle),''','''        ("item", "问问小轻", chat_show),
        ("item", "设置 API Key", ask_key),
        ("sep", "", None),
        ("item", "换一只", cycle),''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("ai ok:", s.count("ask_deepseek"), s.count("chat_show"))
