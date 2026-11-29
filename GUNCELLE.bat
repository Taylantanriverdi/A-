@echo off
rem Sadece günceller (simülasyonu açmaz): en son dosyaları indirir ve eksik paketleri kurar.
chcp 65001 >nul
cd /d "%~dp0"
title Robot Kol Guncelleme
echo Guncellemeler indiriliyor...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\guncelle.ps1"
echo.
echo Paketler kontrol ediliyor...
python -m pip install -q --disable-pip-version-check -r requirements.txt
echo.
echo Guncelleme tamam. Simulasyon icin BASLAT.bat'a cift tikla.
pause
