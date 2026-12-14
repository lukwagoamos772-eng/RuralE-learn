@echo off
REM Schedule daily with Windows Task Scheduler: sends "assignment due soon" notifications.
cd /d "%~dp0..\backend"
call .venv\Scripts\activate.bat
python manage.py send_reminders
