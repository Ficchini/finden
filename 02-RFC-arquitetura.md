# RFC-001 — Arquitetura da V1 do FINDENHUB (MVP Corporativo)

> **Status:** Revisado pós-auditoria (`simplicity-guard` + `unslop-editor`)  
> **Entrada:** [01-PRD.md](./01-PRD.md) · **Auditoria:** [03-AUDITORIA-simplicity-e-unslop.md](./03-AUDITORIA-simplicity-e-unslop.md)  
> **ADRs relacionados:** [ADR-001 (Stack)](./adr/ADR-001-escolha-stack.md) · [ADR-002 (Web Responsiva + PWA)](./adr/ADR-002-web-responsiva-pwa.md)

---

## 1. Resumo Executivo

A V1 do FINDENHUB será construída como um **Monolito Modular** composto por API REST em **Python (FastAPI)**, frontend Web responsivo com **PWA instalável** em **Next.js (TypeScript)**, banco de dados único **PostgreSQL** e armazenamento de fotos em **Object Storage (S3/Cloudflare R2)**.  
**Principal trade-off aceito:** escolhemos separar backend (Python) e frontend (TypeScript) para aproveitar a familiaridade prévia com Python, expor contratos OpenAPI explícitos e preparar evolução futura para IA/dados — aceitando manter 2 runtimes no monorepo em troca de maior clareza arquitetural.

---

## 2. Contexto & Requisitos Não-Funcionais (RNFs)

### Como chegamos aos números (*Back-of-the-Envelope Estimation*)
Para não projetar "no escuro", estimamos a carga do **Ano 1** com margem de segurança:
- **Demanda:** 2.000 projetos de eventos/mês ≈ **67 projetos/dia**.
- **Tráfego:** considerando 30 requisições HTTP por sessão e concentração em horário comercial (8h/dia), temos **< 1 req/s de média**. Aplicando um fator de pico de 20x (ex.: campanha de marketing), chegamos a **~20 req/s de pico**.
- **Banco de dados:** 500 fornecedores + 2.000 projetos/mês × 5 solicitações/projeto = ~120k linhas/ano nas tabelas principais → **< 1 GB/ano** no PostgreSQL.
- **Mídia (fotos):** 500 fornecedores × 10 fotos × 500 KB ≈ **2,5 GB** no Ano 1.

> **Conclusão arquitetural:** Um único backend + PostgreSQL gerenciado suporta facilmente 10x a 50x esse volume sem necessidade de microsserviços, cache distribuído ou filas complexas na V1.

### RNFs Quantificados (V1)
- **Escala:** até 500 fornecedores aprovados, 2.000 projetos/mês, picos de 20 req/s (margem confortável até ~200 req/s sem mudar arquitetura).
- **Latência:** p95 < 300ms para leitura/busca com matching; p95 < 500ms para envio de pedidos e propostas.
- **Disponibilidade & Consistência:** 99,5% (~3,6h/mês toleráveis em manutenção); **consistência forte (ACID)** para criação de pedidos, propostas e transições de status.
- **Segurança & LGPD:**
  - Senhas com `Argon2id` ou `bcrypt`;
  - Sessão via **JWT em cookie `HttpOnly` + `SameSite=Lax`** trafegando sob o mesmo domínio (proxy `/api/*` no Next.js → FastAPI, sem CORS cross-origin e sem token em `localStorage`);
  - Autorização baseada em papéis (**RBAC**: `client`, `vendor`, `admin`) + checagem de propriedade do recurso (**ownership**: fornecedor A nunca lê proposta do fornecedor B);
  - HTTPS obrigatório e logs estruturados sem PII (sem senhas, tokens ou corpo de propostas).
- **Orçamento de Infraestrutura:** teto alvo de **US\$ 20 a US\$ 50/mês** no MVP.

---

## 3. Arquitetura Proposta

### 3.1 Diagrama de Componentes (Monolito Modular)

```mermaid
flowchart LR
    U["Contratante / Fornecedor / Admin\n(Browser + PWA Instalável)"] -->|HTTPS / JSON| FE["Frontend Web\nNext.js (TypeScript) + Proxy /api/*"]
    FE -->|HTTP Interno / OpenAPI| API["Backend Monolito Modular\nFastAPI (Python)"]

    subgraph MODS["Módulos de Domínio (2 arquivos por módulo: router.py + service.py)"]
        M1["identity (Auth & RBAC)"]
        M2["catalog (Fornecedores & Serviços)"]
        M3["briefing_matching (Briefing & Score)"]
        M4["quotes (Projetos, Pedidos, Propostas & Thread)"]
        M5["admin (Aprovação de Fornecedores)"]
    end

    API --> MODS
    MODS -->|SQL / ACID| DB[("PostgreSQL\nFonte da Verdade")]
    M2 -->|Multipart <= 5MB| OBJ[("Object Storage\nS3 / R2 (Local em Dev)")]
    M4 -->|HTTP Async| MAIL["E-mail Transacional\n(Resend / Postmark)"]
```

> **Por que Monolito Modular enxuto?** Cada módulo começa com **2 arquivos (`router.py` + `service.py`)** + `models.py` compartilhado (e `state_machine.py` em `quotes`). Só adicionamos camadas extras (ex.: `repository.py`) se surgir reuso real (*Rule of Three*). Isso preserva fronteiras claras para acoplar os Módulos 2 e 3 sem pagar o custo operacional de microsserviços nem boilerplate prematuro.

### 3.2 Modelo de Dados & Fonte da Verdade (PostgreSQL)

Todas as entidades vivem no PostgreSQL como fonte única da verdade:

| Tabela Principal | Responsabilidade | Constraints Críticas |
| :--- | :--- | :--- |
| `users` | Contas de acesso (`id`, `email`, `password_hash`, `role`, `is_active`) | `UNIQUE(email)` |
| `vendors` | Perfil comercial (`user_id`, `company_name`, `city`, `state`, `min_guests`, `max_guests`, `approval_status`) | `approval_status IN ('pending','approved','rejected')` |
| `categories` / `vendor_services` | 8 categorias fixas via seed (`Espaço`, `Gastronomia`, `Bebidas`, `Audiovisual`, `Decoração`, `Entretenimento`, `Segurança`, `Logística`) + serviços/pacotes (`price_min`, `price_max`, `is_quote_only`) | FK para `vendors` e `categories` |
| `vendor_media` | Metadados das fotos (`object_key`, `sort_order`, `is_cover`) | Máximo de 10 fotos por fornecedor na V1 |
| `event_projects` | Briefing do contratante (`client_id`, `event_type`, `city`, `state`, `event_date`, `guest_count`, `total_budget`, `priorities_json`) | `guest_count > 0`, `total_budget >= 0` |
| `quote_requests` | Pedido de orçamento de um projeto para um fornecedor/categoria (`project_id`, `vendor_id`, `category_id`, `status`) | **`UNIQUE(project_id, vendor_id, category_id)`** (idempotência!) |
| `proposals` | Proposta ativa do fornecedor (`quote_request_id`, `total_amount`, `scope_summary`, `valid_until`) | **`UNIQUE(quote_request_id)`** (1 proposta ativa editável na V1) + valores em **centavos (`BIGINT`)** |
| `quote_messages` | Thread assíncrona vinculada à solicitação (`quote_request_id`, `sender_user_id`, `body`, `created_at`) | Índices em `(quote_request_id, created_at)` |
| `status_audit_logs` | Histórico imutável de transições de status de solicitações e aprovações | Append-only (`actor_id`, `from_status`, `to_status`, `created_at`) |

### 3.3 Motor de Matching Determinístico (V1)

Sem caixa-preta e sem custo de LLM: uma consulta SQL filtrada (`approval_status = 'approved'`) seguida de pontuação transparente em Python no módulo `briefing_matching`:
- **Filtros eliminatórios (*hard filters*):** fornecedor aprovado + atua na categoria solicitada.
- **Pontuação ponderada (0 a 100):**
  - Localização/área de atendimento (ex.: peso 30);
  - Capacidade de convidados compatível (`min_guests <= guests <= max_guests`, peso 25);
  - Faixa de preço dentro do orçamento estimado (peso 25; `"sob consulta"` recebe pontuação neutra com aviso explícito);
  - Aderência às prioridades marcadas pelo cliente no briefing (peso 20).
- **Explicabilidade obrigatória:** a API sempre devolve `score` + `match_reasons[]` (ex.: `["Atende 150 convidados", "Opera em Campinas/SP", "Faixa estimada dentro do orçamento"]`) e `mismatch_warnings[]`.

### 3.4 Contratos de API Principais (REST + OpenAPI)

- `POST /api/v1/auth/register` · `POST /api/v1/auth/login` · `POST /api/v1/auth/forgot-password`
- `GET/PUT /api/v1/vendors/me` · `POST /api/v1/vendors/me/media` *(upload direto `multipart/form-data`, ≤ 5 MB, JPEG/PNG/WebP)*
- `POST /api/v1/projects` *(cria briefing)* · `GET /api/v1/projects/{id}/matches` *(retorna ranking + motivos)*
- `POST /api/v1/projects/{id}/quote-requests` *(dispara pedidos de orçamento em lote, idempotente)*
- `POST /api/v1/quote-requests/{id}/proposals` *(fornecedor envia proposta)* · `PATCH /api/v1/quote-requests/{id}/status` *(máquina de estados validada)*
- `GET/POST /api/v1/quote-requests/{id}/messages` *(thread da negociação)*
- `GET /api/v1/admin/vendors?status=pending` · `PATCH /api/v1/admin/vendors/{id}/approval`

---

## 4. Alternativas Consideradas & Trade-offs

| Decisão | Alternativa A (Escolhida) | Alternativa B (Descartada na V1) | Trade-off Aceito | Reversibilidade |
| :--- | :--- | :--- | :--- | :--- |
| **Estilo Arquitetural** | **Monolito Modular** (1 deploy backend + 1 Postgres) | Microsserviços (Auth, Catalog, Quotes separados) | Deploy único acoplado no tempo, mas transações ACID nativas, zero latência inter-serviços e infra < US\$ 50/mês. | *Two-way door* (módulos isolados podem ser extraídos depois). |
| **Stack Tecnológica** | **FastAPI (Python) + Next.js (TS)** | Rust (Axum) ou Next.js Full-Stack | Ver análise completa em [ADR-001](./adr/ADR-001-escolha-stack.md). | *One-way door* (alto custo de reescrita após V1). |
| **Busca & Matching** | **PostgreSQL + Score determinístico em código** | Elasticsearch / OpenSearch + LLM | Sem busca semântica na V1, mas zero infra extra, custo zero de tokens e score 100% explicável. | *Two-way door* (função `score_vendors()` isolada). |
| **Upload de Fotos** | **Multipart direto no FastAPI → S3/R2 (≤ 5 MB)** | Presigned URL em 3 passos com CORS | Usa memória do backend durante o upload (irrelevante a < 20 req/s), mas elimina CORS no bucket, callback e limpeza de arquivos órfãos. | *Two-way door* (migrar para Presigned URL se adicionar vídeos na V3). |
| **Mobile** | **Web Responsiva + PWA instalável (online-only)** | App React Native ou PWA Offline-First | Ver análise completa em [ADR-002](./adr/ADR-002-web-responsiva-pwa.md). | *Two-way door*. |

---

## 5. Modos de Falha, Segurança & Operação

### 5.1 Modos de Falha (*Failure Modes*)
| Falha Possível | Impacto | Mitigação na V1 |
| :--- | :--- | :--- |
| **Clique duplo / retry de rede ao pedir orçamento** | Fornecedor recebe 2 pedidos idênticos | Constraint `UNIQUE(project_id, vendor_id, category_id)` no Postgres + resposta idempotente (`200/201`). |
| **Serviço de e-mail lento ou fora do ar** | Travar a requisição HTTP do usuário | Envio via `BackgroundTasks` do FastAPI com timeout de 5s; log estruturado do erro e retry/auditoria delegados ao painel nativo do provedor (Resend/Postmark). |
| **Transição de status inválida** (ex.: aceitar proposta expirada ou já recusada) | Inconsistência comercial | Máquina de estados explícita no domínio (`quotes/state_machine.py`) + validação de `valid_until >= today`. |
| **Acesso indevido a proposta de concorrente (IDOR)** | Vazamento grave de dados comerciais | Checagem obrigatória de `ownership` na camada de serviço (`client_id == user.id OR vendor_id == user.vendor_id`), coberta por testes automatizados de autorização. |
| **Upload de arquivos maliciosos ou gigantes** | Abuso de storage/custo | Validação server-side de magic bytes/MIME (`image/jpeg`, `image/png`, `image/webp`), limite de 5 MB por arquivo e máximo de 10 fotos por fornecedor. |

### 5.2 Observabilidade Mínima (Pragmática)
- **Logs estruturados em JSON** no FastAPI com `request_id`, `user_id` (sem PII) e `latency_ms`.
- **Healthcheck** (`GET /health`) validando conectividade com PostgreSQL.
- **Monitoramento de erros:** Sentry (tier gratuito) no backend e frontend.
- **Métricas de negócio (SQL/view simples no Admin):** pedidos/semana, tempo mediano até 1ª proposta e taxa de aceite.

### 5.3 Migrações, Rollout & Rollback
- **Banco de dados:** migrações versionadas com **Alembic** seguindo regra *expand-and-contract* (mudanças backward-compatible antes de remover colunas).
- **Deploy:** containers Docker simples em PaaS gerenciado (ex.: Railway, Render ou Fly.io) + PostgreSQL gerenciado com backups diários automáticos.
- **Rollback:** reverter imagem/deploy anterior em < 5 minutos via PaaS (sem perda de dados graças a migrações compatíveis).
