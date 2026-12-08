@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=python"
    goto run
)
where py >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=py -3"
    goto run
)
echo Please install Python 3.10 or newer and enable Add Python to PATH.
goto finished

:run
%PYTHON% -c "import cv2, numpy, onnxruntime" >nul 2>nul
if errorlevel 1 (
    echo Installing InsPLAD preview dependencies...
    %PYTHON% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Dependency installation failed. Check network and Python installation.
        goto finished
    )
)
if not exist "models\insplad\detector-640-int8.onnx" (
    echo InsPLAD detector model is missing from this checkout.
    goto finished
)
%PYTHON% ground_preview.py --air http://192.168.1.202:8090 --open-browser

:finished
pause
