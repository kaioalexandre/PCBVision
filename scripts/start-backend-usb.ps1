# Backend local com suporte a camera USB (Windows)
# Requer: Python 3.11+, PostgreSQL rodando (via Docker)

Set-Location $PSScriptRoot\..\backend

$env:DATABASE_URL = "postgresql+asyncpg://pcbvision:pcbvision@127.0.0.1:5433/pcbvision"

Write-Host "=== PCBVision - Backend USB ===" -ForegroundColor Green
Write-Host "Certifique-se que o PostgreSQL esta rodando:" -ForegroundColor Yellow
Write-Host "  docker compose up postgres -d" -ForegroundColor Yellow
Write-Host ""

py -3.13 -m pip install -e . -q 2>$null
py -3.13 scripts/seed_demo.py 2>$null

Write-Host "Backend: http://localhost:8000" -ForegroundColor Cyan
Write-Host "Para o frontend, rode em outro terminal:" -ForegroundColor Cyan
Write-Host "  cd frontend && npm run dev" -ForegroundColor White
Write-Host ""

py -3.13 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
