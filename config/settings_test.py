"""Configuração dos testes: SQLite, chave de desenvolvimento e hash de senha rápido."""

import os

os.environ.setdefault("DJANGO_DEBUG", "1")

from config.settings import *  # noqa: E402,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

ANALYTICS_EVENTS_TABLE = "analytics_events"  # SQLite não tem schema
INTERNAL_API_KEY = "internal-test"
# Muitos testes criam conta seguidos; o limite de cadastro por minuto do allauth é para produção.
ACCOUNT_RATE_LIMITS = False
