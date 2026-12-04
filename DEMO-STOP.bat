@echo off
chcp 65001 >nul
setlocal
title Kaoyan English Agent - Stop Demo
echo Stopping processes listening on 8000 ^(backend^) and 5173 ^(frontend^) ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 8000,5173 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }"
echo Done. You may close the two service windows.
ping -n 3 127.0.0.1 >nul