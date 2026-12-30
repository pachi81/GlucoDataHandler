@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo Installation incomplete. Verifiez Python et votre connexion.
) else (
    echo Dependances GlucoBox installees.
)
pause
endlocal
