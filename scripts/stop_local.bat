@echo off
REM Stops the RuralLearn server window started by start_local.bat
taskkill /FI "WINDOWTITLE eq RuralLearn Server*" /T /F
if errorlevel 1 echo No running RuralLearn server window was found. You can also press Ctrl+C in the server window.
pause
