# Backlog Técnico — Fatia 1B (Transação Atômica da V1)

> **Escopo da Fatia 1B:** Fechar o núcleo do MVP do FINDENHUB — **Montagem do Evento/Orçamentador + Pedidos de Orçamento Idempotentes + Propostas Estruturadas + Comparação Lado a Lado + Thread de Mensagens + Notificação por E-mail**.  
> **Pré-requisito concluído:** Fatia 1A (`T-01` a `T-08`) — [04-BACKLOG-fatia-1a.md](./04-BACKLOG-fatia-1a.md)

---

## Ordem de Execução

```text
T-09 (Schema + Migração Alembic 0002: quote_requests, proposals, quote_messages)
  └──► T-10 (Máquina de Estados: quotes/state_machine.py + validade de proposta)
         └──► T-11 (Pedidos em Lote Idempotentes + Envio/Edição de Proposta pelo Fornecedor)
                ├──► T-12 (Comparação Lado a Lado + Aceite/Recusa + Orçamento + Thread anti-IDOR)
                └──► T-13 (Notificação Transacional por E-mail via BackgroundTasks)
                       └──► T-14 (Telas Frontend da Fatia 1B + Code Review Final da V1)
```

---

## Tickets Técnicos

### `T-09` — Schema & Migração Alembic `0002_fatia_1b_quotes`
- **Objetivo:** Adicionar as 3 tabelas do módulo `quotes` em `models.py` e criar a migração Alembic `0002`:
  - `quote_requests` com **`UNIQUE(project_id, vendor_id, category_id)`** (idempotência de solicitação);
  - `proposals` com **`UNIQUE(quote_request_id)`** (1 proposta ativa editável na V1) e `total_amount_cents` (`BIGINT`);
  - `quote_messages` indexada por `(quote_request_id, created_at)`.
- **DoD:** `alembic upgrade head` e `downgrade -1` executam limpos sem perda de integridade.

### `T-10` — Máquina de Estados Explícita (`quotes/state_machine.py`)
- **Objetivo:** Modelar e testar todas as transições permitidas e proibidas:
  - `sent` → `in_review` → `proposal_received` → `negotiating` → `accepted` | `rejected`;
  - Bloquear aceite de proposta expirada (`valid_until < today`) ou alteração após `accepted`/`rejected`.
- **DoD:** 100% das transições válidas e inválidas cobertas por testes unitários.

### `T-11` — Pedidos de Orçamento em Lote & Proposta Estruturada (`quotes/service.py` + `router.py`)
- **Objetivo:**
  - `POST /api/v1/projects/{id}/quote-requests` (contratante dispara pedidos para N fornecedores aprovados; reenvio do mesmo par retorna existente de forma idempotente);
  - `GET /api/v1/quotes/incoming` (fornecedor vê pedidos recebidos com resumo do briefing);
  - `PUT /api/v1/quote-requests/{id}/proposal` (fornecedor envia/atualiza proposta estruturada com valor em centavos, escopo e `valid_until`).
- **DoD:** Fornecedor nunca visualiza propostas de concorrentes (anti-IDOR testado); transições gravadas em `status_audit_logs`.

### `T-12` — Comparação Lado a Lado, Aceite/Recusa & Thread de Mensagens
- **Objetivo:**
  - `GET /api/v1/projects/{id}/budget-summary` (orçamento total vs. soma aceita vs. estimativa vs. pendentes de cotação);
  - `PATCH /api/v1/quote-requests/{id}/status` (contratante aceita/recusa ou move para negociação);
  - `GET/POST /api/v1/quote-requests/{id}/messages` (thread cronológica restrita às duas partes e Admin).
- **DoD:** Testes de ownership garantindo sigilo total da thread e das propostas entre fornecedores concorrentes.

### `T-13` — Notificações Transacionais por E-mail (`BackgroundTasks`)
- **Objetivo:** Disparar e-mail imediato (via Resend/Postmark quando `RESEND_API_KEY` configurada; log estruturado em dev) ao: (1) fornecedor receber novo pedido com resumo do briefing; (2) contratante receber proposta; (3) nova mensagem na thread.
- **DoD:** Timeout curto de 5s fora do caminho crítico HTTP (falha no provedor de e-mail nunca quebra a resposta `201`/`200` do usuário).

### `T-14` — Frontend da Fatia 1B + Auditoria Final da V1
- **Objetivo:** Implementar no Next.js:
  1. Botão **"Solicitar Orçamento"** nos cards do ranking (`/briefing`) + painel consolidado de orçamento do projeto;
  2. **Caixa de Pedidos do Fornecedor** (visualizar briefing + enviar proposta estruturada);
  3. **Comparador Lado a Lado** por categoria + botões `Aceitar`/`Recusar` + thread de mensagens;
  4. Revisão final com `code-reviewer-pro` + `simplicity-guard` fechando a **V1 completa (MVP)**.
