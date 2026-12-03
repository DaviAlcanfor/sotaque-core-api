import pytest
from django.db import DatabaseError
from django.test import Client

from analytics.events import pseudonym
from analytics.models import Event
from learning import api
from learning.tutor import Correction, TurnContext, TurnProposal

pytestmark = pytest.mark.django_db

URL = "/api/v1/internal/events"
KEY = {"X-Internal-Key": "internal-test"}
EVENT = {
    "user_id": "5511999998888",
    "occurred_at": "2026-12-02T12:00:00-03:00",
    "event_type": "message_sent",
    "channel": "whatsapp",
    "language": "fr",
    "level": "A2",
    "properties": {"kind": "audio", "seconds": 7},
}


def post(client: Client, body: object, headers: dict[str, str] | None = None) -> int:
    sent = KEY if headers is None else headers
    return client.post(URL, body, "application/json", headers=sent).status_code


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def types() -> list[str]:
    return list(Event.objects.order_by("event_id").values_list("event_type", flat=True))


def test_other_services_send_events_with_the_internal_key(client: Client) -> None:
    response = client.post(URL, {"events": [EVENT, EVENT]}, "application/json", headers=KEY)

    assert response.json() == {"accepted": 2}
    stored = set(Event.objects.values_list("user_id", flat=True))
    assert stored == {pseudonym("whatsapp", "5511999998888")}  # o mesmo aluno, sem o telefone
    assert "5511999998888" not in next(iter(stored))


def test_wrong_or_missing_key_is_refused(client: Client, settings: object) -> None:
    assert post(client, {"events": [EVENT]}, {"X-Internal-Key": "errada"}) == 401
    assert post(client, {"events": [EVENT]}, {}) == 401
    settings.INTERNAL_API_KEY = ""  # type: ignore[attr-defined]  # sem chave configurada, ninguém entra
    assert post(client, {"events": [EVENT]}, {"X-Internal-Key": ""}) == 401
    assert not Event.objects.exists()


@pytest.mark.parametrize(
    "change",
    [{"event_type": "page_view"}, {"channel": "sms"}, {"properties": {"text": {"nested": 1}}}],
)
def test_events_outside_the_catalog_are_422(client: Client, change: dict[str, object]) -> None:
    assert post(client, {"events": [EVENT | change]}) == 422


def test_app_records_signup_onboarding_and_level_up(client: Client, session_token: str) -> None:
    client.put(
        "/api/v1/me/languages/fr", {"level": "A1"}, "application/json", headers=auth(session_token)
    )
    client.put(
        "/api/v1/me/languages/fr", {"level": "B1"}, "application/json", headers=auth(session_token)
    )
    client.put(
        "/api/v1/me/languages/fr", {"level": "B1"}, "application/json", headers=auth(session_token)
    )

    assert types() == ["signed_up", "onboarding_done", "level_up"]
    level_up = Event.objects.get(event_type="level_up")
    assert level_up.properties == {"from": "A1", "to": "B1"}
    assert set(Event.objects.values_list("channel", flat=True)) == {"app"}
    assert "@" not in level_up.user_id  # pseudônimo, nunca o e-mail
    assert level_up.user_id != pseudonym("whatsapp", level_up.user_id)


def test_a_chat_turn_records_the_message_and_each_correction(
    client: Client, session_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    fix = Correction(
        original="je vais", corrected="je suis allé", category="grammar", explanation_pt="."
    )

    def tutor(_context: TurnContext) -> TurnProposal:
        return TurnProposal(reply="Super !", corrections=[fix])

    monkeypatch.setattr(api, "ask_tutor", tutor)
    client.put(
        "/api/v1/me/languages/fr", {"level": "A2"}, "application/json", headers=auth(session_token)
    )
    client.post(
        "/api/v1/me/languages/fr/chat",
        {"text": "Samedi je vais"},
        "application/json",
        headers=auth(session_token),
    )

    sent = Event.objects.get(event_type="message_sent")
    assert sent.properties == {"kind": "text", "chars": 14}  # o tamanho, nunca o texto
    assert Event.objects.get(event_type="correction_shown").properties == {"category": "grammar"}


def test_a_broken_events_table_never_breaks_the_chat(
    client: Client, session_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise DatabaseError("relation analytics.events does not exist")

    monkeypatch.setattr(Event.objects, "bulk_create", broken)
    monkeypatch.setattr(api, "ask_tutor", lambda _c: TurnProposal(reply="Super !"))
    client.put(
        "/api/v1/me/languages/fr", {"level": "A2"}, "application/json", headers=auth(session_token)
    )

    response = client.post(
        "/api/v1/me/languages/fr/chat",
        {"text": "Bonjour"},
        "application/json",
        headers=auth(session_token),
    )

    assert response.status_code == 200
    assert response.json()["reply"]["text"] == "Super !"
