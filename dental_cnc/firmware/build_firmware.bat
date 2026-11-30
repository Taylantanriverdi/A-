@echo off
REM ==========================================================================
REM  Dental 5X - grblHAL firmware derle ve NUCLEO-H743ZI2'ye yukle
REM  Cift tiklayin. Tum adimlar build_log.txt dosyasina yazilir.
REM ==========================================================================
setlocal
cd /d "%~dp0"
echo.
echo  Dental 5X grblHAL firmware derleniyor...
echo  (ilk calistirmada 10-20 dakika surebilir: Python, Git, PlatformIO kurulur)
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_firmware.ps1" %*
set RC=%ERRORLEVEL%
echo.
if "%RC%"=="0" (
  echo  TAMAM. Ayrintilar: build_log.txt
) else (
  echo  HATA ^(kod %RC%^). Lutfen build_log.txt dosyasinin son kismini gonderin.
)
echo.
pause
exit /b %RC%
