# App mobile (versão futura)

Status: planejado, sem código. O app seria um terceiro canal, ao lado do WhatsApp e do Telegram. A lógica pedagógica continua só no `agent-api` (ver AGENTS.md).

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
3. **Contrato HTTP.** O app chama o `agent-api` direto, sem gateway Node. Gerar o cliente a partir do OpenAPI do FastAPI.
4. **Push no lugar do cron de lembretes** (`domain/reminders.py`) para quem usa o app.
5. **Política de privacidade**, porque o app grava a voz do aluno (as lojas exigem).

## Fases

1. Backend: autenticação e pareamento de conta. Verificar: teste das rotas com e sem token.
2. App mínimo: login, conversa com correção e envio de texto. Verificar: uma conversa completa no celular.
3. Flashcards (`/revisar`) e histórico de evolução, que mais ganham com tela. Depende de snapshots semanais de progresso (ver [features.md](features.md), seção Futuras).
4. Voz: gravar, transcrever e tocar resposta. Pronúncia depois, com provedor externo.
5. Push de lembretes e missão diária.
6. Distribuição: APK para testadores, depois lojas.

## Fora de escopo por enquanto

- Pagamento ou assinatura dentro do app.
- Modo offline completo (cartões em cache local ficam para depois da fase 3).
- Substituir os gateways: WhatsApp e Telegram continuam.
