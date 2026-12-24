@echo off
setlocal
cd /d "%~dp0"
title JARVIS Local
if not exist ".venv\Scripts\python.exe" (
    echo Once KURULUM.bat dosyasini calistirin.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 (
    echo JARVIS baslatilamadi. Yukaridaki hata mesajini kontrol edin.
    pause
    exit /b 1
)
