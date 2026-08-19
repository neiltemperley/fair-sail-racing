@echo off
REM Note: You need these first!...
REM pip install poetry
REM pip install pyinstaller
REM Temp files go in ../build exe's go in ../dist
REM Navigate to project root
cd /d %~dp0\..

REM Note: --onedir should give faster loading than standalone exe.
REM Install dependencies (Windows virtualenv)
REM poetry install

REM poetry run python -m PyInstaller --clean --onedir --noconfirm --name FairSailRacing -p src  src\fair_sail_racing\__main__.py
poetry run pyinstaller FairSailRacing.spec --clean --noconfirm

echo Build complete: dist\FairSailRacing\FairSailRacing.exe
pause
