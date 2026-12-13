from typing import Any

import pytest
from django.test import Client

from accounts.models import User

URL = "/_allauth/app/v1/auth/provider/token"
CLIENT_ID = "web.apps.googleusercontent.com"


def google_login(client: Client) -> Any:
    token = {"client_id": CLIENT_ID, "id_token": "token-do-google"}
    return client.post(
        URL,
        {"provider": "google", "process": "login", "token": token},
        content_type="application/json",
    )


@pytest.fixture
def google(settings: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Liga o provedor e troca só a conferência da assinatura, que iria até o Google."""
    settings.SOCIALACCOUNT_PROVIDERS = {"google": {"APPS": [{"client_id": CLIENT_ID}]}}
    claims = {"sub": "123", "email": "aluno@gmail.com", "email_verified": True}
    monkeypatch.setattr(
        "allauth.socialaccount.providers.google.views._verify_and_decode",
        lambda *args, **kwargs: claims,
    )


@pytest.mark.django_db
def test_google_login_creates_the_account_and_returns_a_session(
    client: Client, google: None
) -> None:
    for _ in range(2):  # a segunda vez entra na mesma conta
        response = google_login(Client())
        assert response.status_code == 200, response.content
        assert response.json()["meta"]["session_token"]

    assert User.objects.get().email == "aluno@gmail.com"


@pytest.mark.django_db
def test_google_login_is_off_without_a_client_id(client: Client) -> None:
    assert google_login(client).status_code == 400
    assert not User.objects.exists()
