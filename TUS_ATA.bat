@echo off
rem Hangi tuşun hangi eklemi döndüreceğini seçmeni sağlar.
chcp 65001 >nul
cd /d "%~dp0"
title Tus Atama
python -m robot_arm_sim.tus_ata
echo.
pause
