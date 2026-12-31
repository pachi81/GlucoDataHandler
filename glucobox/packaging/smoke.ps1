$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Use an isolated GitHub-hosted Windows runner' }
$dir = Join-Path $env:RUNNER_TEMP 'GlucoBoxTest'
function Invoke-SetupCheck($path,$options) {
    $p = Start-Process -FilePath $path -ArgumentList $options -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Setup failed ($($p.ExitCode))" }
}
Invoke-SetupCheck '.\release\GlucoBox-Setup.exe' "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$dir`""
if ((Get-Item "$dir\GlucoBox.exe").VersionInfo.CompanyName -ne 'Mikael57fr') { throw 'Application publisher metadata missing' }
$setupCompany = [string](Get-Item '.\release\GlucoBox-Setup.exe').VersionInfo.CompanyName
# Inno Setup may pad PE version-resource strings. Ignore padding only.
$setupCompany = $setupCompany.Trim([char[]]@([char]0, [char]32))
Write-Host "Setup publisher: '$setupCompany'"
if ($setupCompany -ne 'Mikael57fr') { throw "Setup publisher metadata mismatch: '$setupCompany'" }
if ((Get-FileHash "$dir\PhoneBox\glucobox-plugin.zip").Hash -ne (Get-FileHash 'glucobox-plugin.zip').Hash) { throw 'Plugin mismatch' }
$app = Start-Process "$dir\GlucoBox.exe" -PassThru
try {
    Start-Sleep 5
    $app.Refresh()
    if ($app.HasExited -or $app.MainWindowTitle -notlike 'GlucoBox*') { throw 'GUI did not start' }
    $null = $app.CloseMainWindow()
    Start-Sleep 2
    $app.Refresh()
    if ($app.HasExited -or $app.MainWindowHandle -ne 0) { throw 'Close-to-tray check failed' }
} finally {
    if (!$app.HasExited) { Stop-Process -Id $app.Id -Force; $app.WaitForExit() }
}
Invoke-SetupCheck "$dir\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
if (Test-Path "$dir\GlucoBox.exe") { throw 'Uninstall failed' }
