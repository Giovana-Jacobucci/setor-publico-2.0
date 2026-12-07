<#
.SYNOPSIS
    Inicialização controlada do SIGDEI no Windows (sem migrations automáticas em produção).
#>
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $RepoRoot "sistema\backend"
$ManagePy = Join-Path $BackendDir "manage.py"
$PidFile = Join-Path $RepoRoot ".sigdei_backend.pid"

if (-not (Test-Path $PythonExe)) {
    throw "Ambiente virtual .venv não encontrado. Execute scripts\install_windows.ps1 primeiro."
}

if (Test-Path $PidFile) {
    $existingPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($existingPid -and (Get-Process -Id $existingPid -ErrorAction SilentlyContinue)) {
        Write-Host "SIGDEI já está em execução (PID $existingPid)." -ForegroundColor Yellow
        exit 0
    }
}

& $PythonExe $ManagePy check

$appHost = if ($env:APP_HOST) { $env:APP_HOST } else { "127.0.0.1" }
$appPort = if ($env:APP_PORT) { $env:APP_PORT } else { "8000" }

$hasWaitress = & $PythonExe -c "import importlib.util; print(1 if importlib.util.find_spec('waitress') else 0)"
if ($hasWaitress -eq "1") {
    Write-Host "Iniciando SIGDEI via Waitress em http://${appHost}:${appPort}..." -ForegroundColor Green
    $proc = Start-Process -FilePath $PythonExe -ArgumentList "-m", "waitress", "--host=$appHost", "--port=$appPort", "--threads=4", "app.wsgi:application" -WorkingDirectory $BackendDir -PassThru
} else {
    Write-Host "Waitress não instalado; iniciando servidor Django local em http://${appHost}:${appPort} (uso apenas local/dev)..." -ForegroundColor Yellow
    $proc = Start-Process -FilePath $PythonExe -ArgumentList $ManagePy, "runserver", "${appHost}:${appPort}", "--noreload" -WorkingDirectory $BackendDir -PassThru
}

$proc.Id | Out-File -FilePath $PidFile -Encoding ascii
Write-Host "Backend iniciado (PID $($proc.Id)). Healthcheck: http://${appHost}:${appPort}/health/ready/" -ForegroundColor Cyan
