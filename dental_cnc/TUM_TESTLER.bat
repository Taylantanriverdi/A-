@echo off
REM DentalMill - tum testler (arayuz dahil). Birkac dakika surer; pencereye tiklamayin.
setlocal
title DentalMill tum testler
pushd "%~dp0"
set "QT_QPA_PLATFORM=offscreen"
".venv\Scripts\python.exe" -m pytest -q -p no:cacheprovider > test_log.txt 2>&1
type test_log.txt | findstr /r /c:"passed" /c:"failed" /c:"error"
echo Ayrintilar: %~dp0test_log.txt
popd
pause
