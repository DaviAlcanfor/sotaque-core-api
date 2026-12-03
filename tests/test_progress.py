from datetime import date, timedelta

import pytest
from django.test import Client

from catalog.models import Expression, Lesson
from learning import api
from learning.models import ReviewCard
from learning.progress import streak
from learning.tutor import Correction, TurnContext, TurnProposal

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/languages/fr/progress"
TODAY = date(2026, 12, 3)


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def days_ago(*offsets: int) -> set[date]:
    return {TODAY - timedelta(days=o) for o in offsets}


def test_streak_counts_consecutive_days_up_to_today() -> None:
    assert streak(days_ago(0, 1, 2), TODAY) == 3
    assert streak(days_ago(1, 2), TODAY) == 2  # hoje ainda dá tempo de estudar
    assert streak(days_ago(0, 2, 3), TODAY) == 1  # ontem quebrou
    assert streak(days_ago(2, 3), TODAY) == 0
    assert streak(set(), TODAY) == 0


def test_progress_needs_the_language_enrolled(client: Client, session_token: str) -> None:
    assert client.get(URL, headers=auth(session_token)).status_code == 404


def test_progress_is_built_from_chat_and_reviews(
    client: Client, session_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = auth(session_token)
    client.put("/api/v1/me/languages/fr", {"level": "A2"}, "application/json", headers=headers)

    def tutor(_context: TurnContext) -> TurnProposal:
        fixes = [
            Correction(
                original="je vais", corrected="je suis allé", category="grammar", explanation_pt="."
            ),
            Correction(original="le", corrected="la", category="vocabulary", explanation_pt="."),
        ]
        return TurnProposal(reply="Super !", corrections=fixes)

    monkeypatch.setattr(api, "ask_tutor", tutor)
    chat = "/api/v1/me/languages/fr/chat"
    client.post(chat, {"text": "Samedi je vais"}, "application/json", headers=headers)
    client.post(chat, {"text": "Hier je vais"}, "application/json", headers=headers)

    lesson = Lesson.objects.create(language_id="fr", slug="t", title="T", is_published=True)
    expression = Expression.objects.create(lesson=lesson, text="bonjour", translation_pt="olá")
    card = client.post(f"/api/v1/me/expressions/{expression.id}/card", headers=headers).json()
    for result in ("good", "good", "again", "good"):
        client.post(
            f"/api/v1/me/reviews/{card['id']}",
            {"result": result},
            "application/json",
            headers=headers,
        )
    ReviewCard.objects.filter(front='Corrija: "le"').update(box=5)

    body = client.get(URL, headers=headers).json()

    assert body["streak_days"] == 1
    assert body["week"][-1]["activities"] == 2 + 4  # 2 falas + 4 revisões, hoje
    assert [d["activities"] for d in body["week"][:-1]] == [0] * 6
    assert body["accuracy"] == 0.75
    assert body["cards_total"] == 3  # 2 das correções + 1 guardado da lição
    assert body["cards_mastered"] == 1
    assert body["mistakes"] == [
        {"category": "grammar", "count": 2},
        {"category": "vocabulary", "count": 2},
    ]


def test_no_reviews_means_no_accuracy_yet(client: Client, session_token: str) -> None:
    headers = auth(session_token)
    client.put("/api/v1/me/languages/fr", {"level": "A1"}, "application/json", headers=headers)

    body = client.get(URL, headers=headers).json()

    assert body["accuracy"] is None
    assert body["streak_days"] == 0
    weekdays = [d["weekday"] for d in body["week"]]
    assert len(weekdays) == 7 and sorted(weekdays) == [1, 2, 3, 4, 5, 6, 7]
