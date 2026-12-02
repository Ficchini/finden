# FINDENHUB — Marketplace Corporativo de Eventos (V1)

Plataforma para PMEs e médias empresas criarem briefings corporativos (20 a 300 pessoas), descobrirem fornecedores aprovados com score transparente e compararem propostas em um só lugar.  
**Região piloto V1:** Indaiatuba e Campinas (SP).

---

## Documentação de Produto & Arquitetura (Portfólio TPM + Arquiteto)

- [01-PRD.md](./01-PRD.md) — Problema, análise competitiva, métricas + guardrails, *Non-Goals*, requisitos e roadmap
- [02-RFC-arquitetura.md](./02-RFC-arquitetura.md) — Monolito Modular, *Back-of-the-Envelope*, modelo de dados, contratos, trade-offs e modos de falha
- [ADR-001 — Escolha da Stack](./adr/ADR-001-escolha-stack.md) · [ADR-002 — Web Responsiva + PWA](./adr/ADR-002-web-responsiva-pwa.md)
- [03-AUDITORIA-simplicity-e-unslop.md](./03-AUDITORIA-simplicity-e-unslop.md) — Auditoria anti-*over-engineering* (`simplicity-guard`) e revisão editorial (`unslop-editor`)
- [04-BACKLOG-fatia-1a.md](./04-BACKLOG-fatia-1a.md) — **Fatia 1A concluída (`T-01` a `T-08`)**
- [05-BACKLOG-fatia-1b.md](./05-BACKLOG-fatia-1b.md) — Próxima entrega: **Fatia 1B** (Pedidos de Orçamento, Propostas e Thread)

---

## Estrutura do Monorepo

```text
findenhub/
├── backend/                  # FastAPI (Python) — Monolito Modular (2 arquivos/módulo)
│   ├── alembic/              # Migrações versionadas (0001 + seed das 8 categorias)
│   ├── app/
│   │   ├── cli.py            # Bootstrap local (`init-db`) e criação segura de Admin (`create-admin`)
│   │   ├── models.py         # Schema relacional + constraints + valores em centavos (BIGINT)
│   │   └── modules/          # identity, catalog, admin, briefing_matching
│   └── tests/                # 22 testes unitários (stdlib unittest, zero deps)
├── frontend/                 # Next.js (TypeScript) — Web Responsiva + PWA + Proxy /api/*
│   ├── public/               # manifest.json + icon.svg (PWA instalável)
│   ├── src/app/              # /, /auth, /fornecedor, /admin, /briefing
│   └── tests/                # Testes nativos (`node --test`)
├── adr/                      # Architecture Decision Records
├── docker-compose.yml
└── .env.example
```

---

## Como Executar os Testes Agora (Zero Dependências Externas)

```bash
# Backend (22 testes: segurança Auth/JWT/scrypt, anti-IDOR, magic bytes, matching)
python3 -m unittest discover -s backend/tests -v

# Frontend (parser monetário BRL -> centavos e validação PWA)
node --test frontend/tests/frontend.test.mjs
```

---

## Como Rodar a Aplicação Completa

### Opção A — Com Docker (PostgreSQL 16 + FastAPI + Next.js)
```bash
cp .env.example .env
docker compose up --build

# Em outro terminal: aplicar migração inicial e criar o 1º Admin
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.cli create-admin --email admin@findenhub.com.br
```

### Opção B — Localmente sem Docker (Python venv + SQLite + Node 22)
```bash
# Terminal 1 — Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m app.cli init-db
python -m app.cli create-admin --email admin@findenhub.com.br
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```

- **Web / PWA:** `http://localhost:3000`
- **API OpenAPI (Swagger):** `http://localhost:8000/docs`
- **Healthcheck:** `http://localhost:8000/health`
