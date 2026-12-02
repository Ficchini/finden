# AGENTS.md — Convenções de Engenharia do FINDENHUB

> Regras persistentes deste repositório (carregadas automaticamente pelo Antigravity).

## Contexto do Produto & Arquitetura

- **Produto:** Marketplace corporativo B2B de eventos (PMEs e médias empresas, 20–300 pessoas). Piloto inicial: **Indaiatuba e Campinas (SP)**.
- **Documentos canônicos (leia antes de propor mudanças estruturais):**
  - [01-PRD.md](./01-PRD.md) · [02-RFC-arquitetura.md](./02-RFC-arquitetura.md)
  - [ADR-001 (Stack)](./adr/ADR-001-escolha-stack.md) · [ADR-002 (Web + PWA)](./adr/ADR-002-web-responsiva-pwa.md)
  - [03-AUDITORIA-simplicity-e-unslop.md](./03-AUDITORIA-simplicity-e-unslop.md)

## Convenções Obrigatórias

- **Idioma:** Português (Brasil) para documentação, mensagens ao usuário e comentários relevantes; código e símbolos em inglês claro.
- **Monolito Modular enxuto (`backend/`):**
  - Comece cada módulo de domínio em `backend/app/modules/<modulo>/` com **2 arquivos (`router.py` + `service.py`)**; só introduza camadas extras pela *Rule of Three*.
  - Mantenha a regra de negócio pura e testável via `Protocol` + dataclasses em `service.py`.
  - Valores monetários **sempre em centavos inteiros (`BIGINT`)** — nunca `float`.
- **Segurança & Privacidade:**
  - Sessão via JWT em cookie **`HttpOnly` + `SameSite=Lax`** (nunca `localStorage`).
  - Toda operação em recurso de usuário/fornecedor deve validar **ownership (anti-IDOR)** + testes automatizados.
  - Uploads de imagem devem validar **magic bytes** e respeitar limite de 5 MB e 10 fotos/fornecedor.
- **Frontend (`frontend/`):**
  - Chamadas à API sempre via `/api/v1/*` (proxy no `next.config.ts`) com `credentials: "include"`.
  - Manter interface minimalista e limpa (sem *AI slop*).

## Validação Obrigatória Antes de Concluir Qualquer Ticket

```bash
python3 -m unittest discover -s backend/tests -v
python3 -m compileall -q backend/app backend/alembic
node --test frontend/tests/frontend.test.mjs
```
