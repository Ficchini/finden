# PRD — FINDENHUB (V1 / MVP Corporativo)

> **Status:** Validado e auditado (`simplicity-guard` + `unslop-editor`)  
> **Público-alvo V1:** PMEs e médias empresas (eventos corporativos de 20 a 300 pessoas) na **Região Metropolitana de Campinas — piloto inicial em Indaiatuba e Campinas (SP)**  
> **Modelo de execução:** Desenvolvimento modular incremental (1 pessoa + agentes de IA)

---

## 1. Contexto & Problema

- **Quem sofre a dor:**
  - **Contratantes (PMEs e médias empresas):** profissionais de RH, Marketing, Administrativo ou sócios que organizam eventos corporativos (convenções, treinamentos, lançamentos, confraternizações de 20–300 pessoas) sem agência dedicada.
  - **Fornecedores:** espaços, buffets, empresas de audiovisual, decoração e logística que dependem de indicação e Instagram, e perdem oportunidades em conversas soltas de WhatsApp/e-mail.
- **Qual é a dor hoje:**
  - Contratantes gastam dias pesquisando fornecedores dispersos, repetindo o mesmo briefing para cada um e tentando comparar orçamentos em formatos incompatíveis (PDF, texto de WhatsApp, planilha).
  - Fornecedores recebem pedidos incompletos ("quanto custa um buffet?"), desperdiçam tempo qualificando leads frios e não têm controle centralizado das propostas enviadas.
- **Custo de não fazer nada:**
  - Eventos atrasados ou acima do orçamento para o contratante; perda de vendas e retrabalho comercial para o fornecedor.

---

## 2. Objetivo & Métricas de Sucesso

- **Objetivo em 1 frase:** Permitir que uma empresa crie um briefing corporativo estruturado, descubra fornecedores compatíveis com suas prioridades e receba/compare propostas padronizadas em um só lugar.
- **Métricas primárias (V1 — validação de liquidez e valor):**
  1. **Taxa de resposta útil:** ≥ 60% dos projetos com briefing concluído recebem **≥ 2 propostas estruturadas em até 48h**.
  2. **Tempo até a primeira proposta:** mediana < 24h entre envio do pedido de orçamento e primeira proposta recebida.
  3. **Taxa de conversão de proposta:** ≥ 20% dos projetos que recebem ≥ 2 propostas marcam ao menos 1 proposta como **Aceita**.
- **Contra-métricas (*Guardrails*):**
  - Taxa de abandono durante o briefing guiado < 40%.
  - Taxa de fornecedores aprovados que nunca respondem a pedidos em 7 dias < 25%.
  - Zero vazamento de dados de contato/propostas de um fornecedor para concorrentes.

---

## 3. Escopo (In-Scope) vs. Fora de Escopo (Non-Goals)

### In-Scope — Módulo 1 (MVP / V1)
- **Contas e papéis:** cadastro, login, recuperação de senha e autorização por perfil (`Contratante`, `Fornecedor`, `Admin`).
- **Vitrine do Fornecedor (essencial):** perfil comercial público com dados da empresa, categorias de atuação, cidade/área de atendimento, capacidade (mín/máx convidados), serviços/pacotes com preço estimado ou "sob consulta" e galeria de fotos.
- **Curadoria Admin (1 tela na V1):** fila para aprovar/reprovar cadastro de fornecedores pendentes. As 8 categorias oficiais da V1 (`Espaço`, `Gastronomia`, `Bebidas`, `Audiovisual`, `Decoração`, `Entretenimento`, `Segurança`, `Logística`) nascem pré-cadastradas via seed.
- **Briefing Guiado + Matching Determinístico:** formulário em etapas (tipo de evento, data/período, cidade/UF, nº de convidados, orçamento total, categorias desejadas e prioridades) com ranking transparente de compatibilidade (ex.: *"92% compatível: atende 150 pessoas, cobre a região, dentro da faixa de orçamento"*).
- **Projeto de Evento & Orçamentador simples:** seleção/substituição de fornecedores no projeto, visão consolidada do orçamento estimado vs. orçamento total e valores pendentes de cotação.
- **Interação de Cotação & Propostas (coração da V1):**
  - Envio de **Pedido de Orçamento padronizado** (puxando dados do briefing) para os fornecedores escolhidos;
  - Painel do fornecedor para visualizar pedidos recebidos e enviar **Proposta estruturada** (valor total, itens inclusos, validade, observações);
  - Comparação lado a lado de propostas pelo contratante;
  - Ciclo de status: `Solicitação enviada` → `Em análise` → `Proposta recebida` → `Em negociação` → `Aceita` / `Recusada`;
  - Troca de mensagens assíncrona (thread de comentários vinculada à solicitação).

### Non-Goals — Explicitamente FORA da V1 (e por quê)
- **Intermediação financeira, split de pagamento ou Nota Fiscal única:** *Motivo:* alta complexidade fiscal/regulatória (modelo da `celebrar.com.br` exige operação financeira dedicada); a V1 valida a interação de orçamento/proposta primeiro.
- **Planos de assinatura pagos e Ads/impulsionamento:** *Motivo:* só faz sentido cobrar destaque ou assinatura após validar volume real de pedidos e propostas (vai para V2/V3).
- **ERP operacional de 6 fases (preparação, montagem, desmontagem, cronograma):** *Motivo:* é um segundo produto completo; entra apenas no Módulo 3 após validar aquisição e fechamento.
- **Upload/streaming nativo de vídeos e gestão de patrocinadores:** *Motivo:* alto custo de storage/transcodificação sem impacto direto na conversão do MVP (se necessário, usar link externo YouTube/Vimeo depois).
- **Chat em tempo real (WebSocket), notificações push complexas e recomendação por IA generativa:** *Motivo:* uma thread assíncrona com notificação por e-mail e matching determinístico auditável resolvem 100% da dor da V1 com uma fração da complexidade.
- **Eventos sociais/B2C (casamentos, festas infantis):** *Motivo:* dilui oferta e demanda; foco total no nicho corporativo para atingir liquidez mais rápido.

---

## 4. Requisitos Funcionais & Critérios de Aceitação (V1)

- **RF-01 — Autenticação e Perfis (`Contratante`, `Fornecedor`, `Admin`):**
  - *Critério de aceitação:* Dado um novo usuário, quando conclui cadastro escolhendo perfil Contratante ou Fornecedor, então acessa apenas as rotas e dados permitidos ao seu papel.
  - *Edge case:* Fornecedor recém-cadastrado entra em status `Pendente de aprovação` e não aparece nos resultados de busca até aprovação do Admin.

- **RF-02 — Cadastro de Perfil e Serviços do Fornecedor:**
  - *Critério de aceitação:* Dado um fornecedor autenticado, quando cadastra empresa, cidade/região, categorias, capacidade (mín/máx pessoas), ao menos 1 serviço/pacote e fotos, então sua página pública exibe esses dados e fica elegível para aprovação/matching.
  - *Edge case:* Preço opcional ("sob consulta") deve ser sinalizado claramente nos resultados sem distorcer o cálculo do orçamento estimado.

- **RF-03 — Briefing Guiado e Matching Determinístico:**
  - *Critério de aceitação:* Dado um contratante preenchendo o briefing (tipo de evento corporativo, data, cidade/UF, nº de convidados, orçamento total, categorias necessárias e pesos de prioridade), quando submete o briefing, então o sistema retorna fornecedores aprovados ordenados por pontuação de compatibilidade (0–100%) acompanhada dos motivos objetivos do score.
  - *Edge case:* Quando nenhum fornecedor atender todos os critérios, exibir resultados parciais indicando claramente qual critério divergiu (ex.: *"fora da cidade selecionada"* ou *"acima da faixa estimada"*).

- **RF-04 — Montagem do Projeto de Evento e Orçamento:**
  - *Critério de aceitação:* Dado um projeto criado a partir do briefing, quando o contratante adiciona, substitui ou remove fornecedores por categoria, então o painel recalcula imediatamente o total estimado, o saldo restante do orçamento e a lista de itens "pendentes de cotação".

- **RF-05 — Fluxo de Pedido de Orçamento e Proposta Estruturada:**
  - *Critério de aceitação:* Dado um contratante com fornecedores selecionados no projeto, quando dispara o pedido de orçamento, então cada fornecedor recebe uma solicitação contendo o resumo do briefing em seu painel; ao enviar uma proposta (valor, escopo, validade), o status muda para `Proposta recebida` e o contratante consegue comparar propostas lado a lado na mesma categoria e marcar `Aceita` ou `Recusada`.
  - *Edge case:* Evitar envio duplicado de pedido para o mesmo fornecedor na mesma categoria do mesmo projeto (idempotência de solicitação); proposta expirada exibe alerta visual antes do aceite.

- **RF-06 — Thread de Mensagens por Solicitação:**
  - *Critério de aceitação:* Dado uma solicitação de orçamento ativa, quando contratante ou fornecedor envia uma mensagem na thread da solicitação, então a mensagem fica registrada em ordem cronológica, visível apenas às duas partes (e Admin em caso de moderação), e dispara notificação por e-mail para a outra parte.

- **RF-07 — Painel Administrativo (1 tela na V1):**
  - *Critério de aceitação:* Dado um Admin autenticado, quando acessa a fila de fornecedores com status `pending`, então pode aprovar ou reprovar (com motivo obrigatório) cada cadastro, atualizando imediatamente a elegibilidade no matching.

---

## 5. Restrições & Dependências Conhecidas

- **Time e operação:** 1 desenvolvedor apoiado por agentes de IA — toda decisão técnica deve maximizar velocidade de entrega, facilidade de manutenção e baixa sobrecarga operacional.
- **Stack em aberto:** o projeto começa do zero (Laravel 11 não é obrigatório); a definição de linguagem/framework será formalizada em ADR no Estágio 2 (incluindo avaliação objetiva de **Rust vs. alternativas**).
- **Segurança & LGPD:** dados de contato corporativo e propostas comerciais são privados entre as partes envolvidas; senhas com hash forte e trilha básica de auditoria de status de propostas.
- **Dependências externas mínimas na V1:** serviço transacional de e-mail (para alertas de novos pedidos/propostas/mensagens) e storage de objetos para fotos dos fornecedores.

---

## 6. Roadmap Modular (Fatias Verticais)

- **Fatia 1A (Núcleo do Marketplace — M1):** Auth/Perfis + Perfil de Fornecedor + Aprovação Admin + Busca/Briefing com Matching Determinístico. *(Já permite validar oferta e descoberta.)*
- **Fatia 1B (Transação Atômica — M1):** Projeto de Evento + Orçamentador + Pedido de Orçamento + Proposta Estruturada + Comparação + Thread de Mensagens + Notificação por e-mail. *(Fecha o MVP completo da V1.)*
- **Módulo 2 (V2 — Retenção & Monetização):** Avaliações pós-evento, agenda de disponibilidade do fornecedor e planos de assinatura mensal (modelo recorrente validado após tração inicial).
- **Módulo 3 (V3 — Expansão Operacional & Mídia):** Gestão operacional em 6 fases, vídeos/portfólio avançado e módulo de anúncios/impulsionamento (Ads).

---

## 7. Riscos & Premissas a Validar

| Risco / Premissa | Impacto | Mitigação |
| :--- | :--- | :--- |
| **Frio de dois lados (sem fornecedores na região do cliente)** | Crítico | Iniciar captação manual/curada de 20–30 fornecedores locais em **Indaiatuba e Campinas (SP)** (polo industrial, hotéis/resorts próximos a Viracopos e empresas locais) antes de abrir aquisição de contratantes. |
| **Fornecedores demorarem para responder propostas** | Alto | Enviar alerta imediato por e-mail com resumo completo do briefing (lead já qualificado reduz atrito) e medir tempo de resposta. |
| **Desintermediação precoce (fecham fora antes de avaliar)** | Médio | Na V1 isso é aceitável (não cobramos comissão); o valor para o contratante voltar é a comparação organizada + histórico para o próximo evento. |
| **Matching parecer "caixa-preta"** | Médio | Exibir explicitamente os critérios que compuseram o score de compatibilidade. |
