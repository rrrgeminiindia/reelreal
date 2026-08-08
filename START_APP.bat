@echo off
title Local AI Reel Maker Launcher
echo ===================================================
echo Starting Local AI Reel Maker (Backend + Frontend)
echo ===================================================
echo.

start "Reel Maker Backend" powershell -NoExit -ExecutionPolicy Bypass -Command "cd '%~dp0'; .\run_backend.ps1"
start "Reel Maker Frontend" powershell -NoExit -ExecutionPolicy Bypass -Command "cd '%~dp0'; .\run_frontend.ps1"

echo Both servers are launching in separate windows...
echo Waiting 8 seconds before opening the web browser...
timeout /t 8 /nobreak >nul

start http://localhost:5173
echo Done! If the browser opens with connection refused, wait a few seconds and refresh (F5).
pause
