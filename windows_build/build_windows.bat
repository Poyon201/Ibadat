@echo off
title Build Ibadat.exe for Windows
echo ==================================================
echo    Ibadat (ইবাদত) — Windows EXE Builder
echo ==================================================
cd /d "%~dp0"

python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --noconfirm --clean ibadat.spec

echo.
echo ==================================================
echo   Done! Your standalone app is at:
echo   %~dp0dist\Ibadat.exe
echo ==================================================
pause
