@echo off
cd /d "%~dp0..\backend"
if not exist .venv\Scripts\activate.bat ( echo [ERROR] Run scripts\install_local.bat first. & pause & exit /b 1 )
call .venv\Scripts\activate.bat
python manage.py backup_db
echo Backups are saved in data\backups
pause
