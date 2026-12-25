@echo off
setlocal
chcp 65001 >nul
python -B -X utf8 "%~dp0scripts\windows.py" "%~1"
set "rc=%errorlevel%"
echo.
pause
exit /b %rc%
