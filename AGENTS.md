# AGENTS.md

## Projeto
core-api do Sotaque: núcleo do produto em Django + Django Ninja + allauth headless (ver
[ADR 0009](docs/decisions/0009-core-api-django.md)). Guarda conta, catálogo, matrículas,
cartões de revisão e a próxima revisão. Quem consome: o app (`sotaque-app`, Kotlin
Multiplatform). Tutoria e chamadas a modelos ficam no `sotaque-agents`, nunca aqui.

## Regras
- Python 3.12, tipagem completa. `mypy --strict` (plugin do Django) e `ruff check` precisam passar.
- Cada app Django (`accounts`, `catalog`, `learning`, `analytics`) tem `models.py`, `admin.py`, `schemas.py`
  (Ninja) e `api.py` (router). A lógica fica no app que a usa; rotas registradas em `config/api.py`.
- Rotas retornam objetos do ORM ou dataclasses com `response=` de um schema. Nada de `dict` cru.
- Rotas do aluno usam `x_session_token_auth` e só enxergam dados do próprio usuário (404 para o resto).
- Revisão espaçada em `learning/srs.py`: caixas de Leitner 1, 2, 4, 7 e 15 dias, igual ao
  `domain/srs.py` do agents. Mudou um, muda o outro.
- Mudou contrato HTTP: atualize o app (`shared/.../core/CoreApi.kt` e `Models.kt`) no mesmo ciclo.
- Eventos do BI: `analytics.events.record_all` (nunca derruba o fluxo do aluno). O `user_id` gravado é
  sempre `pseudonym(canal, id)`; nada de texto, áudio, e-mail ou telefone em `properties`. A tabela é do
  `sotaque-database` (`managed = False`): mudou o catálogo de eventos, muda lá primeiro.
- Segredos só via variáveis de ambiente. Fora do `DJANGO_DEBUG=1`, `DJANGO_SECRET_KEY` é obrigatória.
- Não adicione dependência sem justificar.

## Comandos
- Instalar: `uv sync`
- Rodar: `DJANGO_DEBUG=1 uv run python manage.py runserver`
- Migrações: `uv run python manage.py makemigrations` e `migrate`
- Testes: `uv run pytest`
- Tipos: `uv run mypy .`
- Lint: `uv run ruff check . && uv run ruff format --check .`
- Deploy: Railway (`railway.json`)

## Docs
- `docs/plans/core-api.md`: plano e estado das features.
- `docs/plans/roadmap.md`: o que vem depois e riscos conhecidos.
- `docs/decisions/`: ADRs.
