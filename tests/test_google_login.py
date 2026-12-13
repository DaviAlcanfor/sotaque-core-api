from typing import Any

import pytest
from allauth.socialaccount.models import SocialAccount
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


@pytest.mark.django_db
def test_google_login_enters_the_account_that_already_has_this_email(
    client: Client, google: None
) -> None:
    """Conta criada com e-mail e senha: o "Entrar com Google" cai nela."""
    existing = User.objects.create_user(email="aluno@gmail.com", password="senha-forte-123")

    response = google_login(client)

    assert response.status_code == 200, response.content
    assert response.json()["meta"]["session_token"]
    assert User.objects.get() == existing


@pytest.mark.django_db
def test_google_login_does_not_take_over_an_account_when_google_did_not_verify_the_email(
    client: Client, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.SOCIALACCOUNT_PROVIDERS = {"google": {"APPS": [{"client_id": CLIENT_ID}]}}
    claims = {"sub": "999", "email": "aluno@gmail.com", "email_verified": False}
    monkeypatch.setattr(
        "allauth.socialaccount.providers.google.views._verify_and_decode",
        lambda *args, **kwargs: claims,
    )
    User.objects.create_user(email="aluno@gmail.com", password="senha-forte-123")

    response = google_login(client)

    assert response.status_code != 200
    assert not SocialAccount.objects.exists()
