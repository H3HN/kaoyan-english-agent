@echo off
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion
title Kaoyan English Agent - One-click Demo
cd /d "%~dp0"

echo ============================================================
echo   Fudazhilian - Kaoyan English Agent
echo   One-click demo  (backend 8000 / frontend 5173)
echo ============================================================
echo.

set "PY=%~dp0.venv\Scripts\python.exe"

echo [1/6] Checking environment ...
where python >nul 2>nul
if errorlevel 1 (
  echo   [ERROR] Python not found. Install Python 3.11 or 3.12.
  echo   Download: https://www.python.org/downloads/
  echo   Remember to check "Add python.exe to PATH".
  goto :fail
)
if not "%DEMO_BACKEND_ONLY%"=="1" (
  where node >nul 2>nul
  if errorlevel 1 (
    echo   [ERROR] Node.js not found. The frontend needs Node 20 or newer.
    echo   Download: https://nodejs.org/en  ^(choose LTS^)
    echo   Or run in PowerShell: winget install OpenJS.NodeJS.LTS
    echo   Install it, close this window, then run DEMO-START.bat again.
    echo   Backend-only demo: set DEMO_BACKEND_ONLY=1 and run this script again.
    goto :fail
  )
)
if "%DEMO_BACKEND_ONLY%"=="1" (
  echo       Python is ready.  ^(backend-only mode^)
) else (
  echo       Python and Node.js are ready.
)

echo [2/6] Preparing Python virtual environment ...
if not exist "%PY%" (
  python -m venv .venv
  if errorlevel 1 goto :fail
  echo       .venv created.
) else (
  echo       .venv exists.
)

echo [3/6] Checking backend dependencies ...
"%PY%" -c "import fastapi,uvicorn,pydantic,openai,dotenv,pypdf,httpx" >nul 2>nul
if errorlevel 1 (
  echo       First run: installing backend dependencies ^(internet required^) ...
  "%PY%" -m pip install --upgrade pip >nul 2>nul
  "%PY%" -m pip install -r server\requirements.txt
  if errorlevel 1 (
    echo       Default index failed, retrying with Tsinghua mirror ...
    "%PY%" -m pip install -r server\requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
    if errorlevel 1 goto :fail
  )
) else (
  echo       Dependencies already installed.
)

echo [4/6] Checking config and demo data ...
if not exist "server\.env" (
  copy /y "server\.env.example" "server\.env" >nul
  echo       server\.env created.
) else (
  echo       server\.env exists, kept as is.
)
findstr /b /c:"LLM_API_KEY=" "server\.env" | findstr /r /c:"LLM_API_KEY=..*" >nul
if errorlevel 1 (
  echo       [NOTE] LLM_API_KEY is empty: AI explanation is degraded, the rest works.
  echo       To enable AI: open server\.env in Notepad and fill line 6: LLM_API_KEY=your-key
)
if not exist "server\data\app.db" (
  echo       Restoring demo database ^(72 passages / 1362 sentences / 360 questions^) ...
  "%PY%" server\scripts\setup_team.py
  if errorlevel 1 goto :fail
) else (
  echo       Demo database exists.
)

echo [5/6] Starting backend: http://127.0.0.1:8000 ...
"%PY%" -c "import socket,sys;s=socket.socket();s.settimeout(0.5);sys.exit(0 if s.connect_ex(('127.0.0.1',8000))==0 else 1)" >nul 2>nul
if not errorlevel 1 (
  echo       [ERROR] Port 8000 is already in use. Last run may still be alive.
  echo       Run DEMO-STOP.bat first, then run this script again.
  goto :fail
)
start "kaoyan-backend" /D "%~dp0server" cmd /k "..\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000"
call :wait "http://127.0.0.1:8000/api/health" "Backend"
if errorlevel 1 goto :fail

if "%DEMO_BACKEND_ONLY%"=="1" (
  echo [6/6] Backend-only mode: frontend skipped.
  echo.
  echo ============================================================
  echo   Backend is up.
  echo   API docs:   http://127.0.0.1:8000/docs
  echo   Admin token: dev-admin
  echo   Closing this window does NOT stop the backend.
  echo   To stop: run DEMO-STOP.bat
  echo ============================================================
  start "" "http://127.0.0.1:8000/docs"
  pause
  exit /b 0
)

echo [6/6] Starting frontend: http://localhost:5173 ...
if not exist "web\node_modules" (
  echo       First run: installing frontend dependencies ^(internet, 1-3 minutes^) ...
  pushd web
  call npm install --no-audit --no-fund
  set "NPM_RC=!ERRORLEVEL!"
  if not "!NPM_RC!"=="0" (
    echo       Default registry failed, retrying with npmmirror ...
    call npm install --no-audit --no-fund --registry=https://registry.npmmirror.com
    set "NPM_RC=!ERRORLEVEL!"
  )
  popd
  if not "!NPM_RC!"=="0" (
    echo   [ERROR] Frontend dependencies failed to install. Check the network.
    goto :fail
  )
)
start "kaoyan-web" /D "%~dp0web" cmd /k "npm run dev"
call :wait "http://localhost:5173" "Frontend"
if errorlevel 1 goto :fail

echo.
echo ============================================================
echo   STARTUP COMPLETE
echo   Workspace:  http://localhost:5173
echo   API docs:   http://127.0.0.1:8000/docs
echo   Admin token: dev-admin
echo   Stop with:  DEMO-STOP.bat
echo ============================================================
start "" "http://localhost:5173"
echo.
echo Note: the other two black windows are backend and frontend. Keep them open.
pause
exit /b 0

:wait
set "URL=%~1"
set "NAME=%~2"
set /a _tries=0
:wait_loop
"%PY%" -c "import urllib.request;urllib.request.urlopen(r'%URL%',timeout=2)" >nul 2>nul
if not errorlevel 1 (
  echo       %NAME% is ready.
  exit /b 0
)
set /a _tries+=1
if !_tries! GEQ 60 (
  echo       [ERROR] %NAME% did not start in time. Check its window for errors.
  exit /b 1
)
ping -n 2 127.0.0.1 >nul
goto :wait_loop

:fail
echo.
echo ------------------------------------------------------------
echo   Startup did not finish. Fix the message above and run again.
echo ------------------------------------------------------------
pause
exit /b 1