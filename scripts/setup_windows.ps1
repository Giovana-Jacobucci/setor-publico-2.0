# ==============================================================================
# SIGDEI — Script de Configuração do Ambiente de Desenvolvimento (Windows)
# Compatível com PostgreSQL instalado localmente, binários em AppData ou Docker.
# ==============================================================================
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

Write-Host "=== SIGDEI — Configuração de Ambiente (Windows) ===" -ForegroundColor Cyan

$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/5] Criando ambiente virtual .venv..."
    python -m venv .venv
}

Write-Host "[2/5] Instalando/verificando dependências oficiais do backend..."
& $VenvPython -m pip install -r "sistema\backend\requirements.txt"

if (-not (Test-Path (Join-Path $RootDir ".env"))) {
    throw "Arquivo .env não encontrado na raiz ($RootDir\.env). Copie .env.example para .env e defina DB_PASSWORD e DJANGO_SECRET_KEY."
}

$UserPgCtl = Join-Path $env:LOCALAPPDATA "Programs\PostgreSQL\16\pgsql\bin\pg_ctl.exe"
$UserPgData = Join-Path $env:LOCALAPPDATA "Programs\PostgreSQL\16\data"
if ((Test-Path $UserPgCtl) -and (Test-Path $UserPgData)) {
    $statusOut = & $UserPgCtl -D $UserPgData status 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Iniciando instância local do PostgreSQL 16..."
        & $UserPgCtl -D $UserPgData -l (Join-Path $UserPgData "postgresql.log") start
    }
}

Write-Host "[3/5] Provisionando banco 'sigdei' e role 'sigdei_app' no PostgreSQL..."
& $VenvPython "scripts\setup_postgres.py"

Write-Host "[4/5] Executando verificações e migrations do Django no PostgreSQL..."
& $VenvPython "sistema\backend\manage.py" check
& $VenvPython "sistema\backend\manage.py" migrate

Write-Host "[5/5] Populando seeds iniciais idempotentes (setores, domínios, campos, catálogo)..."
& $VenvPython "sistema\backend\manage.py" seed_initial

Write-Host "Fundação do SIGDEI configurada com sucesso!" -ForegroundColor Green
