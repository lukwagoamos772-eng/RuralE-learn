@echo off
REM Installs RuralLearn on this Windows PC (run once).
cd /d "%~dp0..\backend"
where python >nul 2>nul || (echo [ERROR] Python 3.12+ was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & pause & exit /b 1)
if not exist .venv ( python -m venv .venv || (echo [ERROR] Could not create the virtual environment. & pause & exit /b 1) )
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements\development.txt || (echo [ERROR] Package installation failed. Check your Internet connection - it is only needed for this install step. & pause & exit /b 1)
python manage.py makemigrations --noinput
python manage.py migrate --noinput || (echo [ERROR] Database setup failed. & pause & exit /b 1)
echo.
echo Create the administrator account now:
python manage.py createsuperuser
echo.
set /p DEMO=Load fictional demo data (y/n)? 
if /i "%DEMO%"=="y" python manage.py seed_demo_data
echo.
echo Done. Start the server with scripts\start_local.bat
pause
