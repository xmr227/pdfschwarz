@echo off
py -3 -m pip install --upgrade pymupdf
if %errorlevel% neq 0 python -m pip install --upgrade pymupdf
pause
