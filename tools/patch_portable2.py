# -*- coding: utf-8 -*-
import io

P = r"C:\Users\SCEACE\Easyreminder\src\main.py"
s = io.open(P, encoding="utf-8").read()

old = '''    candidates.append(Path(tempfile.gettempdir()) / "qingji_data")

    for d in candidates:'''
new = '''    candidates.append(Path(tempfile.gettempdir()) / "qingji_data")

    # 便携优先：程序目录里的 .qingji_data 能用就用它，整个文件夹拷走数据跟着走
    portable = Path(os.path.abspath(".")) / ".qingji_data"
    if _probe_writable(portable):
        print(f"[轻记] 数据目录（便携）: {portable}")
        return portable

    for d in candidates:'''
assert old in s
s = s.replace(old, new, 1)
io.open(P, "w", encoding="utf-8", newline="\n").write(s)
print("portable dir ok")
