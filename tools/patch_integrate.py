# -*- coding: utf-8 -*-
"""整合：主界面爪印 → 起独立桌宠并关掉主窗口；桌宠单实例。"""
import io

MAIN = r"C:\Users\SCEACE\Easyreminder\src\main.py"
PET = r"C:\Users\SCEACE\Easyreminder\src\pet_app.py"

s = io.open(MAIN, encoding="utf-8").read()

# 1) 爪印改成「切到桌宠」：先拉起 pet_app，再关掉主窗口
anchor = '''    def enter_pet():'''
addon = '''    def push_to_pet(e=None):
        """把主界面让给桌宠：拉起独立桌宠，然后关掉这个窗口。"""
        ok = False
        try:
            import subprocess
            pyw = Path(sys.executable).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else Path(sys.executable))
            pet = str(Path(__file__).resolve().parent / "pet_app.py")
            subprocess.Popen([runner, pet], cwd=str(Path(__file__).resolve().parent.parent),
                             close_fds=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ok = True
        except Exception as e:
            print(f"启动桌宠失败: {e}")
        state.pet_mode = False
        state.save()
        if ok:
            try:
                page.window.close()
            except Exception:
                pass

    def enter_pet():'''
if anchor in s:
    s = s.replace(anchor, addon, 1)

# 2) 爪印绑定与提示
s = s.replace('strip_icon(ft.icons.PETS, "桌宠模式", lambda e: enter_pet()),',
              'strip_icon(ft.icons.PETS, "切到桌宠", lambda e: push_to_pet()),')

io.open(MAIN, "w", encoding="utf-8", newline="\n").write(s)
print("main patched:", s.count("push_to_pet"))

# 3) 桌宠单实例
p = io.open(PET, encoding="utf-8").read()
anchor2 = '''def main():
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
'''
addon2 = '''def main():
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

    # 只允许一只桌宠：已经有实例就直接退出
    try:
        import ctypes
        ctypes.windll.kernel32.CreateMutexW(None, False, "Global\\\\QingjiPetMutex")
        if ctypes.windll.kernel32.GetLastError() == 183:
            return
    except Exception:
        pass
'''
if anchor2 in p:
    p = p.replace(anchor2, addon2, 1)

io.open(PET, "w", encoding="utf-8", newline="\n").write(p)
print("pet patched:", p.count("QingjiPetMutex"))
