import pytest
from django.db import connection
from django.test import Client

from analytics.models import Event

SIGNUP_URL = "/_allauth/app/v1/auth/signup"


@pytest.fixture
def session_token(client: Client) -> str:
    """Cria uma conta pelo fluxo real do app e devolve o token da sessão."""
    response = client.post(
        SIGNUP_URL,
        {"email": "aluno@example.com", "password": "uma-senha-boa-123"},
        content_type="application/json",
    )
    assert response.status_code == 200, response.content

    token: str = response.json()["meta"]["session_token"]

    return token


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup: None, django_db_blocker: pytest.FixtureRequest) -> None:
    """`Event` é `managed = False` (a tabela é do sotaque-database): nos testes, cria à mão."""
    with django_db_blocker.unblock(), connection.schema_editor() as editor:  # type: ignore[attr-defined]
        editor.create_model(Event)
