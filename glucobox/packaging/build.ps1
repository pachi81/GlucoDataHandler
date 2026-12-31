$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Confirm-ExitCode {
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE)" }
}
if (-not [Environment]::Is64BitOperatingSystem -or $env:OS -ne 'Windows_NT') { throw 'Windows x64 required' }
$compiler = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($compiler) { $iscc = $compiler.Source } else { $iscc = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe' }
if (!(Test-Path $iscc)) { throw 'Install Inno Setup 6 first' }
python -m unittest discover -s tests -v
Confirm-ExitCode
node tests/test_widget.js
Confirm-ExitCode
python build.py
Confirm-ExitCode
python packaging/check_plugin.py
Confirm-ExitCode
python -m venv .build-env
Confirm-ExitCode
$py = '.\.build-env\Scripts\python.exe'
& $py -m pip install --disable-pip-version-check pyinstaller==6.16.0
Confirm-ExitCode
New-Item -ItemType Directory -Force build, release | Out-Null
& $py -c "from tray import ICON_PATH,ico_bytes; from pathlib import Path; Path('build/glucobox.ico').write_bytes(ico_bytes(ICON_PATH.read_bytes()))"
Confirm-ExitCode
& $py -m PyInstaller --clean --noconfirm --onedir --windowed --name GlucoBox --version-file packaging/version_info.txt --icon build/glucobox.ico --add-data 'phonebox/glucobox/icon.png:phonebox/glucobox' gui.py
Confirm-ExitCode
& $iscc 'packaging\setup.iss'
Confirm-ExitCode
Copy-Item glucobox-plugin.zip release -Force
Get-ChildItem release -File | Where-Object { $_.Extension -in '.exe','.zip' } | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $($_.Name)"
} | Set-Content release\SHA256SUMS.txt -Encoding ascii
