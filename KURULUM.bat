@echo off
setlocal
cd /d "%~dp0"
title JARVIS v3.0.2 - Kurulum / Guncelleme
echo ===========================================
echo JARVIS LOCAL v3.0.2 - Kurulum / Guncelleme
echo Mevcut qwen3.5:4b-64k modeli tekrar indirilmez.
echo Mevcut Whisper, Piper, sohbet ve hafiza korunur.
echo Internet ilk kurulum ve yeni kutuphane icin gereklidir.
echo ===========================================
where python >nul 2>nul
if errorlevel 1 (
    echo Python bulunamadi. Python 3.12 veya 3.13 x64 kurun.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto fail
)
echo [1/3] Python kutuphaneleri kuruluyor...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo [2/3] Yerel sesi hazirliyorum...
".venv\Scripts\python.exe" prepare_models.py
if errorlevel 1 goto fail
echo [3/3] Testler ve mevcut Ollama modelleri...
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto fail
where ollama >nul 2>nul
if not errorlevel 1 (
    ollama list
) else (
    echo Ollama bulunamadi. Yerel model kullanmak icin Ollama kurulu olmali.
)
echo Kurulum tamamlandi. JARVIS baslatiliyor.
call CALISTIR.bat
exit /b %errorlevel%
:fail
echo.
echo Kurulum basarisiz oldu. Yukaridaki hata mesajini kontrol edin.
echo Kurulumu tekrar calistirmak mevcut Ollama modelini silmez.
pause
exit /b 1
