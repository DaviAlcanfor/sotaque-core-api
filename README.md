<div align="center">

<a href="https://davialcanfor.github.io/sotaque-site/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/DaviAlcanfor/sotaque-design-system/main/brand/sotaque-logo-reverse.svg">
    <img src="https://raw.githubusercontent.com/DaviAlcanfor/sotaque-design-system/main/brand/sotaque-logo.svg" alt="Sotaque" width="260">
  </picture>
</a>

# sotaque-core-api

**Núcleo do app: conta, lições, progresso e revisão.**

![Python 3.12+](https://img.shields.io/badge/Python_3.12+-12372F?logo=python&logoColor=white) ![Django](https://img.shields.io/badge/Django-12372F?logo=django&logoColor=white) ![Postgres](https://img.shields.io/badge/Postgres-12372F?logo=postgresql&logoColor=white) ![mypy strict](https://img.shields.io/badge/mypy_strict-12372F) [![License MIT](https://img.shields.io/badge/License_MIT-F4B331)](LICENSE)

Parte do Sotaque, tutor de idiomas para brasileiros:<br>
**core-api** · [agents](https://github.com/DaviAlcanfor/sotaque-agents) · [channels](https://github.com/DaviAlcanfor/sotaque-channels) · [app](https://github.com/DaviAlcanfor/sotaque-app) · [database](https://github.com/DaviAlcanfor/sotaque-database) · [design-system](https://github.com/DaviAlcanfor/sotaque-design-system) · [site](https://github.com/DaviAlcanfor/sotaque-site)

</div>

---

## Sobre

O núcleo do produto: conta, catálogo de lições e o que cada aluno estuda. É o único serviço que o app chama. A tutoria (modelos, correção, voz) fica no [sotaque-agents](https://github.com/DaviAlcanfor/sotaque-agents), que recebe contexto e devolve propostas; quem grava é o core.

| Pronto | Próximas entregas |
|---|---|
| Conta por e-mail e senha (allauth headless, token no header `X-Session-Token`) | Sessões de estudo e tentativas por voz |
| Idiomas, lições e expressões, editados no Django Admin | Cartões e cálculo da próxima revisão |
| Matrícula por idioma com nível A1–B2 | Progresso e streak |
| Health check com teste do banco | Login com Google |

## Como se encaixa

```text
app (Kotlin) ──HTTP──► core-api ──HTTP──► agents (tutoria)
                         │
                         └── Postgres
```

Plano completo em [docs/plans/core-api.md](docs/plans/core-api.md) e decisão em [ADR 0009](docs/decisions/0009-core-api-django.md).

## Começando

Pré-requisitos: [uv](https://docs.astral.sh/uv/) e Python 3.12+.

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

Para o app no emulador Android, rode com `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,10.0.2.2` e `runserver 0.0.0.0:8000`.

### Rotas

| Ação | Rota |
|---|---|
| Criar conta | `POST /_allauth/app/v1/auth/signup` |
| Entrar / sair | `POST /_allauth/app/v1/auth/login` · `DELETE /_allauth/app/v1/auth/session` |
| Idiomas | `GET /api/v1/catalog/languages` |
| Lições de um idioma | `GET /api/v1/catalog/languages/{code}/lessons` |
| Lição | `GET /api/v1/catalog/lessons/{id}` |
| Eu e meus idiomas | `GET /api/v1/me` |
| Começar idioma ou mudar nível | `PUT /api/v1/me/languages/{code}` |

## Configuração

Todas as variáveis estão em [`.env.example`](.env.example).

| Variável | Para quê |
|---|---|
| `DJANGO_SECRET_KEY`, `DATABASE_URL` | Obrigatórias fora do modo debug |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Domínio do serviço |
| `APP_URL` | Deep link do app nos e-mails (confirmação e troca de senha) |
| `ACCOUNT_EMAIL_VERIFICATION`, `DJANGO_EMAIL_BACKEND` | E-mail transacional (provedor ainda não escolhido) |

## Testes e qualidade

```sh
uv run pytest
uv run mypy .
uv run ruff check . && uv run ruff format --check .
```

## Deploy

Railway, configurado em [`railway.json`](railway.json): crie um serviço a partir deste repositório e um Postgres (`DATABASE_URL=${{Postgres.DATABASE_URL}}`). O build roda `collectstatic`, cada deploy roda `migrate` antes de subir (se falhar, o deploy não entra) e o health check é `/health`.

## Estrutura

| Pasta | Responsabilidade |
|---|---|
| `accounts/` | Usuário com login por e-mail |
| `catalog/` | Idiomas, lições e expressões |
| `learning/` | O que o aluno estuda (matrículas; depois sessões e cartões) |
| `config/` | Settings por variável de ambiente, URLs, API e health check |

Cada app tem `models.py`, `admin.py`, `schemas.py` (Ninja) e `api.py` (rotas).

## Documentação

| Documento | Conteúdo |
|---|---|
| [docs/plans/core-api.md](docs/plans/core-api.md) | Diagnóstico, fronteira com a tutoria e entregas |
| [docs/decisions/0009-core-api-django.md](docs/decisions/0009-core-api-django.md) | Por que Django |
| [docs/app-mobile.md](docs/app-mobile.md) | Plano do app, arquitetura e notificações |

## Licença

Código sob a licença MIT ([LICENSE](LICENSE)).

<div align="center">

Feito por [Davi Alcanfor](https://github.com/DaviAlcanfor)

</div>
