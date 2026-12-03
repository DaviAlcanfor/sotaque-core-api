import pytest
from django.test import Client

from learning import api
from learning.models import ChatMessage, ReviewCard
from learning.tutor import Correction, TurnContext, TurnProposal, TutorUnavailableError

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/languages/fr/chat"
PASSE = Correction(
    original="je vais",
    corrected="je suis allé",
    category="grammar",
    explanation_pt="Passado pede passé composé.",
)


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


@pytest.fixture
def enrolled(client: Client, session_token: str) -> str:
    client.put(
        "/api/v1/me/languages/fr", {"level": "A2"}, "application/json", headers=auth(session_token)
    )
    return session_token


@pytest.fixture
def tutor(monkeypatch: pytest.MonkeyPatch) -> list[TurnContext]:
    """Agent-api falso: registra o contexto recebido e devolve uma correção fixa."""
    seen: list[TurnContext] = []

    def fake(context: TurnContext) -> TurnProposal:
        seen.append(context)
        return TurnProposal(reply="Super ! Quel film ?", corrections=[PASSE])

    monkeypatch.setattr(api, "ask_tutor", fake)
    return seen


def send(client: Client, token: str, text: str) -> dict[str, object]:
    response = client.post(URL, {"text": text}, "application/json", headers=auth(token))
    assert response.status_code == 200, response.content
    body: dict[str, object] = response.json()
    return body


def test_a_turn_saves_both_lines_with_the_corrections(
    client: Client, enrolled: str, tutor: list[TurnContext]
) -> None:
    body = send(client, enrolled, "Samedi je vais au cinéma.")

    assert body["sent"]["corrections"][0]["corrected"] == "je suis allé"  # type: ignore[index]
    assert body["reply"]["text"] == "Super ! Quel film ?"  # type: ignore[index]
    assert (tutor[0].language, tutor[0].level, tutor[0].history) == ("fr", "A2", [])
    history = client.get(URL, headers=auth(enrolled)).json()
    assert [m["role"] for m in history] == ["user", "assistant"]


def test_the_next_turn_sends_the_history_in_order(
    client: Client, enrolled: str, tutor: list[TurnContext]
) -> None:
    send(client, enrolled, "Bonjour")
    send(client, enrolled, "Ça va ?")

    assert [line.text for line in tutor[1].history] == ["Bonjour", "Super ! Quel film ?"]


def test_tutor_down_returns_503_and_saves_nothing(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_context: TurnContext) -> TurnProposal:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "ask_tutor", down)

    response = client.post(URL, {"text": "Bonjour"}, "application/json", headers=auth(enrolled))

    assert response.status_code == 503
    assert not ChatMessage.objects.exists()


def test_chat_needs_the_language_enrolled(
    client: Client, session_token: str, tutor: list[TurnContext]
) -> None:
    response = client.post(
        URL, {"text": "Bonjour"}, "application/json", headers=auth(session_token)
    )

    assert response.status_code == 404
    assert tutor == []


def test_corrections_become_review_cards_without_duplicates(
    client: Client, enrolled: str, tutor: list[TurnContext]
) -> None:
    send(client, enrolled, "Samedi je vais au cinéma.")
    send(client, enrolled, "Dimanche je vais au parc.")  # o mesmo erro de novo

    card = ReviewCard.objects.get()
    assert (card.front, card.back, card.box) == ('Corrija: "je vais"', "je suis allé", 1)
    assert card.note == "Passado pede passé composé."
    due = client.get("/api/v1/me/languages/fr/reviews", headers=auth(enrolled)).json()
    assert due["due_total"] == 0  # vence amanhã, não hoje
