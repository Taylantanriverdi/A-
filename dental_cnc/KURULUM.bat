@echo off
chcp 65001 >nul
title DentalMill Kurulum
echo DentalMill kuruluyor, lutfen bekleyin...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\kurulum.ps1" %*
if errorlevel 1 (
  echo.
  echo KURULUM HATASI. Ayrintilar: Masaustu\nucleo\kurulum_log.txt
  pause
  exit /b 1
)
echo.
echo Kurulum tamam. Masaustundeki DentalMill kisayolu ile baslatabilirsiniz.
start "" "%USERPROFILE%\Desktop\DentalMill.lnk"
pause
