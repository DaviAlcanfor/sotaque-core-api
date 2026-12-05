from datetime import timedelta

import pytest
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from accounts.models import ChatLink, PairingCode, User
from learning.models import Enrollment, ReviewCard

pytestmark = pytest.mark.django_db

KEY = {"X-Internal-Key": "internal-test"}
LINK_URL = "/api/v1/internal/chat-links"


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


@pytest.fixture(autouse=True)
def fresh_cache() -> None:
    cache.clear()


def new_code(client: Client, token: str) -> str:
    response = client.post("/api/v1/me/chat-link/code", headers=auth(token))
    assert response.status_code == 200
    code: str = response.json()["code"]
    return code


def link(client: Client, body: dict[str, object]) -> tuple[int, dict[str, object]]:
    response = client.post(LINK_URL, body, "application/json", headers=KEY)
    return response.status_code, response.json()


def test_the_code_links_the_chat_and_brings_languages_and_cards(
    client: Client, session_token: str
) -> None:
    code = new_code(client, session_token)
    due = (timezone.now() + timedelta(days=2)).isoformat()
    card = {"language": "fr", "front": 'Corrija: "je vais"', "back": "je suis allé"}

    status, body = link(
        client,
        {
            "code": code,
            "chat_user_id": "whatsapp:abc",
            "name": "Bia",
            "learners": [{"language": "fr", "level": "A2"}, {"language": "ar", "level": "A1"}],
            "cards": [
                {**card, "box": 3, "lapses": 1, "due_at": due},
                {**card, "box": 3, "lapses": 1, "due_at": due},  # repetido: entra uma vez
                {
                    "language": "ar",
                    "front": "ب",
                    "back": "bā'",
                    "symbol": "ب",
                    "box": 1,
                    "lapses": 0,
                    "due_at": due,
                },
            ],
        },
    )

    assert status == 200
    assert body == {"first_name": "Bia", "cards_imported": 2}
    me = client.get("/api/v1/me", headers=auth(session_token)).json()
    assert me["chat_linked"] is True
    assert {(e["language"], e["level"]) for e in me["enrollments"]} == {("fr", "A2"), ("ar", "A1")}
    assert ReviewCard.objects.get(language_id="fr").box == 3
    assert ReviewCard.objects.get(language_id="ar").glyph is not None  # conta na trilha
    assert not PairingCode.objects.exists()  # o código só vale uma vez


def test_an_existing_enrollment_keeps_its_level(client: Client, session_token: str) -> None:
    client.put(
        "/api/v1/me/languages/fr", {"level": "B1"}, "application/json", headers=auth(session_token)
    )
    code = new_code(client, session_token)

    link(
        client,
        {
            "code": code,
            "chat_user_id": "whatsapp:abc",
            "learners": [{"language": "fr", "level": "A1"}],
        },
    )

    assert Enrollment.objects.get().level == "B1"


def test_a_wrong_or_expired_code_is_refused(client: Client, session_token: str) -> None:
    code = new_code(client, session_token)
    PairingCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

    assert link(client, {"code": code, "chat_user_id": "whatsapp:abc"})[0] == 404
    assert not ChatLink.objects.exists()


def test_guessing_codes_is_blocked(client: Client, session_token: str) -> None:
    code = new_code(client, session_token)
    for _ in range(5):
        link(
            client,
            {"code": "000000" if code != "000000" else "111111", "chat_user_id": "whatsapp:abc"},
        )

    assert link(client, {"code": code, "chat_user_id": "whatsapp:abc"})[0] == 429


def test_a_linked_account_gets_no_new_code(client: Client, session_token: str) -> None:
    code = new_code(client, session_token)
    assert link(client, {"code": code, "chat_user_id": "whatsapp:abc"})[0] == 200

    assert client.post("/api/v1/me/chat-link/code", headers=auth(session_token)).status_code == 409


def test_a_chat_already_linked_is_refused(client: Client, session_token: str) -> None:
    code = new_code(client, session_token)
    other = User.objects.create_user(email="outra@sotaque.app", password="senha-forte-123")
    ChatLink.objects.create(user=other, chat_user_id="whatsapp:abc")

    assert link(client, {"code": code, "chat_user_id": "whatsapp:abc"})[0] == 409


def test_the_internal_route_needs_the_key(client: Client) -> None:
    response = client.post(LINK_URL, {"code": "123456", "chat_user_id": "x"}, "application/json")

    assert response.status_code == 401
