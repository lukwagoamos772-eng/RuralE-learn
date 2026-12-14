@echo off
cd /d "%~dp0..\backend"
if not exist .venv\Scripts\activate.bat ( echo [ERROR] Run scripts\install_local.bat first. & pause & exit /b 1 )
call .venv\Scripts\activate.bat
echo Restoring REPLACES all current data. Find the backup id on the admin Backups page.
set /p ID=Backup id to restore: 
python manage.py restore_db %ID% --yes
pause
