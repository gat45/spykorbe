@echo off
cd /d "%~dp0"
py -3.12 -B connecter_muse.py
if errorlevel 1 pause
