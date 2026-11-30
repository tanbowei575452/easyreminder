# -*- coding: utf-8 -*-
"""可移植化 + 收尾：数据目录优先程序目录、桌宠/浮窗兼容打包 exe、启动脚本。"""
import io
from pathlib import Path

ROOT = Path(r"C:\Users\SCEACE\Easyreminder")
MAIN = ROOT / "src" / "main.py"
PET = ROOT / "src" / "pet_app.py"

s = io.open(MAIN, encoding="utf-8").read()

# 1) 数据目录：程序目录优先（可移植），其次 ~/.qingji
old = '''    candidates.append(Path(os.path.abspath(".")) / ".qingji_data")

    for d in candidates:'''
new = '''    candidates.append(Path(os.path.abspath(".")) / ".qingji_data")

    # 可移植优先：程序目录里的 .qingji_data 能用就用它，拷走整个文件夹也能带走数据
    portable = Path(os.path.abspath(".")) / ".qingji_data"
    if _probe_writable(portable):
        print(f"[轻记] 数据目录（便携）: {portable}")
        return portable

    for d in candidates:'''
if old in s:
    s = s.replace(old, new)

# 2) 兼容打包：没有 pythonw 时用自身 exe
s = s.replace('''            pyw = Path(sys.executable).with_name("pythonw.exe")
            runner = str(pyw if pyw.exists() else Path(sys.executable))
            pet = str(Path(__file__).resolve().parent / "pet_app.py")
            subprocess.Popen([runner, pet], cwd=str(Path(__file__).resolve().parent.parent),''',
'''            if getattr(sys, "frozen", False):
                cmd = [sys.executable, "--pet"]
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                runner = str(pyw if pyw.exists() else Path(sys.executable))
                cmd = [runner, str(Path(__file__).resolve().parent / "pet_app.py")]
            subprocess.Popen(cmd, cwd=str(Path(sys.executable if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent)),''')

io.open(MAIN, "w", encoding="utf-8", newline="\n").write(s)
print("main portable patched")

# 3) 启动脚本 + 依赖清单
(ROOT / "run.bat").write_text(
    "@echo off\r\n"
    "cd /d %~dp0\r\n"
    "if exist .venv\\Scripts\\pythonw.exe (\r\n"
    "  start \"\" .venv\\Scripts\\pythonw.exe src\\main.py\r\n"
    ") else (\r\n"
    "  start \"\" pythonw src\\main.py\r\n"
    ")\r\n",
    encoding="utf-8")

(ROOT / "run_pet.bat").write_text(
    "@echo off\r\n"
    "cd /d %~dp0\r\n"
    "if exist .venv\\Scripts\\pythonw.exe (\r\n"
    "  start \"\" .venv\\Scripts\\pythonw.exe src\\pet_app.py\r\n"
    ") else (\r\n"
    "  start \"\" pythonw src\\pet_app.py\r\n"
    ")\r\n",
    encoding="utf-8")

(ROOT / "requirements.txt").write_text(
    "flet==0.24.1\npillow>=10.0\n", encoding="utf-8")

print("launchers written")
