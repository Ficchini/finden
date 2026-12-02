# Backlog Técnico — Fatia 1A (FINDENHUB)

> **Escopo da Fatia 1A:** Auth & Perfis (`client`, `vendor`, `admin`) + Perfil de Fornecedor + Fila Admin de Aprovação + Briefing Guiado com Matching Determinístico (região piloto: **Indaiatuba e Campinas — SP**).  
> **Base:** [01-PRD.md](./01-PRD.md) · [02-RFC-arquitetura.md](./02-RFC-arquitetura.md) · [03-AUDITORIA-simplicity-e-unslop.md](./03-AUDITORIA-simplicity-e-unslop.md)

---

## Ordem de Execução (Dependências Respeitadas)

```text
T-01 (Monorepo + DB + Seed)
  ├──► T-02 (Identity: Auth Cookie HttpOnly + RBAC)
  │      ├──► T-03 (Catalog: Perfil & Serviços do Fornecedor)
  │      │      ├──► T-04 (Catalog: Upload Multipart de Fotos)
  │      │      └──► T-05 (Admin: Fila de Aprovação de Fornecedores)
  │      └──► T-06 (Briefing & Matching Determinístico)
  └──► T-07 (Frontend Next.js + Proxy /api/* + PWA + Fluxo E2E da Fatia 1A)
         └──► T-08 (Auditoria de Segurança, Testes & Code Review da Fatia 1A)
```

---

## Tickets Técnicos

### `T-01` — Bootstrap do Monorepo, Banco de Dados e Seed das 8 Categorias
- **Status:** 🟢 Inicializado nesta entrega
- **Módulo:** Infra / Core (`backend/`, `frontend/`, `docker-compose.yml`)
- **Objetivo:** Criar estrutura limpa do monorepo (2 arquivos por módulo: `router.py` + `service.py`), endpoint `GET /health`, schema inicial SQLAlchemy/Alembic e seed das 8 categorias corporativas oficiais (`Espaço`, `Gastronomia`, `Bebidas`, `Audiovisual`, `Decoração`, `Entretenimento`, `Segurança`, `Logística`).
- **Definition of Done (DoD):**
  - `GET /health` responde `200 OK` validando conexão com o banco;
  - Migração inicial sobe limpa e popula as 8 categorias de forma idempotente;
  - Proxy `/api/*` configurado no `next.config.ts` e `manifest.json` PWA ativo.

### `T-02` — Módulo `identity`: Cadastro, Login, Cookie `HttpOnly` e RBAC
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-01`
- **Objetivo:** Implementar `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` e `GET /api/v1/auth/me` com hash `Argon2id`/`bcrypt`, sessão via JWT em cookie `HttpOnly` + `SameSite=Lax`, e dependency injector `require_role(...)`.
- **DoD:**
  - Cadastro rejeita e-mail duplicado (`409`) e role inválida (`422`);
  - Usuário nunca consegue se auto-promover para `admin` via payload de cadastro;
  - Testes automatizados cobrem login válido, senha incorreta (`401`) e acesso negado por papel (`403`).

### `T-03` — Módulo `catalog`: Perfil Comercial & Serviços do Fornecedor
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-02`
- **Objetivo:** Implementar `GET/PUT /api/v1/vendors/me`, CRUD de serviços/pacotes (`price_min`, `price_max` em centavos `BIGINT`, `is_quote_only`) e vitrine pública `GET /api/v1/vendors/{id}`.
- **DoD:**
  - Fornecedor recém-criado nasce obrigatoriamente em `approval_status = 'pending'`;
  - Vitrine pública retorna `404` para fornecedores `pending`/`rejected` (exceto para o próprio dono ou Admin);
  - Validação garante `min_guests <= max_guests` e `price_min <= price_max`.

### `T-04` — Módulo `catalog`: Upload de Fotos (`multipart/form-data`)
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-03`
- **Objetivo:** Implementar `POST /api/v1/vendors/me/media` e `DELETE /api/v1/vendors/me/media/{media_id}` com validação server-side de MIME/magic bytes (`image/jpeg`, `image/png`, `image/webp`), limite de **5 MB** e máximo de **10 fotos** por fornecedor.
- **DoD:**
  - Storage abstraído em 1 função simples (disco local em dev, S3/R2 em produção);
  - Testes garantem rejeição de arquivo > 5 MB (`413`), extensão/MIME falso (`400`) e 11ª foto (`422`).

### `T-05` — Módulo `admin`: Fila de Aprovação de Fornecedores (1 Tela)
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-03`
- **Objetivo:** Implementar `GET /api/v1/admin/vendors?status=pending` e `PATCH /api/v1/admin/vendors/{id}/approval` (aprovar ou reprovar com `rejection_reason` obrigatório), registrando a ação em `status_audit_logs`.
- **DoD:**
  - Apenas usuários com role `admin` acessam as rotas (`403` para `client` e `vendor`);
  - Reprovação sem motivo retorna `422`;
  - Fornecedor aprovado passa imediatamente a aparecer no matching.

### `T-06` — Módulo `briefing_matching`: Briefing Corporativo + Motor de Score Determinístico
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-03`, `T-05`
- **Objetivo:** Persistir briefing (`POST /api/v1/projects`) e calcular ranking explicável (`GET /api/v1/projects/{id}/matches`) ponderando localização (30), capacidade (25), orçamento (25) e prioridades (20).
- **DoD:**
  - Nunca retorna fornecedores `pending` ou `rejected`;
  - Cada resultado inclui `score` (0–100), `match_reasons[]` e `mismatch_warnings[]`;
  - Preço `"sob consulta"` pontua de forma neutra sem quebrar o cálculo;
  - Testes unitários cobrem match perfeito, match parcial (ex.: fora da cidade ou acima do orçamento), `"sob consulta"` e ordenação.

### `T-07` — Frontend Web + PWA (Fluxo Ponta a Ponta da Fatia 1A)
- **Status:** 🟢 Implementado, testado e revisado (`code-reviewer-pro`)
- **Depende de:** `T-02` a `T-06`
- **Objetivo:** Implementar no Next.js (responsivo + PWA instalável) as telas mínimas da Fatia 1A:
  1. Login / Cadastro (Contratante ou Fornecedor);
  2. Formulário de perfil + serviços + fotos do Fornecedor;
  3. Tela única de aprovação do Admin;
  4. Briefing em etapas do Contratante + tela de resultados ranqueados com explicação do score.
- **DoD:**
  - Fluxo completo testado ponta a ponta no navegador (desktop e viewport mobile);
  - PWA reconhecido como instalável (`manifest.json` + ícones válidos).

### `T-08` — Revisão de Segurança, Testes e Code Review da Fatia 1A
- **Status:** 🟢 Concluído — Fatia 1A pronta para staging/piloto e entrada na [Fatia 1B](./05-BACKLOG-fatia-1b.md)
- **Depende de:** `T-07`
- **Objetivo:** Passar `code-reviewer-pro` + `simplicity-guard` no código real da Fatia 1A, garantindo testes de autorização/IDOR e documentação de execução no `README.md` do projeto.
- **DoD:**
  - 100% da suíte de testes passando;
  - Nenhum achado 🔴 Crítico aberto na revisão;
  - Fatia 1A pronta para deploy em ambiente de staging/piloto e início da **Fatia 1B** (Pedidos de Orçamento, Propostas e Thread).
