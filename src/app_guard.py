# -*- coding: utf-8 -*-
"""轻记 · 应用名单管控（Win32 前台进程识别 + 违规判定 + 宽限拦截）。

设计要点：
- 纯逻辑优先，识别/判定函数无 Flet 依赖，可离屏单测。
- 名单里存「进程名小写」（不含 .exe），抓取当前窗口时自动规范化。
- 系统进程与轻记自身链路永远豁免（白名单语义：只管用户应用）。
- 真正的「禁用」走独立子进程 --guard：先弹 5 秒可取消的倒计时，
  未取消才结束目标进程；结束失败（如目标以管理员运行）写结果文件回报。
"""
import json
import os
import sys
import time
from pathlib import Path

# 系统进程 + 轻记自身：永不判定违规、永不被结束
SYSTEM_SAFE = {
    "explorer", "dwm", "svchost", "csrss", "winlogon", "lsass", "services",
    "smss", "wininit", "conhost", "fontdrvhost", "sihost", "ctfmon",
    "searchindexer", "searchhost", "startmenuexperiencehost", "shellinfrastructure",
    "applicationframehost", "textinputhost", "runtimebroker", "spoolsv",
    "audiodg", "taskhostw", "dllhost", "winlogon", "wmiprvse", "securityhealthservice",
    "轻记", "qingji", "python", "pythonw", "flet", "killfeed", "splash",
    "powershell", "cmd", "conhost", "reg", "git", "bash",
}


def normalize(name):
    """进程名规范化：去路径、去 .exe、转小写。空值返回空串。"""
    try:
        s = str(name or "").strip().replace("\\", "/")
        s = s.rsplit("/", 1)[-1]
        if s.lower().endswith(".exe"):
            s = s[:-4]
        return s.strip().lower()
    except Exception:
        return ""


def is_safe(name):
    """系统/自身进程返回 True（豁免）。"""
    return normalize(name) in SYSTEM_SAFE


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def foreground_info():
    """返回当前前台窗口 (pid, name, title)；失败返回 (0, '', '')。"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        k = ctypes.windll.kernel32
        # 64 位进程句柄必须声明 restype，否则默认 c_int 会截断句柄，
        # 导致前台应用识别偶发失效。
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return 0, "", ""
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        process_id = int(pid.value)
        # 进程名
        name = ""
        h = k.OpenProcess(0x1000, False, process_id)  # QUERY_LIMITED_INFORMATION
        if h:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
                if ok:
                    name = normalize(Path(buf.value).name)
            finally:
                k.CloseHandle(h)
        # 窗口标题
        title = ""
        try:
            length = u.GetWindowTextLengthW(hwnd)
            if length > 0:
                tbuf = ctypes.create_unicode_buffer(length + 1)
                u.GetWindowTextW(hwnd, tbuf, length + 1)
                title = tbuf.value
        except Exception:
            pass
        return process_id, name, title
    except Exception:
        return 0, "", ""


def is_violation(name, whitelist, blacklist, use_whitelist, use_blacklist):
    """判定某个进程是否违规。

    - use_blacklist：命中黑名单即违规（约束的强制禁用、专注都生效）。
    - use_whitelist：白名单非空且不在其中即违规（专注用）。
    - 系统/自身进程永远豁免。
    """
    n = normalize(name)
    if not n or is_safe(n):
        return False
    black = {normalize(x) for x in (blacklist or []) if normalize(x)}
    white = {normalize(x) for x in (whitelist or []) if normalize(x)}
    if use_blacklist and n in black:
        return True
    if use_whitelist and white and n not in white:
        return True
    return False


def terminate_pid(pid, name=""):
    """结束进程，返回 (ok, msg)。系统/自身进程拒绝结束。"""
    n = normalize(name)
    if n and is_safe(n):
        return False, "系统进程不可结束"
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x0001, False, int(pid))  # PROCESS_TERMINATE
        if not h:
            return False, "无权限结束该进程（需要管理员权限）"
        try:
            ok = bool(k.TerminateProcess(h, 0))
        finally:
            k.CloseHandle(h)
        return (ok, "已结束" if ok else "结束进程失败")
    except Exception as e:
        return False, f"结束失败：{str(e)[:60]}"


def guard_queue_dir():
    try:
        d = Path(_app_dir()) / ".qingji_data" / "guard"
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        return None


def _app_dir():
    """与 main.py 一致的应用目录（打包版取 exe 所在目录）。"""
    try:
        if getattr(sys, "frozen", False):
            return Path(sys.executable).resolve().parent
    except Exception:
        pass
    return Path(__file__).resolve().parent.parent


def result_path(token):
    d = guard_queue_dir()
    if d is None:
        return None
    return d / f"r_{token}.json"


def write_result(token, payload):
    try:
        p = result_path(token)
        if p:
            p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            return True
    except Exception:
        pass
    return False


def read_result(token, consume=True):
    try:
        p = result_path(token)
        if not p or not p.exists():
            return None
        data = json.loads(p.read_text(encoding="utf-8"))
        if consume:
            p.unlink()
        return data
    except Exception:
        return None


# -------------------- 独立宽限窗子进程 --------------------

def run_guard(payload_json):
    """--guard 入口：5 秒倒计时，可点取消；未取消则结束目标进程。

    payload: {"pid":int,"name":str,"seconds":5,"token":str}
    结果写入 guard 目录，主程序读 result_path(token)。
    """
    try:
        cfg = json.loads(payload_json or "{}")
    except Exception:
        cfg = {}
    pid = int(cfg.get("pid", 0) or 0)
    name = normalize(cfg.get("name", ""))
    seconds = max(2, min(30, int(cfg.get("seconds", 5) or 5)))
    token = str(cfg.get("token", "") or str(int(time.time() * 1000)))
    state = {"cancelled": False, "done": False}

    import tkinter as tk

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    W, H = 320, 116
    try:
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.geometry(f"{W}x{H}+{(sw-W)//2}+{int(sh*0.72)}")
    except Exception:
        pass

    canvas = tk.Canvas(root, width=W, height=H, bg="#FFFFFF", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    def round_rect(x0, y0, x1, y1, r, fill):
        pts = [x0+r, y0, x1-r, y0, x1, y0, x1, y0+r, x1, y1-r,
               x1, y1, x1-r, y1, x0+r, y1, x0, y1, x0, y1-r, x0, y0+r, x0, y0]
        return canvas.create_polygon(pts, smooth=True, fill=fill, outline=fill)

    round_rect(6, 6, W-6, H-6, 12, "#FFFFFF")
    canvas.create_text(W//2, 30, text=f"检测到 {name or '违规应用'}",
                       font=("Microsoft YaHei UI", 11, "bold"), fill="#2B2B2B")
    countdown = canvas.create_text(W//2, 54, text=f"{seconds} 秒后关闭 · 点取消保留",
                                   font=("Microsoft YaHei UI", 9), fill="#8A8A8A")

    def cancel(_e=None):
        state["cancelled"] = True
        state["done"] = True
        write_result(token, {"token": token, "pid": pid, "name": name,
                             "action": "cancelled", "at": int(time.time())})
        try:
            root.destroy()
        except Exception:
            pass

    cx0, cy0, cx1, cy1 = W//2-52, 72, W//2+52, 104
    round_rect(cx0, cy0, cx1, cy1, 14, "#F2F5F3")
    canvas.create_text(W//2, (cy0+cy1)//2, text="取 消",
                       font=("Microsoft YaHei UI", 10, "bold"), fill="#2B2B2B")
    # 精确定位取消热区：直接给矩形和文字绑定点击
    for item in canvas.find_withtag("all"):
        coords = canvas.coords(item)
        if len(coords) >= 4 and abs(coords[0]-cx0) < 2 and abs(coords[1]-cy0) < 2:
            canvas.tag_bind(item, "<Button-1>", cancel)
        if isinstance(canvas.itemcget(item, "text"), str) and canvas.itemcget(item, "text") == "取 消":
            canvas.tag_bind(item, "<Button-1>", cancel)
    canvas.bind("<Button-1>", lambda e: cancel() if cy0 <= e.y <= cy1 and cx0 <= e.x <= cx1 else None)

    end_at = time.time() + seconds

    def tick():
        if state["done"]:
            return
        left = max(0, int(end_at - time.time() + 0.999))
        try:
            canvas.itemconfig(countdown, text=f"{left} 秒后关闭 · 点取消保留")
        except Exception:
            pass
        if time.time() >= end_at:
            state["done"] = True
            ok, msg = terminate_pid(pid, name)
            write_result(token, {"token": token, "pid": pid, "name": name,
                                 "action": "closed" if ok else "failed",
                                 "msg": msg, "at": int(time.time())})
            try:
                root.destroy()
            except Exception:
                pass
            return
        root.after(200, tick)

    root.after(200, tick)
    try:
        root.mainloop()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(run_guard(sys.argv[1] if len(sys.argv) > 1 else "{}"))
