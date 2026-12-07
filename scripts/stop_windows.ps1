<#
.SYNOPSIS
    Encerramento seguro apenas do processo SIGDEI registrado em .sigdei_backend.pid.
#>
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $RepoRoot ".sigdei_backend.pid"

if (-not (Test-Path $PidFile)) {
    Write-Host "Nenhum arquivo .sigdei_backend.pid encontrado." -ForegroundColor Yellow
    exit 0
}

$targetPid = Get-Content $PidFile -ErrorAction SilentlyContinue
if ($targetPid -and (Get-Process -Id $targetPid -ErrorAction SilentlyContinue)) {
    Stop-Process -Id $targetPid -ErrorAction Stop
    Write-Host "Processo SIGDEI (PID $targetPid) encerrado com segurança. PostgreSQL e Ollama preservados." -ForegroundColor Green
} else {
    Write-Host "Processo PID $targetPid não estava ativo." -ForegroundColor Gray
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
