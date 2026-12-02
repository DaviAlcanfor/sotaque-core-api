# 0009: núcleo do produto em Django (core-api); agent-api só faz tutoria

Status: aceita (2026-12-01)

## Contexto

O app mobile precisa de conta, catálogo de lições, progresso e revisão. O agent-api foi feito para o chat: o aluno é o `chatId` e não há login nem conteúdo editável. Misturar o produto do app com a tutoria deixaria o serviço de agentes responsável por tudo.

## Decisão

- Novo serviço `services/core-api` em Django + Django Ninja + django-allauth headless + Postgres, com deploy no Railway. Ele é dono de conta, conteúdo, estudo, progresso, cartões e próxima revisão, e é o único serviço que o app chama.
- O `agent-api` (FastAPI + Pydantic AI) fica só com a tutoria: recebe contexto tipado e devolve propostas. Não grava dados do app.
- Login do primeiro release: e-mail e senha pelo allauth headless (cliente `app`, header `X-Session-Token`).

## Consequências

- O Django Admin substitui telas internas para cadastrar lições e expressões.
- O cálculo da revisão (`domain/srs.py`) será portado para o core com testes de equivalência; até o chat migrar, ele existe nos dois lados.
- Duas plataformas de deploy (Railway e FastAPI Cloud) até decidir onde fica o agent-api.
- Plano completo em [docs/plans/core-api.md](../plans/core-api.md).
