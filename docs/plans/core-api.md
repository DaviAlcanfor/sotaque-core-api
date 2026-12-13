# Plano: core-api (núcleo do produto) e agent-api (tutoria)

Resposta ao [brief](core-api-brief.md). Data: 2026-12-01. Decisão registrada em [ADR 0009](../decisions/0009-core-api-django.md).
Itens marcados com **(hipótese)** não puderam ser confirmados no repositório.

## 1. Diagnóstico do estado atual

O que existe hoje é um tutor de chat. Não há app, login nem catálogo de lições.

| Fluxo | Estado | Onde |
|---|---|---|
| Login | **Não existe.** O aluno é o `chatId` do WhatsApp/Telegram (`user_id` na URL), e as rotas confiam em `X-Internal-Key` | `api/deps.py:require_internal_key`, `api/routes/conversations.py` |
| Catálogo e lições | **Não existe** como conteúdo editável. As missões são geradas pelo LLM a cada dia; a trilha do alfabeto (ZH/AR) é código fixo | `tutor/nodes/mission.py`, `alphabet/curriculum.py:curriculum` |
| Conversação | **Implementada.** Grafo do pydantic-graph com correção e conversa | `api/turn.py:run_turn`, `tutor/graph.py`, `tutor/nodes/conversation.py` |
| Voz | **Implementada no chat:** áudio entra por STT e a resposta pode sair em TTS | `api/routes/conversations.py:post_audio`, `audio/stt.py`, `audio/tts.py` |
| Progresso | **Parcial:** nível, streak, letras do alfabeto e erros por categoria, por idioma | `api/routes/learners.py:get_progress`, `db/tables.py:LearnerRow` |
| Revisão espaçada | **Implementada:** Leitner com 5 caixas (1, 2, 4, 7, 15 dias); cartões nascem dos erros | `domain/srs.py:schedule_next`, `domain/srs.py:cards_from_mistakes`, `tutor/nodes/review.py` |
| Exportar para o Anki | Implementada | `export/anki.py:build_apkg` |
| Lembretes | Cron de hora em hora | `api/routes/internal.py:dispatch_reminders`, `domain/reminders.py` |
| App mobile | Só o plano e as telas | [app-mobile.md](../app-mobile.md), `sotaque-design-system/screens/` |

Dados atuais (Postgres no Neon, Alembic): `users`, `learners`, `review_cards`, `missions` e `chat_messages`. O uso é pessoal: um aluno pelo WhatsApp **(hipótese: não há outros usuários com progresso a preservar)**.

Idiomas: o código tem 6 (EN, FR, ES, IT, ZH, AR em `domain/languages.py`). O brief cita 5, sem espanhol **(hipótese: espanhol continua no escopo)**.

## 2. Stack recomendada

**Django + Django Ninja + django-allauth headless + Postgres, no Railway**, como núcleo novo (`sotaque-core-api`). O FastAPI continua só como serviço de agentes.

Por que não manter o FastAPI como núcleo (caminho 2): o núcleo atual é um repositório de perfil de chat (`db/repository.py`, 396 linhas) sem conta, sem conteúdo e sem admin. Há pouco a preservar, e o que o app precisa agora é exatamente o que o Django dá pronto:

- **Admin** para cadastrar lições, expressões e traduções e revisar cartões sem escrever telas.
- **Conta e sessão** com o allauth headless: cadastro, login, troca de senha, confirmação de e-mail e, depois, Google e Apple, com um cliente "app" que devolve token de sessão para o app (Kotlin Multiplatform, `sotaque-app`). Com Firebase, a API só validaria o token; o resto (perfil, vínculo com o WhatsApp, admin) teria de ser escrito.
- **Migrações e ORM** maduros, com constraints no banco.

O que se reaproveita do agent-api: o grafo do tutor, os YAMLs dos agentes, STT/TTS, a correção e o currículo do alfabeto (tudo continua lá). O que migra para o core: as tabelas de aluno, cartões e o cálculo da próxima revisão (`domain/srs.py`), com o mesmo comportamento.

**Login do primeiro release:** e-mail e senha pelo allauth headless, cliente `app`, token no header `X-Session-Token`. Confirmação de e-mail fica opcional até escolher um provedor de e-mail; Google e Apple entram depois, pelo `allauth.socialaccount`, sem mudar a API.

## 3. Fronteira entre núcleo e tutoria

| core-api (Django) | agent-api (FastAPI + Pydantic AI) |
|---|---|
| Conta, sessão e permissões | Chamadas aos modelos |
| Catálogo: idiomas, lições e expressões | Conversa, correção e explicação |
| Matrículas, sessões de estudo e tentativas | Transcrição (STT) e voz (TTS) |
| Progresso, streak e cartões | **Propostas** de cartões, nunca gravação |
| Próxima revisão (Leitner) | Sem banco próprio para o app (o chat continua como está até a migração) |
| Notificações | |

O agent-api vira uma função tipada: recebe um `TurnContext` e devolve um `TurnProposal`. Ele não sabe quem está logado e não grava nada do app.

### Um turno inteiro (app)

```
App (KMP)                     core-api (Django)                          agent-api (FastAPI)
   │ POST /api/v1/sessions/{id}/attempts
   │ X-Session-Token, áudio ou texto
   ├──────────────────────────▶│ 1. autentica a sessão (allauth)
   │                           │ 2. confere que a sessão de estudo é do aluno
   │                           │ 3. monta o contexto autorizado:
   │                           │    idioma, nível, lição, expressões,
   │                           │    últimas falas da sessão
   │                           │ POST /v1/tutor/turns  (X-Internal-Key)
   │                           ├───────────────────────────────────────▶│ 4. STT (se áudio)
   │                           │                                        │ 5. corrige e responde
   │                           │◀───────────────────────────────────────┤ 6. TurnProposal:
   │                           │                                        │    transcrição, resposta,
   │                           │                                        │    correções, cartões propostos
   │                           │ 7. valida (tamanhos, idioma, categoria)
   │                           │ 8. grava a tentativa, o feedback e os cartões aceitos
   │                           │ 9. atualiza progresso e streak
   │◀──────────────────────────┤ 10. devolve o feedback ao app
```

Contrato (esboço, Pydantic nos dois lados, versionado em `/v1`):

- `TurnContext`: `language`, `level`, `lesson` (título e expressões), `history` (últimas falas), `text` ou `audio_url`.
- `TurnProposal`: `transcript`, `reply`, `corrections[]` (`original`, `corrected`, `category`, `explanation_pt`), `card_proposals[]` (`front`, `back`, `category`), `usage`.

### Dois serviços desde já

O brief sugere começar com dois módulos no mesmo deploy. Aqui os dois já são serviços separados: o agent-api existe, tem deploy próprio e roda em outra stack. Juntar e separar de novo custaria mais do que manter. O que precisa ficar firme é o contrato acima. A voz em tempo real reforça a separação: streaming de áudio e WebSocket ficam no agent-api (ou o core emite um token efêmero e o app fala direto com o provedor de voz), sem prender workers do Django.

## 4. Entregas

### Entrega 1: identidade e catálogo (este PR)

- **Objetivo no app:** criar conta, entrar, ver os 6 idiomas, abrir as lições publicadas e escolher idioma e nível.
- **Arquivos:** `sotaque-core-api` (`accounts`, `catalog`, `learning`, `config`).
- **Rotas:**
  - `/_allauth/app/v1/auth/signup|login|session` (allauth);
  - `GET /api/v1/catalog/languages`;
  - `GET /api/v1/catalog/languages/{code}/lessons`;
  - `GET /api/v1/catalog/lessons/{id}`;
  - `GET /api/v1/me`;
  - `PUT /api/v1/me/languages/{code}`;
  - `GET /health`.
- **Admin:** idiomas, lições com expressões inline e matrículas.
- **Dados iniciais** (a fixture `demo_fr` foi substituída em 2026-12-12 pela migração `catalog/0006_seed_lessons`): os 6 idiomas vêm por migração, e a lição de exemplo (francês, "Na padaria") vem pela fixture `demo_fr`.
- **Dependências:**
  - `django`, `django-ninja` e `django-allauth[headless]`: a stack escolhida;
  - `dj-database-url`: `DATABASE_URL` do Railway;
  - `psycopg`: Postgres;
  - `whitenoise`: arquivos estáticos do admin sem CDN;
  - `gunicorn`: servidor de produção;
  - `django-stubs-ext`: tipagem dos genéricos do admin em execução.
- **Riscos:** e-mail transacional ainda não definido (o `check --deploy` acusa `mail.E001` de propósito).
- **Verificação:**
  - `uv run pytest`: cadastro real pelo allauth, `/me` com e sem token, matrícula idempotente, catálogo só com lições publicadas;
  - `mypy --strict` e `ruff`;
  - `manage.py check`.

### Entrega 2: jornada vertical em francês

> **Estado (2026-12-02):** revisão e conversa por texto prontas, por um caminho mais curto que o abaixo. Cartões: `ReviewCard` + `learning/srs.py`, guardados das expressões da lição. Conversa: `ChatMessage` e `GET|POST /me/languages/{code}/chat`, sem `StudySession`/`Attempt`; o core chama `POST /v1/tutor/turns` (`learning/tutor.py`). Cada correção da conversa vira cartão (`cards_from_corrections`, sem duplicar o mesmo erro). Áudio: `POST /me/languages/{code}/chat/audio` transcreve pelo agent-api (`/v1/tutor/transcriptions`) e roda o mesmo turno. Ao vivo: `POST /me/languages/{code}/live` pede ao agent-api (`/v1/tutor/live-sessions`) uma chave efêmera do OpenAI Realtime e o app conecta direto; a chamada ainda não grava falas nem conta no progresso.

- **Objetivo no app:** abrir "Na padaria", gravar uma frase, receber correção, salvar uma expressão e revisá-la no dia seguinte.
- **Core:**
  - modelos `StudySession`, `Attempt` e `Card` (com `box`, `lapses` e `due_at`);
  - `scheduling.py` portado de `domain/srs.py`, com os mesmos intervalos e testes que provam a equivalência;
  - rotas `POST /sessions`, `POST /sessions/{id}/attempts`, `POST /cards`, `GET /reviews/due`, `POST /reviews/{card_id}`.
- **Agent-api:**
  - `POST /v1/tutor/turns`, que reusa `tutor/nodes/conversation.py` (`Correct` → `Converse`) e `audio/stt.py`;
  - as rotas do WhatsApp não mudam.
- **Áudio:** o app manda o arquivo para o core, que o repassa ao agent-api. Sem fila; se a latência incomodar, vira tarefa assíncrona.
- **Riscos:** latência de STT mais LLM (3 a 6 s, **hipótese**) e tamanho do áudio.
- **Verificação:**
  - no agent-api, teste do contrato com `FunctionModel`;
  - no core, teste com o agent-api simulado (`httpx.MockTransport`);
  - uma jornada completa pelo app.

### Entrega 3: escrita, idiomas e progresso

- **Árabe:** `Language.text_direction` (já existe) vai para o app, que aplica `writingDirection: rtl` no texto do idioma. A interface continua LTR em português.
- **Chinês:** `Expression.romanization` guarda o pinyin, que aparece embaixo do caractere. As fontes Noto já estão nos tokens do design system.
- **Trilha do alfabeto:** vira conteúdo do catálogo (lições com `writing_system = different_alphabet`), importado de `alphabet/curriculum.py`.
- **Progresso por idioma:** contagem de cartões por caixa, sequência e erros por categoria, sempre a partir de `Enrollment`.
- **Revisão offline:** fora do escopo atual ([app-mobile.md](../app-mobile.md) adia o modo offline). A fronteira que permite fazer depois: `GET /reviews/due` devolve o lote do dia e `POST /reviews/batch` aceita respostas com horário, aplicadas em ordem.

### Entrega 4: deploy no Railway e migração

- **Serviços:**
  - `core-api`, com o repositório `sotaque-core-api` e config em `railway.json`;
  - Postgres do Railway, ligado por `DATABASE_URL=${{Postgres.DATABASE_URL}}`;
  - o agent-api continua no FastAPI Cloud até haver motivo para mover **(hipótese)**.
- **Build:** Railpack com uv, mais `collectstatic` (WhiteNoise serve o admin).
- **Deploy:**
  - `preDeployCommand: migrate`, que falha o deploy se a migração falhar;
  - `gunicorn`;
  - health check em `/health`, que testa o banco e é isento do redirect HTTPS.
- **Variáveis:** `DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `APP_URL` e, depois, `AGENT_API_URL`, `INTERNAL_API_KEY` e o provedor de e-mail. A lista está em `.env.example`.
- **Migração dos dados do chat:**
  1. Backup do Neon com `pg_dump`.
  2. O aluno cria a conta no app.
  3. O app mostra um código (Perfil → Conectar WhatsApp) e o aluno manda `/conectar <código>` ao bot.
  4. O agents repassa o código com os idiomas, níveis e cartões do aluno
     (`POST /api/v1/internal/chat-links`); o core liga a conta ao chat (`ChatLink`) e copia tudo
     (`learning/chat_import.py`). Feito assim em vez de um comando que lesse o banco do agents.
  O agent-api não perde nada; a importação é só leitura do lado dele.
- **Rollback:**
  - o core é aditivo, então voltar ao deploy anterior no Railway basta;
  - as migrações Django são reversíveis (a de idiomas inclusive);
  - o Neon fica intocado até o chat passar a ler do core.

## 5. Primeiro PR (escopo exato)

`sotaque-core-api` como está neste branch:

- **Modelos e migrações:** `accounts.User` (login por e-mail), `catalog` (Language, Lesson, Expression), `learning.Enrollment`, os 6 idiomas por migração e a fixture `demo_fr`.
- **API Ninja:** `config/api.py` reúne os routers `catalog/api.py` e `learning/api.py`; a autenticação é a do allauth headless; o health check fica em `config/health.py`.
- **Admin** de todos os modelos.
- **Testes:** `tests/`, com 9 testes.
- **Deploy:** `railway.json` e `.env.example`.

Fora deste PR: sessões, tentativas, cartões, a integração com o agent-api e a migração de dados (entregas 2 a 4).

Mudança de comportamento: nenhuma. O agent-api e os gateways não foram tocados.
