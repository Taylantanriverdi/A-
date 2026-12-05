@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Toprak Bilim Kasifi

echo ============================================================
echo   TOPRAK BILIM KASIFI - baslatiliyor...
echo ============================================================

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo.
  echo [HATA] Python bulunamadi. Lutfen once Python 3.10 veya uzerini kurun:
  echo        https://www.python.org/downloads/
  echo        Kurulum ekraninda "Add python.exe to PATH" kutusunu isaretleyin.
  start "" "https://www.python.org/downloads/"
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/2] Ilk kurulum: ortam hazirlaniyor ^(bir kez yapilir, internet gerekir^)...
  %PY% -m venv .venv
  if errorlevel 1 ( echo [HATA] Ortam olusturulamadi. & pause & exit /b 1 )
)

".venv\Scripts\python.exe" -c "import flask" >nul 2>nul
if errorlevel 1 (
  echo [2/2] Gerekli paket kuruluyor ^(Flask^)...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 ( echo [HATA] Paket kurulamadi. Internet baglantinizi kontrol edin. & pause & exit /b 1 )
)

echo.
echo Tarayici birkac saniye icinde acilacak. Bu pencereyi KAPATMAYIN.
echo iPad icin: asagida yazan "iPad / telefon" adresini Safari'de acin.
echo.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8765"
".venv\Scripts\python.exe" app.py
echo.
echo Uygulama kapandi.
pause
