@echo off
cd /d %~dp0
if exist .venv\Scripts\pythonw.exe (
  start "" .venv\Scripts\pythonw.exe src\nailong_pet_main.py
) else (
  start "" pythonw src\nailong_pet_main.py
)
