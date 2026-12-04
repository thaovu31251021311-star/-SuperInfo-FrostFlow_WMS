@echo off
title FrostFlow WMS Server
cd /d "%~dp0"
echo ============================================
echo   FrostFlow WMS - Dang khoi dong server...
echo   Mo trinh duyet: http://127.0.0.1:8000
echo   Nhan Ctrl + C hoac dong cua so de tat
echo ============================================
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" app.py
) else (
    python app.py
)
if errorlevel 1 echo Khong khoi dong duoc. Hay cai dependencies theo README.md.
pause
