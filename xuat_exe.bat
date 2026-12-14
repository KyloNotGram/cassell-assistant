@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Hay mo run.bat mot lan truoc. & pause & exit /b 1)
.venv\Scripts\python.exe -m pip install --quiet --no-cache-dir "pyinstaller>=6.10" || (pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean CassellAssistant.spec || (pause & exit /b 1)
start "" /wait dist\CassellAssistant.exe thu
if errorlevel 1 (echo Ban exe vua tao khong mo duoc. & pause & exit /b 1)
echo Xong: dist\CassellAssistant.exe
if not "%~1"=="im" pause
