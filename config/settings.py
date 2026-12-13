"""Configuração única, lida de variáveis de ambiente (veja `.env.example`)."""

import os
from pathlib import Path
from typing import Final

import dj_database_url
import django_stubs_ext
from django.core.exceptions import ImproperlyConfigured

django_stubs_ext.monkeypatch()  # permite `admin.ModelAdmin[Model]` em tempo de execução

BASE_DIR: Final = Path(__file__).resolve().parent.parent


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# Segurança

DEBUG = os.environ.get("DJANGO_DEBUG", "") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY é obrigatória fora do modo DEBUG.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Railway termina o TLS no proxy

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^health$"]  # o health check do Railway chega por HTTP interno
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(
        os.environ.get("DJANGO_HSTS_SECONDS", "0")
    )  # ligar após o domínio final


# Apps

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.headless",
    "allauth.usersessions",
    "accounts",
    "catalog",
    "learning",
    "analytics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# Banco: Postgres em produção (DATABASE_URL); SQLite só para desenvolvimento e testes.

if not DEBUG and "DATABASE_URL" not in os.environ:
    raise ImproperlyConfigured("DATABASE_URL é obrigatória fora do modo DEBUG.")

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Contas (django-allauth headless: o app mobile fala só com a API, sem páginas HTML)

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_EMAIL_VERIFICATION = os.environ.get("ACCOUNT_EMAIL_VERIFICATION", "optional")

# Login com Google: o app manda o id_token para /_allauth/app/v1/auth/provider/token. O client ID
# é o "Web client" do Firebase (não é segredo). Vazio = login com Google desligado.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
SOCIALACCOUNT_PROVIDERS = {
    "google": {"APPS": [{"client_id": GOOGLE_CLIENT_ID}] if GOOGLE_CLIENT_ID else []}
}
# Quem já tem conta com e-mail e senha e entra com o Google cai na mesma conta, em vez de travar
# num cadastro pela metade. Só vale quando o Google confirma o e-mail (email_verified).
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True

HEADLESS_ONLY = True
HEADLESS_CLIENTS = ("app",)

APP_URL = os.environ.get("APP_URL", "sotaque://")

# Tutoria (sotaque-agents): o core chama POST /v1/tutor/turns com a chave interna.
AGENT_API_URL = os.environ.get("AGENT_API_URL", "http://localhost:8001").rstrip("/")
# Segredo compartilhado entre os serviços (o mesmo INTERNAL_API_KEY do agents e dos gateways):
# o core manda ao chamar o agent-api e confere em /internal/events.
INTERNAL_API_KEY = os.environ.get("INTERNAL_API_KEY", "")

# Push (FCM): o JSON da conta de serviço do Firebase. Vazio = push desligado.
FIREBASE_SERVICE_ACCOUNT = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "")

# Eventos do BI. A tabela é do sotaque-database (schema `analytics`, com triggers e views);
# o Django só insere. Os testes usam uma tabela comum no SQLite (ver settings_test).
ANALYTICS_EVENTS_TABLE = 'analytics"."events'
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{APP_URL}verify-email/{{key}}",
    "account_reset_password_from_key": f"{APP_URL}reset-password/{{key}}",
    "account_signup": f"{APP_URL}signup",
}

MAILERS = {
    "default": {
        "BACKEND": os.environ.get(
            "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
        )
    }
}
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "Sotaque <no-reply@localhost>")


# Idioma, fuso e arquivos estáticos (o admin é servido pelo WhiteNoise)

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
