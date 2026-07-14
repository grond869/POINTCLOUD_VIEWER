@echo off
title BACKEND-8765
cd /d C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend
uvicorn nearest_api:app --host 0.0.0.0 --port 8765 --reload
pause
