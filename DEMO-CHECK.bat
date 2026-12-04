@echo off
chcp 65001 >nul
setlocal
title Kaoyan English Agent - Demo Check
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] .venv not found.
  echo Run DEMO-START.bat once first, wait for "STARTUP COMPLETE", then run this check.
  echo If Node.js is missing, run: set DEMO_BACKEND_ONLY=1 then DEMO-START.bat
  pause
  exit /b 1
)

".venv\Scripts\python.exe" server\scripts\demo_selfcheck.py --run-tests
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo Check finished: READY for the demo.
) else (
  echo Check found blocking problems. Fix them and run again.
)
pause
exit /b %RC%