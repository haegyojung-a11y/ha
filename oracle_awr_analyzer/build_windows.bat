@echo off
REM ──────────────────────────────────────────────────────────────────
REM  Oracle AWR Analyzer - Windows Executable Build Script
REM  Requires: pip install pyinstaller oracledb PyYAML
REM
REM  Usage:
REM    build_windows.bat
REM
REM  Output:
REM    dist\oracle_awr.exe
REM ──────────────────────────────────────────────────────────────────

set NAME=oracle_awr
set ENTRY=main.py

echo =^> Installing/upgrading build dependencies ...
pip install --quiet --upgrade pyinstaller oracledb PyYAML

echo =^> Cleaning previous build ...
if exist build   rmdir /s /q build
if exist dist    rmdir /s /q dist
if exist %NAME%.spec del /q %NAME%.spec

echo =^> Building executable ...
pyinstaller ^
    --onefile ^
    --name %NAME% ^
    --noconfirm ^
    --clean ^
    --hidden-import oracledb ^
    --hidden-import yaml ^
    --hidden-import getpass ^
    --collect-all oracledb ^
    %ENTRY%

echo.
echo =^> Build complete.
dir dist\

echo.
echo Usage example:
echo   dist\%NAME%.exe --help
echo   dist\%NAME%.exe -H ^<host^> -s ^<service^> -u ^<user^>
echo   dist\%NAME%.exe --config config.yaml

pause
