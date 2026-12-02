# ADR-001: Escolha da Stack Tecnológica da V1 (Python FastAPI + Next.js + PostgreSQL)

- **Status:** Proposto
- **Data:** 2026-12-01
- **Tipo de Porta:** *One-way door* (reescrever backend/frontend depois tem alto custo)

---

## Contexto

O FINDENHUB começa do zero (sem legado obrigatório em Laravel) e será construído por **1 desenvolvedor apoiado por agentes de IA**, com dois objetivos simultâneos:
1. Lançar a V1 modular rapidamente com baixa complexidade operacional (< US\$ 50/mês de infra, carga esperada < 20 req/s no Ano 1).
2. Construir um **portfólio sólido de TPM e Arquiteto de Software** para o mercado.

O autor teve exposição a diversas linguagens (C, Java/Spring, JS, Laravel), sendo **Python** a linguagem estudada com maior profundidade até o momento, e cogitou inicialmente **Rust** pela robustez e performance.

---

## Decisão

Decidimos usar **Python (FastAPI + SQLAlchemy/Alembic + Pydantic)** no backend, **Next.js (TypeScript + Tailwind CSS)** no frontend Web/PWA e **PostgreSQL** como banco de dados único, organizados em um **monorepo** com deploy simples via containers.

---

## Alternativas Descartadas

### 1. Rust (Axum + SQLx) + Frontend Web
- **Descartada porque:** embora Rust ofereça performance superior e uso mínimo de memória, o FINDENHUB é um marketplace **I/O-bound (CRUD + consultas relacionais + e-mails)** com pico projetado < 20 req/s. O custo de curva de aprendizado (*borrow checker*, tempos de compilação, ecossistema web menos "baterias inclusas") atrasaria a entrega do MVP e desviaria o foco do aprendizado de **Produto & Arquitetura** para briga com compilador — sem benefício perceptível ao usuário final.

### 2. Monolito Full-Stack em TypeScript (Next.js App Router + Drizzle/Prisma)
- **Descartada por enquanto porque:** apesar de ser a opção mais simples operacionalmente (1 linguagem e 1 deploy), o autor tem maior base em **Python** e deseja exercitar fronteiras arquiteturais explícitas (API REST tipada + OpenAPI + camadas de domínio desacopladas da UI) — além de Python ser o ecossistema padrão caso o produto incorpore recursos de IA/análise de dados na V2/V3. *(Nota: esta alternativa deve ser reavaliada na auditoria do `simplicity-guard` caso o overhead de 2 linguagens atrase a V1.)*

### 3. Laravel 11 + Breeze (PHP)
- **Descartada porque:** o autor não deseja investir carreira em PHP/Laravel neste momento, e não há código legado aproveitável que justifique manter essa escolha.

---

## Consequências

- **Positivas:**
  - Aproveita a base prévia em **Python**;
  - Documentação **OpenAPI/Swagger** gerada automaticamente pelo FastAPI (ótimo contrato para agentes de IA gerarem o cliente TypeScript do frontend sem divergência de tipos);
  - Arquitetura de mercado amplamente reconhecida em portfólios (Python + React/Next.js + Postgres);
  - Base pronta para evoluir matching ou recursos de IA na V2/V3 sem trocar de linguagem.
- **Negativas / Dívida aceita:**
  - Necessidade de manter **2 ambientes/linguagens** (Python + TypeScript) e 2 containers no deploy (API + Frontend). A complexidade de CORS e cookies cross-origin é eliminada usando **proxy `/api/*` no Next.js** (mesmo domínio para o navegador) e geração automática de tipos TypeScript a partir do `openapi.json`.
- **Gatilho de Revisão:**
  - Se o custo de sincronizar 2 runtimes travar a entrega da Fatia 1A em mais de 2 semanas, simplificar para monolito único (Next.js full-stack ou Django/HTMX).
  - Se algum componente futuro (ex.: motor de cálculo em tempo real sob altíssima carga > 1.000 req/s) realmente virar gargalo de CPU comprovado por profiling, extrair apenas esse serviço pontual em Go ou Rust.
