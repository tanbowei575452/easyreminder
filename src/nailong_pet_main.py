# -*- coding: utf-8 -*-
"""奶龙桌宠 · 独立运行入口

双击即可运行，无需安装主程序。
功能：完整奶龙桌宠交互体验

用法：
    python src/nailong_pet.py
    pythonw src/nailong_pet.py  # 无控制台窗口
"""
import sys
from pathlib import Path

# 确保能导入同目录下的模块
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from nailong_pet import main

if __name__ == "__main__":
    main()
