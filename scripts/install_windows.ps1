<#
.SYNOPSIS
    Instalador idempotente do SIGDEI para Windows (PowerShell).
#>
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPath = Join-Path $RepoRoot ".venv"
$PythonExe = Join-Path $VenvPath "Scripts\python.exe"
$ManagePy = Join-Path $RepoRoot "sistema\backend\manage.py"
$ReqFile = Join-Path $RepoRoot "sistema\backend\requirements.txt"
$EnvExample = Join-Path $RepoRoot ".env.example"
$EnvFile = Join-Path $RepoRoot ".env"

Write-Host "[1/8] Verificando Python..." -ForegroundColor Cyan
if (-not (Test-Path $PythonExe)) {
    python -m venv $VenvPath
}
& $PythonExe --version

Write-Host "[2/8] Instalando dependências do backend..." -ForegroundColor Cyan
& $PythonExe -m pip install -r $ReqFile
& $PythonExe -m pip check

Write-Host "[3/8] Preparando arquivo .env (sem sobrescrever se já existir)..." -ForegroundColor Cyan
if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "AVISO: .env criado a partir de .env.example. Defina DJANGO_SECRET_KEY e DB_PASSWORD antes de iniciar." -ForegroundColor Yellow
} else {
    Write-Host ".env existente preservado." -ForegroundColor Green
}

Write-Host "[4/8] Verificando PostgreSQL e configurações..." -ForegroundColor Cyan
& $PythonExe $ManagePy check

Write-Host "[5/8] Verificando plano de migrations..." -ForegroundColor Cyan
& $PythonExe $ManagePy migrate --plan
& $PythonExe $ManagePy migrate

Write-Host "[6/8] Aplicando seeds idempotentes..." -ForegroundColor Cyan
& $PythonExe $ManagePy seed_initial

Write-Host "[7/8] Coletando arquivos estáticos..." -ForegroundColor Cyan
& $PythonExe $ManagePy collectstatic --noinput

Write-Host "[8/8] Verificando Ollama e modelos obrigatórios..." -ForegroundColor Cyan
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    ollama list
    Write-Host "Para garantir os modelos offline: ollama pull qwen2.5:1.5b ; ollama pull llama3.2:3b" -ForegroundColor Gray
} else {
    Write-Host "AVISO: Ollama não localizado no PATH. O SIGDEI operacional funciona normalmente, mas o Assistente GAFIA ficará em contingência." -ForegroundColor Yellow
}

Write-Host "Instalação Windows concluída com sucesso." -ForegroundColor Green
