@echo off
chcp 65001 >nul
setlocal EnableExtensions
title Kaoyan English Agent - Production Mode
cd /d "%~dp0"

echo ============================================================
echo   Fudazhilian - Kaoyan English Agent
echo   Production mode: one process serves API and web UI
echo ============================================================
echo.

if not exist "web\dist\index.html" (
  echo [ERROR] web\dist\index.html not found.
  echo Build the frontend first:
  echo   cd web
  echo   npm install
  echo   npm run build
  echo.
  pause
  exit /b 1
)

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo Access on this machine:
echo   http://127.0.0.1:8000
echo.
echo Access from phones on the same Wi-Fi:
"%PY%" -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('8.8.8.8',80));print('   http://'+s.getsockname()[0]+':8000')"
echo.
echo API docs: http://127.0.0.1:8000/docs
echo Press Ctrl+C to stop the server.
echo.

cd server
"%PY%" -m uvicorn app:app --host 0.0.0.0 --port 8000