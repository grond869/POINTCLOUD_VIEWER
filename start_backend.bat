@echo off
title BACKEND-8765
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%backend"
uvicorn nearest_api:app --host 0.0.0.0 --port 8765 --reload
pause
