<#
.SYNOPSIS
    Gera pacote ZIP reproduzível de entrega do SIGDEI sem segredos, .venv, cache ou dados reais.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Version = (Get-Content (Join-Path $RepoRoot "VERSION") -Raw).Trim()
$OutDir = Join-Path $RepoRoot "releases"
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$StageDir = Join-Path $env:TEMP "sigdei_release_stage"
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }
New-Item -ItemType Directory -Path $StageDir -Force | Out-Null

$Items = @("sistema", "docs", "scripts", "deployment", "deploy", ".env.example", ".gitignore", "AGENTS.md", "README.md", "VERSION", "CHANGELOG.md")
foreach ($item in $Items) {
    $src = Join-Path $RepoRoot $item
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $StageDir $item) -Recurse -Force
    }
}

# Remove caches, bancos locais, .env e arquivos temporários do stage
Get-ChildItem -Path $StageDir -Recurse -Force | Where-Object {
    $_.Name -in @("__pycache__", ".venv", ".pytest_cache", "staticfiles", ".env") -or
    $_.Extension -in @(".pyc", ".pyo", ".sqlite3", ".dump", ".log")
} | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

$ZipPath = Join-Path $OutDir "sigdei-$Version.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $StageDir "*") -DestinationPath $ZipPath -CompressionLevel Optimal
Remove-Item $StageDir -Recurse -Force

$Hash = (Get-FileHash -Algorithm SHA256 $ZipPath).Hash.ToLower()
"$Hash  sigdei-$Version.zip" | Out-File -FilePath "$ZipPath.sha256" -Encoding ascii
Write-Host "PACKAGE_OK: $ZipPath" -ForegroundColor Green
Write-Host "SHA256:     $Hash" -ForegroundColor Cyan
