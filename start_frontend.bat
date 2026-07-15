@echo off
title FRONTEND-5174
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%frontend"
npm run dev
pause
