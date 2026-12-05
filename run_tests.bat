@echo off
REM Author: Banh Vinh (@apacheservices68)
REM Script to run pytest unit tests on Windows
cd /d "%~dp0"
if exist venv\Scripts\activate.bat call venv\Scripts\activate.bat
set PYTHONPATH=.
set PYTHONUTF8=1
python -m pytest -v tests/
set RESULT=%ERRORLEVEL%
pause
exit /b %RESULT%
