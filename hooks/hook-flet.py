# 自定义flet hook：纯文件收集，不触发模块导入/字节码解析
import os

flet_path = os.path.dirname(__import__('flet').__file__)

# 手动收集flet及其子包的所有Python文件和二进制文件
from PyInstaller.utils.hooks import collect_data_files

# collect_data_files返回的是列表，不是三元组
datas = collect_data_files('flet', excludes=['__pycache__/*', '*.pyc', 'tests/*'])
datas += collect_data_files('flet_core', excludes=['__pycache__/*', '*.pyc'])
datas += collect_data_files('flet_runtime', excludes=['__pycache__/*', '*.pyc'])

hiddenimports = [
    'flet.app', 'flet.controls', 'flet.dotnet', 'flet.fastapi',
    'flet.flet_console', 'flet.http', 'flet.matplotlib',
    'flet.native', 'flet.pdf', 'flet.playwright',
    'flet_core', 'flet_runtime',
]
