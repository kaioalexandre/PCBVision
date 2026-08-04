# PCBVision

Sistema industrial completo de **inspeção visual automatizada de placas de circuito impresso (PCB)**.

## Arquitetura

- **Backend**: FastAPI + PostgreSQL + OpenCV + PyModbus
- **Frontend**: React + TypeScript + Vite + Tailwind CSS
- **Visão**: Pipeline configurável por ROI com ferramentas clássicas e IA opcional
- **Industrial**: Modbus TCP simulado, câmera simulada, receitas versionadas

## Início Rápido com Docker

```bash
cd PCBVision
docker compose up --build
```

Acesse:
- **Frontend**: http://localhost:5173
- **API**: http://localhost:8000/docs
- **Login**: `admin@pcbvision.local` / `admin123`

## Desenvolvimento Local

### Pré-requisitos

- Python 3.11+
- Node.js 20+
- PostgreSQL 16

### Backend

```bash
cd backend
pip install -e ".[dev]"

# Criar banco PostgreSQL: pcbvision/pcbvision

# Seed demo
python scripts/seed_demo.py

# Executar
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Funcionalidades Implementadas (Fase 1)

- [x] Cadastro de produto e receita com versionamento
- [x] Imagem de referência e 3 ROIs demo (C12, R8, U1)
- [x] Ferramenta de presença/ausência (template matching, diff, contornos)
- [x] Comparação com referência (diff map, overlay, percentual)
- [x] Ferramenta fictícia de IA (classificação, ativável/desativável)
- [x] Pipeline configurável com dependências entre ferramentas
- [x] Motor de regras separado
- [x] Alinhamento global da PCB
- [x] Trigger manual via interface
- [x] Simulador Modbus TCP com máquina de estados
- [x] Câmera simulada com imagens de pasta
- [x] Histórico de inspeções com rastreabilidade
- [x] Interface industrial responsiva (tema escuro)
- [x] WebSocket para eventos em tempo real
- [x] Testes unitários das ferramentas de visão

## Estrutura do Projeto

```
PCBVision/
├── backend/
│   ├── app/
│   │   ├── api/           # Endpoints REST + WebSocket
│   │   ├── core/          # Config, enums, segurança
│   │   ├── database/      # SQLAlchemy session
│   │   ├── models/        # Entidades PostgreSQL
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # Câmera, Modbus, Inspeção
│   │   ├── vision/        # Ferramentas, pipeline, regras
│   │   └── tests/         # Testes automatizados
│   ├── scripts/           # Seed demo
│   └── demo_data/         # Imagens de demonstração
├── frontend/
│   └── src/
│       ├── pages/         # Dashboard, Inspeção, Receitas, Modbus...
│       ├── components/    # UI industrial
│       └── services/      # API client
└── docker-compose.yml
```

## Receita Demo

A receita demo inclui 3 ROIs:

| ROI | Componente | Ferramentas |
|-----|-----------|-------------|
| C12 | Capacitor | Presença → Comparação → IA (desativada) |
| R8  | Resistor  | Presença → Comparação |
| U1  | CI        | Presença → Comparação → IA (ativada) |

## Modbus TCP

O simulador implementa a máquina de estados:

```
READY → TRIGGER → ACQUIRING → PROCESSING → RESULT_READY → WAITING_ACK → READY
```

Sinais configuráveis via coils e holding registers. Teste na tela Modbus ou via API:

```bash
curl -X POST http://localhost:8000/api/v1/modbus/trigger
curl -X POST http://localhost:8000/api/v1/modbus/ack
```

## Testes

```bash
cd backend
pytest app/tests/ -v
```

## Próximas Fases

- **Fase 2**: Modbus cliente real, heartbeat robusto, logs persistentes
- **Fase 3**: Medição, posição, cor, contornos, blobs, OCR, fiduciais
- **Fase 4**: Modelos ONNX reais, segmentação, anomalias, evidências
- **Fase 5**: Permissões completas, auditoria, relatórios, backup

## Licença

Projeto acadêmico/industrial — Mestrado.
