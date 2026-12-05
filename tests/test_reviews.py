from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from catalog.models import Expression, Lesson
from learning import api
from learning.models import ReviewCard
from learning.srs import schedule
from learning.tutor import MnemonicIn, TutorUnavailableError

pytestmark = pytest.mark.django_db


@pytest.fixture
def expression() -> Expression:
    lesson = Lesson.objects.create(language_id="fr", slug="teste", title="Teste", is_published=True)

    return Expression.objects.create(
        lesson=lesson, text="je suis allé", translation_pt="eu fui", note_pt="Passé composé."
    )


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def test_saving_an_expression_creates_one_card_due_tomorrow(
    client: Client, session_token: str, expression: Expression
) -> None:
    url = f"/api/v1/me/expressions/{expression.id}/card"

    first = client.post(url, headers=auth(session_token)).json()
    again = client.post(url, headers=auth(session_token)).json()

    assert first["id"] == again["id"]
    assert (first["front"], first["back"], first["box"], first["language"]) == (
        "je suis allé",
        "eu fui",
        1,
        "fr",
    )
    assert ReviewCard.objects.count() == 1


def test_cannot_save_an_expression_from_an_unpublished_lesson(
    client: Client, session_token: str, expression: Expression
) -> None:
    Lesson.objects.filter(id=expression.lesson_id).update(is_published=False)

    response = client.post(
        f"/api/v1/me/expressions/{expression.id}/card", headers=auth(session_token)
    )

    assert response.status_code == 404


def test_lists_only_cards_already_due(
    client: Client, session_token: str, expression: Expression
) -> None:
    card_id = client.post(
        f"/api/v1/me/expressions/{expression.id}/card", headers=auth(session_token)
    ).json()["id"]
    url = "/api/v1/me/languages/fr/reviews"

    assert client.get(url, headers=auth(session_token)).json() == {"due_total": 0, "cards": []}

    ReviewCard.objects.filter(id=card_id).update(due_at=timezone.now() - timedelta(minutes=1))
    due = client.get(url, headers=auth(session_token)).json()

    assert due["due_total"] == 1
    assert [card["id"] for card in due["cards"]] == [card_id]


def test_answering_moves_the_card_between_boxes(
    client: Client, session_token: str, expression: Expression
) -> None:
    card_id = client.post(
        f"/api/v1/me/expressions/{expression.id}/card", headers=auth(session_token)
    ).json()["id"]
    url = f"/api/v1/me/reviews/{card_id}"

    good = client.post(
        url, {"result": "good"}, content_type="application/json", headers=auth(session_token)
    ).json()
    again = client.post(
        url, {"result": "again"}, content_type="application/json", headers=auth(session_token)
    ).json()

    assert good["box"] == 2
    assert again["box"] == 1
    assert ReviewCard.objects.get(id=card_id).lapses == 1


def test_cannot_answer_someone_elses_card(
    client: Client, session_token: str, expression: Expression
) -> None:
    other = client.post(
        "/_allauth/app/v1/auth/signup",
        {"email": "outro@example.com", "password": "outra-senha-boa-123"},
        content_type="application/json",
    ).json()["meta"]["session_token"]
    card_id = client.post(
        f"/api/v1/me/expressions/{expression.id}/card", headers=auth(other)
    ).json()["id"]

    response = client.post(
        f"/api/v1/me/reviews/{card_id}",
        {"result": "good"},
        content_type="application/json",
        headers=auth(session_token),
    )

    assert response.status_code == 404


def test_schedule_follows_the_leitner_boxes() -> None:
    now = timezone.now()

    assert schedule(1, 0, "good", now) == (2, 0, now + timedelta(days=2))
    assert schedule(3, 0, "hard", now) == (3, 0, now + timedelta(days=4))
    assert schedule(4, 1, "again", now) == (1, 2, now + timedelta(days=1))
    assert schedule(5, 0, "good", now)[0] == 5


def test_the_third_miss_brings_a_tip(
    client: Client, session_token: str, expression: Expression, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[MnemonicIn] = []

    def fake(context: MnemonicIn) -> str:
        asked.append(context)
        return 'Pense em "sui" de sushi indo a pé.'

    monkeypatch.setattr(api, "ask_mnemonic", fake)
    card_id = client.post(
        f"/api/v1/me/expressions/{expression.id}/card", headers=auth(session_token)
    ).json()["id"]
    url = f"/api/v1/me/reviews/{card_id}"

    answers = [
        client.post(
            url, {"result": "again"}, content_type="application/json", headers=auth(session_token)
        ).json()
        for _ in range(3)
    ]

    assert [a["mnemonic"] for a in answers] == ["", "", 'Pense em "sui" de sushi indo a pé.']
    assert len(asked) == 1 and asked[0].card_back == "eu fui"


def test_without_the_tutor_the_answer_still_counts(
    client: Client, session_token: str, expression: Expression, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_: MnemonicIn) -> str:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "ask_mnemonic", down)
    card = ReviewCard.objects.create(
        user=User.objects.get(),
        language_id="fr",
        front="x",
        back="y",
        lapses=2,
        due_at=timezone.now(),
    )

    response = client.post(
        f"/api/v1/me/reviews/{card.id}",
        {"result": "again"},
        content_type="application/json",
        headers=auth(session_token),
    )

    assert response.status_code == 200
    assert response.json()["mnemonic"] == ""
    assert ReviewCard.objects.get(id=card.id).lapses == 3
