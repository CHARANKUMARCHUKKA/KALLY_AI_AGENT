@echo off
title KALLY - Autonomous Personal AI Assistant
cd /d "%~dp0"

echo [Initializing Kally Environment...]
if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Please run setup first.
    pause
    exit /b
)

echo [Starting Kally Core & Desktop HUD...]
venv\Scripts\python.exe main.py
pause

