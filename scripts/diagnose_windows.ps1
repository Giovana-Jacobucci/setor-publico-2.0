<#
.SYNOPSIS
    Diagnóstico técnico completo do SIGDEI no Windows (sem exibir segredos).
#>
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$ManagePy = Join-Path $RepoRoot "sistema\backend\manage.py"

& (Join-Path $PSScriptRoot "status_windows.ps1")
Write-Host "`n=== DIAGNÓSTICO DETALHADO ===" -ForegroundColor Cyan
if (Test-Path $PythonExe) {
    & $PythonExe -m pip check
    & $PythonExe $ManagePy showmigrations --plan | Select-Object -First 25
}
$drive = Get-PSDrive -Name ($RepoRoot.Substring(0,1))
Write-Host ("Espaço livre em disco: {0:N2} GB" -f ($drive.Free / 1GB))
