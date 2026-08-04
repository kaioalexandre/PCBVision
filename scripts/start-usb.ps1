# Para de usar o backend Docker e inicia backend LOCAL com suporte USB
# Mantem PostgreSQL no Docker

Write-Host "Parando backend Docker (nao acessa USB)..." -ForegroundColor Yellow
docker compose -f "$PSScriptRoot\..\docker-compose.yml" stop backend

Write-Host "PostgreSQL continua no Docker..." -ForegroundColor Cyan
docker compose -f "$PSScriptRoot\..\docker-compose.yml" up postgres -d

Set-Location "$PSScriptRoot\..\backend"
$env:DATABASE_URL = "postgresql+asyncpg://pcbvision:pcbvision@127.0.0.1:5433/pcbvision"

Write-Host ""
Write-Host "=== Backend LOCAL com USB ===" -ForegroundColor Green
Write-Host "API: http://localhost:8000" -ForegroundColor Cyan
Write-Host ""
Write-Host "IMPORTANTE: use o frontend local (nao o Docker):" -ForegroundColor Yellow
Write-Host "  cd frontend" -ForegroundColor White
Write-Host "  npm run dev" -ForegroundColor White
Write-Host "  -> http://localhost:5173" -ForegroundColor White
Write-Host ""

py -3.13 -m pip install -e . -q 2>$null
py -3.13 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
