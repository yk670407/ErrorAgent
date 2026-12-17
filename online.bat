@echo off
cd /d "%~dp0"
python online.py
if errorlevel 1 pause
