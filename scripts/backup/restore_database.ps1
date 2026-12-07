<#
.SYNOPSIS
    Restauração controlada de backup PostgreSQL (.dump) com verificação SHA-256.
#>
param(
    [Parameter(Mandatory=$true)][string]$BackupFile,
    [string]$TargetDatabase = "sigdei_restore_test",
    [switch]$ConfirmProductionOverwrite,
    [string]$PgRestorePath = "C:\Program Files\PostgreSQL\16\bin\pg_restore.exe"
)
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$EnvFile = Join-Path $RepoRoot ".env"

if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match "^\s*([^#][^=]+)=(.*)$") {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
        }
    }
}

if (-not (Test-Path $BackupFile)) { throw "Arquivo de backup não encontrado: $BackupFile" }
$shaFile = "$BackupFile.sha256"
if (Test-Path $shaFile) {
    $expected = ((Get-Content $shaFile).Split()[0]).Trim().ToLower()
    $actual = (Get-FileHash -Algorithm SHA256 $BackupFile).Hash.ToLower()
    if ($expected -ne $actual) { throw "Checksum SHA-256 divergente! Esperado=$expected Atual=$actual" }
    Write-Host "Checksum SHA-256 verificado: $actual" -ForegroundColor Green
}

$prodDb = if ($env:DB_NAME) { $env:DB_NAME } else { "sigdei" }
if ($TargetDatabase -eq $prodDb -and -not $ConfirmProductionOverwrite) {
    throw "Restauração no banco operacional '$prodDb' bloqueada. Use -ConfirmProductionOverwrite apenas com autorização."
}

if (-not (Test-Path $PgRestorePath)) {
    $alt = Join-Path $env:LOCALAPPDATA "Programs\PostgreSQL\16\pgsql\bin\pg_restore.exe"
    if (Test-Path $alt) { $PgRestorePath = $alt }
}
if (-not (Test-Path $PgRestorePath)) { throw "pg_restore.exe não encontrado." }

$dbUser = if ($env:DB_USER) { $env:DB_USER } else { "sigdei_app" }
$dbHost = if ($env:DB_HOST) { $env:DB_HOST } else { "127.0.0.1" }
$dbPort = if ($env:DB_PORT) { $env:DB_PORT } else { "5432" }

$env:PGPASSWORD = $env:DB_PASSWORD
& $PgRestorePath -h $dbHost -p $dbPort -U $dbUser -d $TargetDatabase --clean --if-exists --no-owner $BackupFile
$exitCode = $LASTEXITCODE
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue

if ($exitCode -ne 0) { throw "pg_restore falhou com código $exitCode." }
Write-Host "RESTORE_OK em '$TargetDatabase' a partir de '$BackupFile'." -ForegroundColor Green
