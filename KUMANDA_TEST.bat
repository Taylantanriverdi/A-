@echo off
rem Kumandanın hangi tuşunun hangi numara olduğunu canlı gösterir.
chcp 65001 >nul
cd /d "%~dp0"
title Kumanda Testi
python -m robot_arm_sim.joy_test
echo.
pause
