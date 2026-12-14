@echo off
rem Xuat exe roi dang len GitHub Releases. Nho tang VERSION trong drdaily\__init__.py truoc.
cd /d "%~dp0"
echo Noi dung ban moi (ban_moi.md):
type ban_moi.md
echo.
for /f "tokens=1,2" %%a in ('.venv\Scripts\python.exe -c "import drdaily as d; print(d.VERSION, d.REPO)"') do (set VER=%%a& set REPO=%%b)
echo Se dang ban v%VER% len %REPO%.
choice /c YN /m "Tiep tuc"
if errorlevel 2 exit /b 1
call "%~dp0xuat_exe.bat" im || exit /b 1
gh release create v%VER% dist\CassellAssistant.exe --repo %REPO% --title "v%VER%" --notes-file ban_moi.md || (pause & exit /b 1)
echo Da dang v%VER%.
pause
