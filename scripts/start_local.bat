@echo off
REM Starts RuralLearn on this PC and shares it with the local network.
cd /d "%~dp0..\backend"
if not exist .venv\Scripts\activate.bat ( echo [ERROR] Run scripts\install_local.bat first. & pause & exit /b 1 )
call .venv\Scripts\activate.bat
echo.
echo Students can open one of these addresses (look for "IPv4 Address"):
ipconfig | findstr /i "IPv4"
echo Use http://THAT-ADDRESS:8000   (for example http://192.168.1.100:8000)
echo If other devices cannot connect, allow Python through Windows Firewall (Private networks).
echo.
title RuralLearn Server
python run_server.py
pause
