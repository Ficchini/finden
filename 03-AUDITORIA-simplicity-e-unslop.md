# Auditoria de Rigor — FINDENHUB (Estágios 3 & 4)

> **Skills aplicadas:** `simplicity-guard` (filosofia *ponytail*) + `unslop-editor`  
> **Documentos auditados:** [01-PRD.md](./01-PRD.md), [02-RFC-arquitetura.md](./02-RFC-arquitetura.md), [ADR-001](./adr/ADR-001-escolha-stack.md), [ADR-002](./adr/ADR-002-web-responsiva-pwa.md)

---

## Parte 1 — Auditoria `simplicity-guard` (Escada de 7 Degraus)

### O que foi cortado ou simplificado

| Item Auditado | Classificação | Degrau da Escada | Antes (Complexidade Acidental) | Depois (Versão Enxuta V1) |
| :--- | :--- | :--- | :--- | :--- |
| **CRUD Admin de Categorias** | ✂️ Deletar agora | Degrau 1 (YAGNI) | Tela + endpoints CRUD completos para gerenciar ~8 categorias que quase nunca mudam. | **Seed versionado em migração Alembic** com as 8 categorias oficiais corporativas. O Admin V1 foca em **1 única tela**: aprovar/reprovar fornecedores pendentes. |
| **Tabela `notification_logs` + worker de retry** | 🔁 Substituir por nativo | Degrau 4 (Plataforma) | Criar tabela de fila/logs e rotina de reenvio manual de e-mails no backend. | Usar o **dashboard e retry nativos do provedor transacional (Resend/Postmark)** + log estruturado de erro se a chamada falhar. |
| **Upload via Presigned URL (3 passos + CORS + limpeza de órfãos)** | 🔁 Simplificar | Degrau 6 (Direto) | Fluxo de 3 requisições (pedir URL → PUT direto com CORS no bucket → confirmar callback no DB) para fotos pequenas (< 5 MB) com pico de 20 req/s. | **`POST /api/v1/vendors/me/media` via `multipart/form-data`** validando MIME/tamanho no FastAPI e gravando no S3/R2 (ou disco local em dev). Presigned URL só entra se houver upload de vídeos na V3. |
| **4 camadas por módulo (`domain/`, `service/`, `repository/`, `router/`)** | ✂️ Cortar boilerplate | Degrau 6 (Direto) | 20+ arquivos vazios de indireção antes da primeira regra de negócio. | **2 arquivos por módulo (`router.py` + `service.py`)** + `models.py` compartilhado e `state_machine.py` no módulo `quotes`. Criar `repository.py` só pela *Rule of Three*. |
| **Versionamento de propostas (`version`)** | 📦 Adiar para V2 | Degrau 1 (YAGNI) | Histórico/diff de versões de proposta na V1. | **1 proposta ativa por `quote_request`** (editável enquanto status ≠ `Aceita`/`Recusada`). |
| **CORS + Auth entre 2 domínios (FastAPI + Next.js)** | 🔁 Simplificar | Degrau 4 (Plataforma) | Configurar CORS, CSRF cross-origin e cookies entre dois domínios distintos. | **Proxy/rewrite no Next.js (`/api/*` → FastAPI)** no mesmo domínio para o navegador, eliminando CORS e simplificando cookies `HttpOnly`. |

### O que foi PRESERVADO explicitamente (Complexidade Essencial)
- `UNIQUE(project_id, vendor_id, category_id)` → evita pedidos duplicados (idempotência barata e crítica).
- Valores monetários em **centavos (`BIGINT`)** → evita bugs financeiros de ponto flutuante.
- **Checagem de *ownership* (anti-IDOR)** + testes de autorização → proteção de sigilo comercial entre fornecedores.
- **Máquina de estados explícita** para `quote_requests` → impede transições ilegais (ex.: aceitar proposta expirada).
- **Matching determinístico explicável** → zero custo de LLM/Elasticsearch e alta confiança do comprador.
- **Tabela `status_audit_logs`** → mantida enxuta (1 `INSERT` na mesma transação), porque custa ~10 linhas e agrega alto valor de governança/portfólio.

### Economia Quantificada na V1
- **-2 fluxos completos** removidos (CRUD de categorias e Presigned URL + callback/órfãos);
- **-1 tabela + worker** removidos (`notification_logs` + reenvio);
- **~50% menos arquivos de boilerplate** na estrutura inicial do backend;
- **Zero configuração de CORS cross-origin** graças ao proxy `/api/*` no Next.js.

---

## Parte 2 — Revisão `unslop-editor` (Clareza & Rigor)

### Vícios detectados e corrigidos nos documentos
1. **Lacunas disfarçadas de certeza:** faltava explicitar a região-piloto da V1 e a lista exata das categorias corporativas → região-piloto definida como **Indaiatuba e Campinas (SP)** no PRD e lista fechada das 8 categorias iniciais registrada no PRD e na RFC.
2. **Adjetivos vagos substituídos por fatos:** termos como *"ganho massivo"*, *"baixo custo"*, *"rápido"* e *"enxuta"* nos documentos foram trocados por limites mensuráveis (ex.: *"< US\$ 50/mês"*, *"1 tela"*, *"2 arquivos por módulo"*, *"p95 < 300ms"*).
3. **Decisão de sessão/autenticação fechada:** a RFC mencionava auth de forma genérica → especificado **JWT em cookie `HttpOnly` + `SameSite=Lax`** trafegando via proxy `/api/*` do Next.js (mais seguro contra XSS que `localStorage`).
4. **Enxugamento de texto:** frases introdutórias redundantes e repetições entre PRD e RFC foram cortadas para leitura direta.
