import urllib.error
import urllib.request
from email.message import Message
from typing import TYPE_CHECKING

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from analytics.models import Event
from learning import api
from learning import tutor as tutor_client
from learning.models import ChatMessage, Enrollment, ReviewCard
from learning.tutor import (
    Correction,
    LiveContext,
    LiveSession,
    NoSpeechError,
    TurnContext,
    TurnProposal,
    TutorUnavailableError,
)

if TYPE_CHECKING:  # tipo da resposta do Client de teste, só existe nos stubs
    from django.test.client import _MonkeyPatchedWSGIResponse as TestHttpResponse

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


AUDIO_URL = "/api/v1/me/languages/fr/chat/audio"


def send_audio(client: Client, token: str, data: bytes = b"m4a") -> "TestHttpResponse":
    audio = SimpleUploadedFile("fala.m4a", data, content_type="audio/mp4")
    return client.post(AUDIO_URL, {"audio": audio}, headers=auth(token))


def test_audio_is_transcribed_and_runs_the_same_turn(
    client: Client, enrolled: str, tutor: list[TurnContext], monkeypatch: pytest.MonkeyPatch
) -> None:
    got: list[tuple[str, str, bytes]] = []

    def fake(language: str, filename: str, audio: bytes) -> str:
        got.append((language, filename, audio))
        return "Samedi je vais au cinéma."

    monkeypatch.setattr(api, "transcribe", fake)

    body = send_audio(client, enrolled).json()

    assert got == [("fr", "fala.m4a", b"m4a")]
    assert tutor[0].text == "Samedi je vais au cinéma."
    assert body["sent"]["text"] == "Samedi je vais au cinéma."
    assert body["sent"]["corrections"][0]["corrected"] == "je suis allé"


def test_silent_audio_is_422_and_saves_nothing(
    client: Client, enrolled: str, tutor: list[TurnContext], monkeypatch: pytest.MonkeyPatch
) -> None:
    def silent(*_args: object) -> str:
        raise NoSpeechError

    monkeypatch.setattr(api, "transcribe", silent)

    assert send_audio(client, enrolled).status_code == 422
    assert tutor == []
    assert not ChatMessage.objects.exists()


def test_oversized_audio_is_413(
    client: Client, enrolled: str, tutor: list[TurnContext], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "MAX_AUDIO_BYTES", 2)

    assert send_audio(client, enrolled, b"grande").status_code == 413


def test_agent_422_on_transcription_means_no_speech(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise urllib.error.HTTPError("http://agents", 422, "no speech", Message(), None)

    monkeypatch.setattr(urllib.request, "urlopen", refuse)

    with pytest.raises(NoSpeechError):
        tutor_client.transcribe("fr", "a.m4a", b"x")


LIVE_URL = "/api/v1/me/languages/fr/live"


def test_live_relays_the_ephemeral_session_with_a_pseudonym(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[LiveContext] = []

    def fake(context: LiveContext) -> LiveSession:
        seen.append(context)
        return LiveSession(client_secret="ek_1", expires_at=1767000000, url="wss://x/realtime")

    monkeypatch.setattr(api, "open_live", fake)

    response = client.post(LIVE_URL, headers=auth(enrolled))

    assert response.status_code == 200, response.content
    assert response.json() == {
        "client_secret": "ek_1",
        "expires_at": 1767000000,
        "url": "wss://x/realtime",
    }
    assert seen[0].language == "fr" and seen[0].level == "A2"
    assert "@" not in seen[0].safety_id and len(seen[0].safety_id) == 24


def test_live_needs_enrollment(client: Client, session_token: str) -> None:
    response = client.post(LIVE_URL, headers=auth(session_token))

    assert response.status_code == 404


def test_live_when_agents_is_down_is_503(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_context: LiveContext) -> LiveSession:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "open_live", down)

    assert client.post(LIVE_URL, headers=auth(enrolled)).status_code == 503


def test_agents_dropping_the_connection_is_unavailable_not_500(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import http.client

    def dropped(*_args: object, **_kwargs: object) -> object:
        raise http.client.RemoteDisconnected("Remote end closed connection without response")

    monkeypatch.setattr(urllib.request, "urlopen", dropped)

    with pytest.raises(TutorUnavailableError):
        tutor_client.ask_tutor(TurnContext(language="fr", level="A2", text="salut"))


TRANSCRIPT_URL = "/api/v1/me/languages/fr/live/transcript"


def test_live_transcript_joins_the_chat_and_the_progress(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "correct_call", lambda _context: [])
    lines = [
        {"role": "assistant", "text": "Salut ! Ça va ?"},
        {"role": "user", "text": "Ça va bien"},
        {"role": "assistant", "text": "Super."},
    ]

    response = client.post(
        TRANSCRIPT_URL,
        {"lines": lines, "seconds": 95},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert response.status_code == 200, response.content
    assert response.json() == []
    history = client.get(URL, headers=auth(enrolled)).json()
    assert [(m["role"], m["text"]) for m in history] == [(x["role"], x["text"]) for x in lines]
    week = client.get("/api/v1/me/languages/fr/progress", headers=auth(enrolled)).json()["week"]
    assert week[-1]["activities"] == 1  # só a fala do aluno conta, como no chat
    call = Event.objects.get(event_type="live_call")
    assert call.properties == {"seconds": 95, "turns": 1}  # tamanho, nunca o texto


def test_live_transcript_rejects_an_empty_call(client: Client, enrolled: str) -> None:
    response = client.post(
        TRANSCRIPT_URL,
        {"lines": [], "seconds": 3},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert response.status_code == 422
    assert not ChatMessage.objects.exists()


def test_a_live_call_mistake_lands_on_its_line_and_becomes_a_card(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []

    def tutor(context: tutor_client.CallCorrectionIn) -> list[Correction]:
        seen.append(context.lines)
        return [PASSE]

    monkeypatch.setattr(api, "correct_call", tutor)
    lines = [
        {"role": "user", "text": "Samedi je vais au cinéma"},
        {"role": "assistant", "text": "Ah oui ?"},
        {"role": "user", "text": "Oui"},
    ]

    response = client.post(
        TRANSCRIPT_URL,
        {"lines": lines, "seconds": 40},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert [c["corrected"] for c in response.json()] == ["je suis allé"]  # a tela mostra
    assert seen == [["Samedi je vais au cinéma", "Oui"]]  # só o que o aluno falou
    history = client.get(URL, headers=auth(enrolled)).json()
    assert [len(m["corrections"]) for m in history] == [1, 0, 0]
    assert ReviewCard.objects.get().back == "je suis allé"
    assert Event.objects.filter(event_type="correction_shown").count() == 1


def test_a_live_call_is_saved_even_when_the_tutor_is_down(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_context: tutor_client.CallCorrectionIn) -> list[Correction]:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "correct_call", down)

    response = client.post(
        TRANSCRIPT_URL,
        {"lines": [{"role": "user", "text": "Bonjour"}], "seconds": 5},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert response.status_code == 200
    assert response.json() == []
    assert ChatMessage.objects.count() == 1


def test_the_tutor_gets_the_learner_interests(
    client: Client, enrolled: str, tutor: list[TurnContext]
) -> None:
    client.put(
        "/api/v1/me/profile",
        {"first_name": "Davi", "interests": ["games"]},
        "application/json",
        headers=auth(enrolled),
    )

    send(client, enrolled, "Salut")

    assert tutor[-1].interests == ["games"] and tutor[-1].learner_name == "Davi"


def test_a_caption_is_translated(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "translate", lambda language, text: f"[{language}] Que legal!")

    response = client.post(
        "/api/v1/me/languages/fr/live/translation",
        {"text": "Ah, sympa !"},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert response.json() == {"text_pt": "[fr] Que legal!"}


def test_without_the_tutor_the_caption_translation_is_503(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_language: str, _text: str) -> str:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "translate", down)

    response = client.post(
        "/api/v1/me/languages/fr/live/translation",
        {"text": "Ah, sympa !"},
        content_type="application/json",
        headers=auth(enrolled),
    )

    assert response.status_code == 503


def test_conversations_can_be_revisited_and_searched(client: Client, enrolled: str) -> None:
    user = Enrollment.objects.get().user
    for session, text in ((1, "bonjour le chat"), (2, "au marché")):
        ChatMessage.objects.create(
            user=user, language_id="fr", session=session, role="user", text=text
        )
    headers = auth(enrolled)

    sessions = client.get(f"{URL}/sessions", headers=headers).json()
    latest = client.get(URL, headers=headers).json()
    first = client.get(f"{URL}?session=1", headers=headers).json()
    found = client.get(f"{URL}/search?q=chat", headers=headers).json()

    assert [(s["session"], s["title"]) for s in sessions] == [
        (2, "au marché"),
        (1, "bonjour le chat"),
    ]
    assert [m["text"] for m in latest] == ["au marché"]
    assert [m["text"] for m in first] == ["bonjour le chat"]
    assert [(m["session"], m["text"]) for m in found] == [(1, "bonjour le chat")]
