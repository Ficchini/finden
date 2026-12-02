# ADR-002: Estratégia Mobile na V1 — Web Responsiva + PWA Instalável (Online-Only)

- **Status:** Proposto
- **Data:** 2026-12-01
- **Tipo de Porta:** *Two-way door* (fácil evoluir para app nativo/wrapper depois, pois a API REST é desacoplada)

---

## Contexto

Contratantes corporativos (RH, Marketing, Administrativo) normalmente preenchem briefings e comparam propostas no **desktop** durante o expediente. Já fornecedores (donos de buffet, espaços, audiovisual) frequentemente operam em campo e respondem orçamentos pelo **celular**.  
Um aplicativo mobile nativo seria um diferencial percebido, mas publicar e manter iOS + Android desde o dia 1 multiplica esforço de desenvolvimento, testes e aprovação em lojas.

---

## Decisão

Decidimos entregar a V1 como **aplicação Web mobile-first responsiva** com **PWA instalável básico** (`manifest.json`, ícones, splash screen e display `standalone`), operando estritamente em modo **online-only** (sem cache offline de dados transacionais na V1).

---

## Alternativas Descartadas

### 1. App Mobile Nativo ou React Native na V1
- **Descartada porque:** dobra o esforço de UI/builds, exige contas e revisão na App Store / Play Store e atrasa o aprendizado de produto. Como o backend já expõe uma API REST limpa, um app React Native/Expo pode ser adicionado na V2 sem refazer o backend.

### 2. PWA Offline-First (Service Worker com cache local e sincronização)
- **Descartada porque:** cotações, status de propostas e mensagens são dados colaborativos em tempo real; gerenciar conflitos de sincronização offline e invalidação de cache no Service Worker gera bugs sutis sem benefício real para o fluxo corporativo.

---

## Consequências

- **Positivas:**
  - Custo quase zero (~2 horas de configuração) para oferecer sensação de "app na tela inicial" para fornecedores no celular;
  - Atualizações instantâneas sem depender de aprovação de lojas;
  - Único código de frontend atendendo desktop e mobile.
- **Negativas / Dívida aceita:**
  - Sem presença nas lojas (App Store / Google Play) na V1;
  - Notificações push nativas no iOS via Web Push têm adoção menor que push nativo (mitigado na V1 usando **e-mail transacional imediato** com link direto para a solicitação).
- **Gatilho de Revisão:**
  - Quando > 40% das respostas de fornecedores vierem do mobile **e** pesquisa com fornecedores ativos apontar falta de notificação push nativa como causa real de atraso nas propostas (> 24h).
