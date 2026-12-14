@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Dang cai dat lan dau...
  py -3.13 -m venv .venv || py -3 -m venv .venv || (pause & exit /b 1)
  .venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt || (pause & exit /b 1)
)
start "" .venv\Scripts\pythonw.exe -m drdaily
