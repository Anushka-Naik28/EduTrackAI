@echo off
title EduTrackAI - System Launcher
color 0b
echo ==========================================================
echo        EduTrackAI - IoT ^& AI Student Monitoring System
echo ==========================================================
echo.
echo [*] Starting FastAPI Backend on http://0.0.0.0:8000 ...
start "EduTrackAI Backend" /min cmd /c "cd /d D:\EduTrackAI\Backend && D:\EduTrackAI\Backend\venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak > nul

echo [*] Starting Vite Frontend on http://localhost:5173 ...
start "EduTrackAI Frontend" /min cmd /c "cd /d D:\EduTrackAI\frontend && npm run dev"

timeout /t 3 /nobreak > nul

echo [*] Opening Dashboard in default web browser ...
start http://localhost:5173/

echo.
echo ==========================================================
echo  [+] EduTrackAI is now running!
echo  - Dashboard: http://localhost:5173/
echo  - API Docs:  http://localhost:8000/docs
echo.
echo  To stop all services cleanly, run stop_edutrack.bat
echo ==========================================================
echo.
pause
