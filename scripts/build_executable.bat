@echo off
cd /d "%~dp0.."
if not exist backend\.venv\Scripts\activate.bat ( echo [ERROR] Run scripts\install_local.bat first. & pause & exit /b 1 )
call backend\.venv\Scripts\activate.bat
pip install pyinstaller || (echo [ERROR] Could not install PyInstaller. & pause & exit /b 1)
python build_installer.py
pause
