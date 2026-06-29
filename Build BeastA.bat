@echo off
title Building BeastA.exe
color 1F
cd /d "%~dp0"

echo Installing PyInstaller...
py -3.13 -m pip install pyinstaller

echo.
echo Building BeastA.exe -- this can take a few minutes the first time...
echo.

py -3.13 -m PyInstaller --onefile --windowed --name BeastA ^
    --collect-all comtypes ^
    --collect-all pyttsx3 ^
    --collect-all pygame ^
    --collect-all tkinter ^
    --collect-data certifi ^
    --hidden-import pythoncom ^
    --hidden-import pywintypes ^
    beasta.py

echo.
if exist dist\BeastA.exe (
    echo SUCCESS! Your app is at: dist\BeastA.exe
    echo.
    echo IMPORTANT: copy schedule.txt, deadlines.json, and notes.txt into the
    echo "dist" folder too, right next to BeastA.exe, so your data carries over.
) else (
    echo Something went wrong. Scroll up to see the error, or run
    echo Debug BeastA.bat instead and send me what it says.
)
echo.
pause
