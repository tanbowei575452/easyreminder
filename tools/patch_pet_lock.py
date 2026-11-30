# -*- coding: utf-8 -*-
"""桌宠单实例：用带 PID 的锁文件（互斥体在这个环境里不可靠）。"""
import io

P = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"
s = io.open(P, encoding="utf-8").read()

# 1) 去掉互斥体那段
old_mtx = '''    # 只允许一只桌宠：已经有实例就直接退出
    try:
        import ctypes
        ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\\\QingjiPetMutex")
        if ctypes.windll.kernel32.GetLastError() == 183:
            return
    except Exception:
        pass
'''
if old_mtx in s:
    s = s.replace(old_mtx, '''    # 只允许一只桌宠
    if already_running():
        return
''')

# 2) 锁文件逻辑
anchor = "def main():"
addon = '''LOCK_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "轻记桌宠.lock"


def _pid_alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if h:
            ctypes.windll.kernel32.CloseHandle(h)
            return True
    except Exception:
        pass
    return False


def already_running():
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        pid = int(info.get("pid", 0))
        if pid and pid != os.getpid() and _pid_alive(pid):
            return True
    except Exception:
        pass
    try:
        LOCK_PATH.write_text(json.dumps({"pid": os.getpid()}), encoding="utf-8")
    except Exception:
        pass
    return False


def release_lock():
    try:
        info = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        if int(info.get("pid", 0)) == os.getpid():
            LOCK_PATH.unlink()
    except Exception:
        pass


def main():'''
s = s.replace(anchor, addon, 1)

# 3) 退出时解锁
s = s.replace('''    def quit_app():
        save_state(st)
        root.destroy()''','''    def quit_app():
        save_state(st)
        release_lock()
        root.destroy()''')

io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("lock ok:", s.count("already_running"))
