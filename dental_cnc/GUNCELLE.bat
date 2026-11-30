@echo off
REM ==========================================================================
REM  DentalMill - tek tikla guncelle
REM  1. GitHub'dan en son surumu indirir (dal: claude/serene-cerf-3uksza)
REM  2. Masaustu\nucleo klasorune kurar (machine.json KORUNUR)
REM  3. Testleri calistirir
REM  4. Isterseniz firmware'i derler (kart takiliysa yukler)
REM  Bu dosyayi masaustune kopyalayip istediginiz zaman cift tiklayin.
REM ==========================================================================
setlocal EnableExtensions
title DentalMill Guncelle

REM Kendini TEMP'e kopyalayip oradan calistir (kurulum bu dosyanin ustune
REM yazabilir; calisan .bat degisirse cmd karisir).
set "TMPDIR=%TEMP%\dentalmill_guncelle"
if /i not "%~dp0"=="%TMPDIR%\" (
  if not exist "%TMPDIR%" mkdir "%TMPDIR%"
  copy /y "%~f0" "%TMPDIR%\GUNCELLE.bat" >nul
  "%TMPDIR%\GUNCELLE.bat" %*
  exit /b %ERRORLEVEL%
)

set "DAL=claude/serene-cerf-3uksza"
set "ZIPURL=https://codeload.github.com/taylantanriverdi/a-/zip/refs/heads/%DAL%"
for /f "usebackq delims=" %%D in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')"`) do set "DESK=%%D"
set "HEDEF=%DESK%\nucleo"

echo.
echo  ==== DentalMill guncelleniyor ====
echo  Hedef: %HEDEF%
echo.

REM ------------------------------------------------------------ 1. indir
echo [1/4] En son surum indiriliyor...
if exist "%TMPDIR%\src" rmdir /s /q "%TMPDIR%\src"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';" ^
  "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12;" ^
  "Invoke-WebRequest -UseBasicParsing '%ZIPURL%' -OutFile '%TMPDIR%\src.zip';" ^
  "Expand-Archive -Force '%TMPDIR%\src.zip' '%TMPDIR%\src'"
if errorlevel 1 (
  echo  HATA: indirme basarisiz. Internet baglantisini kontrol edin.
  pause
  exit /b 1
)
set "KAYNAK="
for /d %%K in ("%TMPDIR%\src\*") do if exist "%%K\dental_cnc\windows\kurulum.ps1" set "KAYNAK=%%K\dental_cnc"
if not defined KAYNAK (
  echo  HATA: indirilen dosyada dental_cnc klasoru bulunamadi.
  pause
  exit /b 1
)

REM ------------------------------------------------------------ 2. kur
echo.
echo [2/4] Kuruluyor (Python, paketler, kisayol)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%KAYNAK%\windows\kurulum.ps1" -Hedef "%HEDEF%"
if errorlevel 1 (
  echo.
  echo  KURULUM HATASI. Ayrintilar: %HEDEF%\kurulum_log.txt
  pause
  exit /b 1
)

REM ------------------------------------------------------------ 3. test
echo.
echo [3/4] Testler calistiriliyor...
set "VPY=%HEDEF%\.venv\Scripts\python.exe"
pushd "%HEDEF%"
"%VPY%" -m pip install --quiet --disable-pip-version-check pytest
"%VPY%" -m pytest -q > "%HEDEF%\test_log.txt" 2>&1
set "TESTRC=%ERRORLEVEL%"
popd
type "%HEDEF%\test_log.txt" | findstr /r /c:"passed" /c:"failed" /c:"error"
if not "%TESTRC%"=="0" (
  echo  UYARI: bazi testler gecmedi. Ayrintilar: %HEDEF%\test_log.txt
)

REM ------------------------------------------------------------ 4. firmware
echo.
echo [4/4] Firmware derlensin mi? (ilk seferde 10-20 dk surer)
echo       E = derle (kart takiliysa yukler)   H = atla
choice /c EH /t 15 /d H /m "Seciminiz (15 sn sonra H)"
if errorlevel 2 goto SON
powershell -NoProfile -ExecutionPolicy Bypass -File "%HEDEF%\firmware\build_firmware.ps1"
set "FWRC=%ERRORLEVEL%"
if "%FWRC%"=="0" echo  Firmware derlendi ve karta yuklendi.
if "%FWRC%"=="2" echo  Firmware derlendi, kart bulunamadi: %HEDEF%\firmware\out\dental5x_grblhal_latest.bin
if "%FWRC%"=="1" echo  FIRMWARE HATASI. Lutfen %HEDEF%\firmware\build_log.txt dosyasini gonderin.

:SON
echo.
echo  ==== Guncelleme bitti ====
echo  Masaustundeki DentalMill kisayolu ile baslatabilirsiniz.
echo.
pause
exit /b 0
