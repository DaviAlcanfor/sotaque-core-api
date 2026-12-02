# core-api

Núcleo do app Sotaque: conta, catálogo de lições, matrículas por idioma e, nas próximas entregas, sessões de estudo, progresso e cartões de revisão. A tutoria (modelos, correção, voz) fica no [sotaque-agents](https://github.com/DaviAlcanfor/sotaque-agents). Decisão em [ADR 0009](docs/decisions/0009-core-api-django.md); plano em [docs/plans/core-api.md](docs/plans/core-api.md).

Stack: Django, Django Ninja (API), django-allauth headless (login do app), Postgres, WhiteNoise e Gunicorn. Deploy no Railway.

## Rodar local

```sh
uv sync
export DJANGO_DEBUG=1                      # SQLite e chave de desenvolvimento
uv run python manage.py migrate
uv run python manage.py loaddata demo_fr   # lição de exemplo em francês
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

- Admin: http://localhost:8000/admin/
- Documentação da API: http://localhost:8000/api/v1/docs

## Organização

| App | Responsabilidade | Arquivos |
|---|---|---|
| `accounts` | Usuário com login por e-mail | `models.py`, `admin.py` |
| `catalog` | Idiomas, lições e expressões (editados no admin) | `models.py`, `admin.py`, `schemas.py`, `api.py` |
| `learning` | O que o aluno estuda (`Enrollment`); depois sessões, tentativas e cartões | `models.py`, `admin.py`, `schemas.py`, `api.py` |
| `config` | Settings por variável de ambiente, URLs, API, health check | |

## Login do app

O app usa o allauth headless (cliente `app`). O token de sessão vai no header `X-Session-Token` em todas as rotas de `/api/v1/me`.

| Ação | Rota |
|---|---|
| Criar conta | `POST /_allauth/app/v1/auth/signup` (`email`, `password`) |
| Entrar | `POST /_allauth/app/v1/auth/login` |
| Sair | `DELETE /_allauth/app/v1/auth/session` |
| Eu e meus idiomas | `GET /api/v1/me` |
| Começar ou mudar o nível de um idioma | `PUT /api/v1/me/languages/{code}` |

## Qualidade

```sh
uv run pytest
uv run mypy .
uv run ruff check . && uv run ruff format --check .
```

## Deploy (Railway)

- Crie um serviço a partir deste repositório e um Postgres.
- Variáveis: veja `.env.example`. Use `DATABASE_URL=${{Postgres.DATABASE_URL}}`.
- O `railway.json` roda `collectstatic` no build, `migrate` antes de cada deploy (se falhar, o deploy não entra) e usa `/health` como health check.
- `manage.py check --deploy` ainda acusa o backend de e-mail de console: falta escolher o provedor de e-mail. Até lá, a confirmação de e-mail é opcional e a troca de senha não envia e-mail.
