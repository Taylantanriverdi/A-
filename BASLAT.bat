@echo off
rem ============================================================
rem  Robot Kol Simülasyonu - TEK TIKLA BAŞLAT
rem  1) GitHub'dan en son sürümü indirir
rem  2) Eksik programları kurar
rem  3) Simülasyonu açar
rem ============================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Robot Kol Simulasyonu

rem --- Python var mı? ---
python --version >nul 2>nul
if errorlevel 1 (
    echo [HATA] Python bulunamadi. Kuruluyor...
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    echo.
    echo Python kuruldu. Bu pencereyi kapatip BASLAT.bat'a tekrar cift tikla.
    pause
    exit /b 1
)

rem --- 1) Güncelleme (BASLAT.bat kendisi değiştiyse yeniden başlar) ---
if /i not "%~1"=="guncellendi" (
    echo [1/3] Guncellemeler kontrol ediliyor...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\guncelle.ps1"
    if errorlevel 2 ( start "" "%~f0" guncellendi & exit /b 0 )
)

rem --- 2) Kurulum ---
echo.
echo [2/3] Gerekli programlar kontrol ediliyor (ilk seferde uzun surebilir)...
python -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo PyBullet kurulamadi. Microsoft C++ araclari kuruluyor, 10-20 dakika surebilir...
    winget install -e --id Microsoft.VisualStudio.2022.BuildTools --accept-package-agreements --accept-source-agreements --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
    echo.
    echo Tekrar deneniyor. PyBullet derlenirken 5-15 dakika takilmis gibi gorunebilir, KAPATMA.
    python -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto hata
)

rem --- 3) Çalıştır ---
echo.
echo [3/3] Simulasyon aciliyor... (Kapatmak icin bu pencerede Ctrl+C)
echo.
python -m robot_arm_sim
echo.
pause
exit /b 0

:hata
echo.
echo [HATA] Kurulum basarisiz. Bu pencerenin ekran goruntusunu Claude'a gonder.
pause
exit /b 1
