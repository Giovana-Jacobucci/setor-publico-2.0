<#
.SYNOPSIS
    Inicializa role e banco PostgreSQL de forma idempotente (delega para scripts\setup_postgres.py).
#>
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$SetupPy = Join-Path $RepoRoot "scripts\setup_postgres.py"

if (-not (Test-Path $PythonExe)) {
    throw "Ambiente virtual .venv não encontrado."
}
& $PythonExe $SetupPy @args
