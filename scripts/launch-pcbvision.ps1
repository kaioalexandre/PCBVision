# PCBVision — launcher local (modo desktop, SQLite, sem Docker)
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$DataDir = Join-Path $env:LOCALAPPDATA "PCBVision"
$Port = 8000
$Url = "http://127.0.0.1:$Port"

Write-Host ""
Write-Host "=== PCBVision ===" -ForegroundColor Cyan
Write-Host "Modo local (SQLite + USB)" -ForegroundColor Green
Write-Host ""

# Evita segunda instancia na mesma porta
$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "PCBVision ja esta rodando em $Url" -ForegroundColor Yellow
    Start-Process $Url
    exit 0
}

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

$env:PCBVISION_DESKTOP = "1"
$env:PCBVISION_DATA_DIR = $DataDir

# Python
$pyCmd = $null
foreach ($ver in @("3.13", "3.12", "3.11")) {
    try {
        $out = & py "-$ver" -c "import sys; print(sys.version)" 2>$null
        if ($LASTEXITCODE -eq 0) { $pyCmd = @("py", "-$ver"); break }
    } catch { }
}
if (-not $pyCmd) {
    try {
        $out = & python -c "import sys; print(sys.version)" 2>$null
        if ($LASTEXITCODE -eq 0) { $pyCmd = @("python") }
    } catch { }
}
if (-not $pyCmd) {
    Write-Host "Python 3.11+ nao encontrado. Instale em python.org" -ForegroundColor Red
    Read-Host "Pressione Enter para sair"
    exit 1
}

Write-Host "Python: $($pyCmd -join ' ')" -ForegroundColor DarkGray
Set-Location $BackendDir

Write-Host "Instalando dependencias do backend..." -ForegroundColor DarkGray
& $pyCmd[0] $pyCmd[1..99] -m pip install -e . -q

Write-Host "Preparando banco de dados..." -ForegroundColor DarkGray
& $pyCmd[0] $pyCmd[1..99] scripts/seed_demo.py

# Frontend build
$dist = Join-Path $FrontendDir "dist\index.html"
if (-not (Test-Path $dist)) {
    Write-Host "Compilando frontend (primeira vez)..." -ForegroundColor Yellow
    Set-Location $FrontendDir
    if (-not (Test-Path "node_modules")) {
        npm install
    }
    npm run build
    Set-Location $BackendDir
}

Write-Host ""
Write-Host "Iniciando PCBVision em $Url" -ForegroundColor Green
Write-Host "Login: admin@pcbvision.com / admin123" -ForegroundColor DarkGray
Write-Host "Feche esta janela ou Ctrl+C para encerrar." -ForegroundColor DarkGray
Write-Host ""

Start-Sleep -Seconds 1
Start-Process $Url

& $pyCmd[0] $pyCmd[1..99] -m uvicorn app.main:app --host 127.0.0.1 --port $Port
