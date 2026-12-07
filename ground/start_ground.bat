@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 ground_preview.py --air http://192.168.1.202:8090 --open-browser
goto finished
:use_python
where python >nul 2>nul
if errorlevel 1 goto missing_python
python ground_preview.py --air http://192.168.1.202:8090 --open-browser
goto finished
:missing_python
echo Please install Python 3.10 or newer and enable Add Python to PATH.
:finished
pause
