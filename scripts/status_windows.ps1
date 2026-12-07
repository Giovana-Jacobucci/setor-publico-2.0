<#
.SYNOPSIS
    Verifica estado do SIGDEI (OK, AVISO, ERRO, INDISPONIVEL, NAO_CONFIGURADO) sem expor segredos.
#>
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$ManagePy = Join-Path $RepoRoot "sistema\backend\manage.py"
$EnvFile = Join-Path $RepoRoot ".env"
$PidFile = Join-Path $RepoRoot ".sigdei_backend.pid"

Write-Host "=== STATUS SIGDEI ===" -ForegroundColor Cyan
Write-Host ("Python .venv: " + $(if (Test-Path $PythonExe) { "OK" } else { "NAO_CONFIGURADO" }))
Write-Host ("Arquivo .env: " + $(if (Test-Path $EnvFile) { "OK" } else { "NAO_CONFIGURADO" }))

if (Test-Path $PidFile) {
    $p = Get-Content $PidFile -ErrorAction SilentlyContinue
    $alive = $p -and (Get-Process -Id $p -ErrorAction SilentlyContinue)
    Write-Host ("Backend PID:  " + $(if ($alive) { "OK (PID $p)" } else { "INDISPONIVEL" }))
} else {
    Write-Host "Backend PID:  INDISPONIVEL"
}

if (Test-Path $PythonExe) {
    & $PythonExe $ManagePy check *> $null
    Write-Host ("Django Check: " + $(if ($LASTEXITCODE -eq 0) { "OK" } else { "ERRO" }))
}

try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
    $models = ($resp.models | ForEach-Object { $_.name }) -join ", "
    Write-Host "Ollama IA:    OK ($models)"
} catch {
    Write-Host "Ollama IA:    INDISPONIVEL (modo contingencia deterministica)"
}
