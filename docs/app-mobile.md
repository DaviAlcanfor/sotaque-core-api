# App mobile (versão futura)

> **Histórico.** Plano anterior ao app. A tecnologia foi decidida: Kotlin Multiplatform com Compose, no repositório `sotaque-app`, falando com este core-api (login, catálogo, lições, revisão). A autenticação descrita abaixo virou a sessão do allauth headless ([ADR 0009](decisions/0009-core-api-django.md)).

## Por que um app

O chat faz mal o que tela faz bem. O app se justifica por:

- Flashcards com interface própria (hoje `/revisar` é texto).
- Gráficos de evolução (hoje `/progresso` é texto e só mostra o estado atual).
- Gravar e avaliar a pronúncia.
- Escapar da regra de 24h e dos templates pagos da Meta no WhatsApp.

Se nenhuma dessas for prioridade, o WhatsApp basta.

## Tecnologia: decisão pendente

| Opção | Quando escolher |
|---|---|
| React Native + Expo + TypeScript (recomendada) | Quer testar no iPhone sem Mac (Expo Go e `eas build` na nuvem) e setup rápido |
| Flutter + Dart | Tem Mac ou público só Android no início, e quer interface mais polida |
| PWA | Só validar a ideia, sem loja nem taxa; push e áudio no iPhone são frágeis |

Kotlin nativo foi descartado: cobre só Android. Decidir antes de começar e registrar em `docs/decisions/` como ADR.

Distribuição: Android gera `.apk` (grátis); iPhone exige conta Apple Developer (US$ 99 por ano); Play Store cobra US$ 25 uma vez.

## O que muda no backend

1. **Autenticação de usuário.** Hoje as rotas confiam em `X-Internal-Key` e numa allowlist de gateways. O app precisa de login (por exemplo, JWT) e de uma identidade de aluno que não dependa de `chatId`.
2. **Mesmo aluno em vários canais.** Definir como vincular o aluno do WhatsApp ao login do app (código de pareamento enviado no chat).
3. **Contrato HTTP.** O app chama o backend do app (ver "Arquitetura" abaixo), não o `agent-api` direto. Gerar o cliente a partir do OpenAPI.
4. **Push no lugar do cron de lembretes** (`domain/reminders.py`) para quem usa o app.
5. **Política de privacidade**, porque o app grava a voz do aluno (as lojas exigem).

## Arquitetura: nota para quando começar

Decidido em 2026-12-01: [ADR 0009](decisions/0009-core-api-django.md) (core-api em Django) e [plano](plans/core-api.md). As notas abaixo são a origem dessa decisão.

- **Backend do app central e separado dos agentes.** Um serviço próprio cuida de conta, login, pareamento com o WhatsApp, cartões, progresso, streak, notificações e o que mais o app precisar. Ele é o único que o app chama.
- **Agentes isolados.** O serviço de agentes (hoje o `agent-api`) só recebe um turno e devolve a resposta, a correção e os cartões novos. Não guarda sessão do app, não sabe de push e não sabe de login.
- **Linguagens diferentes são permitidas.** Os agentes continuam em Python (Pydantic AI). O backend do app pode ser em outra linguagem (por exemplo, TypeScript ou Go) se fizer sentido. O contrato entre os dois é HTTP com modelos versionados.
- **Em aberto:** quem é dono do banco (cartões e progresso hoje estão no `agent-api`); se os gateways de WhatsApp e Telegram passam a falar com o backend do app ou continuam falando com os agentes; e como fica a autenticação entre os serviços.

## Notificações

Prévia no canvas de telas (quadros "Notificações" e "Plano de notificações"). Parte do cron de lembretes que já existe (`domain/reminders.py`).

| Tipo | Quando dispara | Horário | Prioridade | Abre em |
|---|---|---|---|---|
| Revisão vencida | Há cartas vencidas e não revisou hoje (já existe) | Horário do aluno (padrão 09h e 19h) | 1 | Revisão |
| Lição do alfabeto | Sem cartas vencidas, idioma ZH/AR, trilha incompleta (já existe) | Horário do aluno | 1 | Lição do alfabeto |
| Streak em risco | Streak de 3 dias ou mais e sem prática hoje | 20h | 2 | Conversa |
| Missão do dia | Ativo nos últimos 7 dias | 09h | 2 | Conversa (missão) |
| Resumo da semana | Praticou na semana (depende dos snapshots semanais) | Domingo 18h | 3 | Progresso |
| Volta | 3 dias sem praticar, depois 7, depois para | Horário do aluno | 3 | Conversa |

Regras:

- No máximo 2 por dia. Se várias disparam, vai a de menor prioridade numérica.
- Silêncio das 22h às 8h no fuso do aluno.
- Se já praticou hoje, só o resumo da semana pode sair.
- Depois de 3 notificações seguidas sem abrir, cai para 1 por semana; depois de 30 dias, para.
- Com o app instalado, só push. Sem app, WhatsApp: mensagem normal dentro da janela de 24h; fora dela, template aprovado e só para a allowlist.
- O título é o nome do tutor; a primeira frase vem no idioma e o resto em português.
- Toda notificação abre a tela certa (deep link).
- Pedir permissão de push depois da primeira conversa concluída, não na abertura do app.

Primeira versão (`learning/push.py`, disparada de hora em hora por `POST /api/v1/internal/push/dispatch` com a `X-Internal-Key`): revisão vencida e missão do dia, silêncio das 22h às 8h e no máximo 2 por dia, tudo no horário de Brasília. Depois entraram sequência em risco, volta (3º e 7º dia) e resumo da semana. Faltam lição do alfabeto, deep link, reduzir a frequência de quem não abre e o pedido de permissão depois da primeira conversa (o app pede na abertura).

## Fases

1. Backend: autenticação e pareamento de conta. Verificar: teste das rotas com e sem token.
2. App mínimo: login, conversa com correção e envio de texto. Verificar: uma conversa completa no celular.
3. Flashcards (`/revisar`) e histórico de evolução, que mais ganham com tela. Depende de snapshots semanais de progresso (ver [features.md](https://github.com/DaviAlcanfor/sotaque-agents/blob/main/docs/features.md), seção Futuras).
4. Voz: gravar, transcrever e tocar resposta. Pronúncia depois, com provedor externo.
5. Push de lembretes e missão diária.
6. Distribuição: APK para testadores, depois lojas.

## Fora de escopo por enquanto

- Pagamento ou assinatura dentro do app.
- Modo offline completo (cartões em cache local ficam para depois da fase 3).
- Substituir os gateways: WhatsApp e Telegram continuam.
