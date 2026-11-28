@echo off
cd /d "%~dp0"
echo Installing the small Google OAuth helper package...
py -3 -m pip install -r requirements-token.txt
if errorlevel 1 goto failed
py -3 get_refresh_token.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo.
echo Something went wrong. Check that Python 3 is installed and available with the py command.
pause
exit /b 1
