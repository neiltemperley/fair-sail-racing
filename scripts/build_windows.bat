@echo off
REM Note: You need these first!...
REM pip install poetry
REM pip install pyinstaller
REM Temp files go in ../build exe's go in ../dist
REM Navigate to project root
cd /d %~dp0\..

REM Install dependencies (Windows virtualenv)
REM poetry install

REM Build the .exe with PyInstaller in dist
REM First time run this...
REM poetry run pyinstaller --onefile src\fair_sail_racing\cli.py --name FairSailRacing
REM poetry run pyinstaller FairSailRacing.spec

REM poetry run python -m PyInstaller --clean --onedir --noconfirm --name FairSailRacing -p src  src\fair_sail_racing\__main__.py
poetry run python -m PyInstaller --clean --noconfirm --name FairSailRacing --console --collect-all scipy --collect-all pandas --collect-data fair_sail_racing -p src  src\fair_sail_racing\__main__.py

echo Build complete: dist\FairSailRacing\FairSailRacing.exe
pause
