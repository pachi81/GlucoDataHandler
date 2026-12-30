@echo off
setlocal
cd /d "%~dp0"
set "GLUCO_PYTHONW="
for /f "delims=" %%P in ('py -3 -c "import sys,pathlib; print(pathlib.Path(sys.executable).with_name('pythonw.exe'))" 2^>nul') do set "GLUCO_PYTHONW=%%P"
if not defined GLUCO_PYTHONW goto :missing
if not exist "%GLUCO_PYTHONW%" goto :missing
start "" "%GLUCO_PYTHONW%" "%~dp0gui.py"
exit /b 0
:missing
echo Python avec pythonw.exe est necessaire pour lancer GlucoBox sans console.
pause
exit /b 1
