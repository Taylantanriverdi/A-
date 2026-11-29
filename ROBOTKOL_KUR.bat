@echo off
rem Robot kol - ILK KURULUM. Masaustunde "robotkol" klasorunu olusturur,
rem sadece robot kol dosyalarini indirir ve BASLAT.bat ile acar.
rem Tekrar calistirmak guvenlidir: dosyalari gunceller, ayarlarim.py silinmez.
setlocal
set "HEDEF=%USERPROFILE%\Desktop\robotkol"
set "PS1=https://raw.githubusercontent.com/taylantanriverdi/a-/claude/ps4-robot-arm-sim-y550vr/araclar/guncelle.ps1"
title Robot Kol Kurulum
echo Robot kol dosyalari indiriliyor: %HEDEF%
if not exist "%HEDEF%\araclar" mkdir "%HEDEF%\araclar"
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri $env:PS1 -OutFile (Join-Path $env:HEDEF 'araclar\guncelle.ps1') -UseBasicParsing"
if errorlevel 1 goto hata
powershell -NoProfile -ExecutionPolicy Bypass -File "%HEDEF%\araclar\guncelle.ps1"
if not exist "%HEDEF%\BASLAT.bat" goto hata
echo.
echo Kurulum tamam. Klasor aciliyor ve simulasyon baslatiliyor...
start "" explorer "%HEDEF%"
start "" /d "%HEDEF%" "%HEDEF%\BASLAT.bat" guncellendi
exit /b 0
:hata
echo.
echo [HATA] Indirme basarisiz. Internet baglantini kontrol et ve tekrar dene.
pause
exit /b 1
