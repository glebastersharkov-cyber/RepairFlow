@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python demo.py && python app.py --db demo.sqlite3
) else (
    py -3 demo.py && py -3 app.py --db demo.sqlite3
)
if errorlevel 1 pause
