@echo off
title EduTrackAI - System Stopper
color 0c
echo ==========================================================
echo        Stopping EduTrackAI Services...
echo ==========================================================
echo.
echo [*] Terminating Backend (uvicorn) and Frontend processes...
taskkill /F /IM uvicorn.exe /T 2>nul
taskkill /F /IM node.exe /T 2>nul
echo [+] All EduTrackAI services stopped cleanly.
echo.
pause
