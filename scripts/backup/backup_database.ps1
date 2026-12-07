<#
.SYNOPSIS
    Backup seguro do PostgreSQL (pg_dump -Fc) com checksum SHA-256 e política de retenção.
#>
param(
    [string]$PgDumpPath = "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe",
    [string]$BackupDir = "",
    [int]$RetentionDays = 14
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

if (-not (Test-Path $PgDumpPath)) {
    $alt = Join-Path $env:LOCALAPPDATA "Programs\PostgreSQL\16\pgsql\bin\pg_dump.exe"
    if (Test-Path $alt) { $PgDumpPath = $alt }
}
if (-not (Test-Path $PgDumpPath)) { throw "pg_dump.exe não encontrado." }

$dbName = if ($env:DB_NAME) { $env:DB_NAME } else { "sigdei" }
$dbUser = if ($env:DB_USER) { $env:DB_USER } else { "sigdei_app" }
$dbHost = if ($env:DB_HOST) { $env:DB_HOST } else { "127.0.0.1" }
$dbPort = if ($env:DB_PORT) { $env:DB_PORT } else { "5432" }

if (-not $BackupDir) {
    $BackupDir = if ($env:BACKUP_DIRECTORY) { $env:BACKUP_DIRECTORY } else { Join-Path $RepoRoot "backups" }
}
if (-not [System.IO.Path]::IsPathRooted($BackupDir)) {
    $BackupDir = Join-Path $RepoRoot $BackupDir
}
New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $BackupDir "${dbName}_${ts}.dump"

$env:PGPASSWORD = $env:DB_PASSWORD
& $PgDumpPath -h $dbHost -p $dbPort -U $dbUser -Fc -f $outFile $dbName
$exitCode = $LASTEXITCODE
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue

if ($exitCode -ne 0 -or -not (Test-Path $outFile) -or ((Get-Item $outFile).Length -le 0)) {
    throw "Falha ao gerar backup PostgreSQL válido."
}

$hash = (Get-FileHash -Algorithm SHA256 $outFile).Hash.ToLower()
"$hash  $(Split-Path $outFile -Leaf)" | Out-File -FilePath "$outFile.sha256" -Encoding ascii

# Aplica retenção apenas após sucesso comprovado
$cutoff = (Get-Date).AddDays(-$RetentionDays)
Get-ChildItem -Path $BackupDir -Filter "*.dump" | Where-Object { $_.LastWriteTime -lt $cutoff } | ForEach-Object {
    Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue
    Remove-Item "$($_.FullName).sha256" -Force -ErrorAction SilentlyContinue
}

Write-Host "BACKUP_OK: $outFile (SHA256: $hash)" -ForegroundColor Green
