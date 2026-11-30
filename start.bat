@echo off
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%~dp0pdfschwaerzen.py"
) else (
    python "%~dp0pdfschwaerzen.py"
)
if errorlevel 1 pause
