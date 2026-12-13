from typing import Any

import pytest
from django.test import Client

from catalog.models import Glyph, Language, Lesson
from learning import api as learning_api
from learning.models import Enrollment, ReviewCard
from learning.placement import bank, placement_test, speaking_score

pytestmark = pytest.mark.django_db


def auth(token: str) -> dict[str, Any]:
    return {"HTTP_X_SESSION_TOKEN": token}


def enroll(client: Client, token: str, code: str) -> None:
    client.put(f"/api/v1/me/languages/{code}", {}, content_type="application/json", **auth(token))


def test_every_language_has_vocabulary_grammar_sounds_and_a_placement_test() -> None:
    for language in Language.objects.all():
        lessons = Lesson.objects.filter(language=language, is_published=True)
        assert lessons.filter(kind="vocabulary").exists(), language
        assert lessons.filter(kind="grammar").exclude(body_pt="").exists(), language
        assert Glyph.objects.filter(language=language).exists(), language
        test = placement_test(language.code)
        assert len(test.choices) == 8 and test.writing and test.speaking


def test_opening_a_lesson_saves_everything_once_and_quizzes_the_tapped_phrase_first(
    client: Client, session_token: str
) -> None:
    enroll(client, session_token, "fr")
    lesson = Lesson.objects.get(language_id="fr", slug="vocab-comida")
    url = f"/api/v1/me/lessons/{lesson.pk}/cards"

    for _ in range(2):
        response = client.post(url, **auth(session_token))
    assert len(response.json()) == lesson.expressions.count() == ReviewCard.objects.count()

    tapped = list(lesson.expressions.all())[4]
    quiz = client.get(
        f"/api/v1/me/languages/fr/quiz?lesson_id={lesson.pk}&expression_id={tapped.pk}",
        **auth(session_token),
    ).json()
    assert quiz[0]["prompt"] == tapped.text


def test_general_review_mixes_languages_and_own_cards_can_be_deleted(
    client: Client, session_token: str
) -> None:
    for code in ("fr", "zh"):
        enroll(client, session_token, code)
        client.post(
            f"/api/v1/me/languages/{code}/cards",
            {"front": "a", "back": "b"},
            content_type="application/json",
            **auth(session_token),
        )

    due = client.get("/api/v1/me/reviews", **auth(session_token)).json()
    assert {card["language"] for card in due["cards"]} == {"fr", "zh"}

    card = due["cards"][0]["id"]
    assert client.delete(f"/api/v1/me/cards/{card}", **auth(session_token)).status_code == 204
    assert (
        len(client.get("/api/v1/me/languages/zh/cards", **auth(session_token)).json())
        + len(client.get("/api/v1/me/languages/fr/cards", **auth(session_token)).json())
        == 1
    )


def test_placement_scores_each_area_and_enrolls_at_the_suggested_level(
    client: Client, session_token: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(learning_api, "correct_call", lambda context: [])
    content = bank()["fr"]

    response = client.post(
        "/api/v1/me/languages/fr/placement",
        {
            "reading": [item["options"][0] for item in content["reading"]],
            "vocabulary": [item["options"][0] for item in content["vocabulary"][:2]],
            "writing": ["J'habite au Brésil.", ""],
            "speaking": [],
        },
        content_type="application/json",
        **auth(session_token),
    )

    assert response.json() == {
        "level": "B1",
        "scores": {"reading": 100, "vocabulary": 50, "writing": 50},
    }
    assert Enrollment.objects.get().level == "B1"


def test_speaking_score_ignores_punctuation_and_accents() -> None:
    assert speaking_score("Je voudrais un café !", "je voudrais un cafe") == 100
    assert speaking_score("Je voudrais un café", "") == 0


def test_profile_keeps_which_games_only_for_marked_interests(
    client: Client, session_token: str
) -> None:
    payload = {
        "first_name": "Davi",
        "interests": ["games"],
        "interest_details": {"games": ["Elden Ring"], "series": ["Dark"]},
    }
    client.put(
        "/api/v1/me/profile", payload, content_type="application/json", **auth(session_token)
    )

    me = client.get("/api/v1/me", **auth(session_token)).json()
    assert me["interest_details"] == {"games": ["Elden Ring"]}


def test_phrases_come_split_into_grammar_blocks(client: Client) -> None:
    lesson = Lesson.objects.get(language_id="zh", slug="gramatica-ordem")

    detail = client.get(f"/api/v1/catalog/lessons/{lesson.id}").json()

    assert [(b["text"], b["role"]) for b in detail["expressions"][0]["blocks"]] == [
        ("我", "subject"),
        ("喝", "verb"),
        ("茶", "object"),
    ]
