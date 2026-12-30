@echo off
setlocal
cd /d "%~dp0"
where pyw.exe >nul 2>&1
if errorlevel 1 (
    py -3 "%~dp0gui.py"
    if errorlevel 1 pause
) else (
    start "" pyw.exe -3 "%~dp0gui.py"
)
endlocal
