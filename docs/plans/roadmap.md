# Roadmap e ideias

Status: rascunho, a priorizar
Criado em: 2026-12-02

Ideias em aberto para o produto e a operação. Nada aqui está decidido; cada item vira plano próprio (com status e critérios de aceite) quando for priorizado.

## Operação

### Log universal com Logfire

> **Feito (2026-12-02)** nos quatro serviços; só envia com `LOGFIRE_TOKEN`. Falta: criar o projeto no Logfire, pôr o token nos deploys e propagar o trace entre serviços (hoje cada serviço tem o seu). Cuidados que valem para qualquer instrumentação nova: o Logfire **não** faz scrubbing de `http.target`/`http.url` nem da mensagem do span, então ids na URL são mascarados num hook no início do span; no httpx, o hook síncrono não roda no `AsyncClient`.

Um só lugar para logs, traces e métricas de todos os serviços.

- **agents:** `logfire.instrument_pydantic_ai()`, `instrument_fastapi()` e `instrument_httpx()`. O Pydantic AI é da mesma empresa do Logfire e já sai com cada chamada ao modelo, tokens e custo.
- **channels:** `instrument_fastapi()` e `instrument_httpx()` nos dois gateways.
- **core-api:** `instrument_django()` e o Postgres via `instrument_psycopg()`.
- **Um trace por mensagem**, do webhook ao tutor e de volta, propagando o contexto entre os serviços.
- **Regra do AGENTS.md vale aqui:** nunca logar tokens, chatId completo nem áudio. Configurar o scrubbing do Logfire e mascarar o id do aluno antes de enviar.
- Token do Logfire só por variável de ambiente.

### Riscos conferidos no código (2026-12-02)

Resolvido: áudio lido inteiro antes do limite de 10 MB (sotaque-agents `5d78af5`: a rota lê no máximo o limite + 1 byte).

| Risco | Onde | O que fazer |
|---|---|---|
| Dedup do WhatsApp em memória. O gateway responde 200 antes de processar, então reenvio de mensagem já confirmada é raro; o risco real é ter mais de uma instância, cada uma com sua memória | `sotaque-channels/whatsapp-gateway/src/whatsapp_gateway/dedup.py` | Decidir junto com a reescrita em Go: id da mensagem como chave de idempotência gravada no Postgres do agents (sem infra nova) ou Redis com TTL. Até lá, uma instância só |

### Gateways em Go

Reescrever o `sotaque-channels` em Go. Não é por desempenho (o tempo de cada mensagem é a espera pelo modelo): é por ser o serviço mais simples, com contrato claro e baixo risco, bom para ter uma segunda linguagem no projeto. Binário pequeno, sobe rápido, barato de hospedar.

1. Gerar o OpenAPI do agents e tratá-lo como contrato, com teste que falha se ele mudar (hoje os gateways compartilham os modelos Pydantic).
2. Resolver a dedup e a fila no desenho antes de escrever código; trocar de linguagem não resolve a dedup em memória.
3. Começar pelo gateway do Telegram, comparar com o atual e só depois o do WhatsApp.

## Produto

Piloto pessoal sugerido: **francês, com objetivo DELF B2** e C1 como horizonte.

### Jornada vertical primeiro

Conta → idioma e objetivo → conversa por texto → correção → guardar um cartão → revisar no app. Uma jornada de ponta a ponta em francês antes de abrir frentes novas.

### Ideias

- **Conteúdo real como ponto de partida:** vídeo, podcast ou música de um tema que o aluno gosta vira compreensão, expressões salvas, conversa, redação e revisão. Aproveitar o `/criadores` do agents. Dificuldade sempre como estimativa.
- **Memória de dificuldades:** o app registra o que o aluno erra com frequência, mostra e deixa editar ("você tem errado o passado; quer praticar 5 minutos?").
- **Redação e foto do papel:** tema, escrita no papel ou no app, foto, transcrição que o aluno confere antes da correção, feedback por critério, reescrita.
- **Voz ao vivo:** primeira versão no ar (OpenAI Realtime, chave efêmera pelo agent-api, interrupção e legenda no app). As falas da chamada entram como `ChatMessage`, contam no progresso, emitem `live_call` e são corrigidas no fim (até 3 erros, que viram cartão) (2026-12-04). Falta: mostrar a correção na tela da chamada; hoje ela aparece no histórico e na revisão.
- **Shadowing:** ouvir e repetir. Sem nota de pronúncia enquanto não houver ferramenta que meça pronúncia; a transcrição não mede.
- **Cartões com contexto:** guardar a frase onde a palavra apareceu. Manter o Leitner atual; registrar respostas para avaliar FSRS depois.
- **Progresso por habilidade:** leitura, escuta, escrita e fala, com amostras antigas para comparar a evolução.
- **Sessão pelo tempo disponível:** por exemplo, 30 minutos = revisão, conteúdo, conversa e escrita.
- **Provas:** cada prova com sua configuração; treino com dicas separado do simulado. Nota de IA é estimativa, não certificação.

### Antes de abrir para mais gente

- Processamento do chat recuperável (ver riscos acima).
- E-mail, recuperação de senha e deep links testados em aparelho real.
- Privacidade: o que guardar (áudio, transcrição, fotos), por quanto tempo, e exclusão entre serviços.
- Eventos reais para o BI (hoje os dados são fictícios; ver `sotaque-database/docs/eventos.md`).

## Documentação

- Índice do ecossistema (`docs/ecossistema.md`) com os repositórios, responsabilidades e links, sem copiar conteúdo.
- Planos e ADRs com `Status`, `Data` e `Última revisão do conteúdo`. Decisão trocada fica marcada como `substituída` e aponta para a nova.

Origem: conversa com outro assistente sobre o projeto, conferida contra o código em 2026-12-02.

### Eventos do BI (2026-12-02)

Decidido: `analytics.events` fica no Postgres do core-api, com o SQL do `sotaque-database`. Feito: o app grava os próprios eventos e `POST /api/v1/internal/events` recebe os dos outros serviços (ids viram HMAC). Falta: aplicar o SQL no Railway, o agents e os gateways chamarem a rota, e o BI ler do banco real em vez do seed.

### Deploy: tudo no Railway (decidido em 2026-12-03)

Um projeto `sotaque` no Railway com um serviço por repositório, e segredos repetidos (`INTERNAL_API_KEY`, `LOGFIRE_TOKEN`) como variáveis compartilhadas do projeto. O FastAPI Cloud sai porque não roda Go, e o gateway em Go precisaria de outro lugar de qualquer jeito.

Infisical ficou para depois: com um provedor só, as variáveis compartilhadas resolvem o segredo repetido. Vale rever quando houver staging, mais gente no projeto ou rotação frequente de chaves. Um repositório de infra também fica para quando houver infraestrutura como código.

| Serviço | Repositório | Config | Health | Estado |
|---|---|---|---|---|
| core-api | `sotaque-core-api` | `railway.json` (pré-deploy: `migrate`) | `/health` | Railway |
| agents | `sotaque-agents` | `railway.json` (pré-deploy: `alembic upgrade head`) | `/health` | FastAPI Cloud → Railway |
| whatsapp | `sotaque-channels` (Go) | `Dockerfile` + `railway.whatsapp.json` | `/health` | Go pronto (paridade de testes); Python no ar até o deploy |
| telegram | `sotaque-channels` (Go) | `Dockerfile` + `railway.telegram.json` | `/health` | Go pronto (paridade de testes); Python até o deploy |
| Postgres do core-api | Railway | SQL do `sotaque-database` aplicado uma vez | — | Falta aplicar o SQL |
| Postgres do agents | Neon | — | — | No ar |
