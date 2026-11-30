# -*- coding: utf-8 -*-
"""模拟系统临时目录不可用的极端情况，验证程序不会崩在导入阶段。"""
import os
import subprocess
import sys
import tempfile

PROBE = r'''
import tempfile, os

# 强制让 gettempdir 抛异常，模拟用户机器上的情况
def boom(*a, **k):
    raise FileNotFoundError(2, "No usable temporary directory found")

tempfile.gettempdir = boom

import sys
sys.path.insert(0, r"C:\Users\SCEACE\Easyreminder\src")
try:
    import main
    print("IMPORT OK")
    print("DATA_DIR =", main.DATA_DIR)
    print("APP =", main._get_app())
    print("RESULT: PASS")
except SystemExit:
    print("RESULT: FAIL (SystemExit)")
except BaseException:
    import traceback
    traceback.print_exc()
    print("RESULT: FAIL")
'''

p = subprocess.run(
    [r"C:\Users\SCEACE\Easyreminder\.venv\Scripts\python.exe", "-c", PROBE],
    capture_output=True, text=True, encoding="utf-8", errors="replace",
    cwd=r"C:\Users\SCEACE\Easyreminder",
    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
)
print(p.stdout)
if p.stderr:
    print("STDERR:", p.stderr[-2000:])
