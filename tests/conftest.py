import pytest
from django.test import Client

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
