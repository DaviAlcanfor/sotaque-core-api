from typing import Any

import pytest
from django.test import Client

from accounts.models import Interest
from catalog.models import Language, Lesson, LessonTopic, Pick

pytestmark = pytest.mark.django_db


def auth(token: str) -> dict[str, Any]:
    return {"HTTP_X_SESSION_TOKEN": token}


def like(client: Client, token: str, *interests: str) -> None:
    client.put(
        "/api/v1/me/profile",
        {"first_name": "Davi", "interests": list(interests)},
        content_type="application/json",
        **auth(token),
    )


def test_every_language_has_interest_vocabulary_and_picks_with_known_interests() -> None:
    known = set(Interest.values)
    for language in Language.objects.all():
        lessons = Lesson.objects.filter(language=language, topic=LessonTopic.INTERESTS)
        assert lessons.count() >= 6, language
        for lesson in lessons:
            assert set(lesson.interests) <= known and lesson.interests, lesson
            assert lesson.expressions.exclude(image="").count() == lesson.expressions.count()
        picks = Pick.objects.filter(language=language)
        assert picks.filter(kind="creator").exists() and picks.filter(kind="music").exists()
        for pick in picks:
            assert set(pick.interests) <= known, pick


def test_interest_lessons_stay_out_of_the_public_topics() -> None:
    response = Client().get("/api/v1/catalog/languages/fr/lessons")

    assert all(row["topic"] != "interesses" for row in response.json())


def test_discover_puts_what_matches_your_interests_first(
    client: Client, session_token: str
) -> None:
    client.put(
        "/api/v1/me/languages/fr", {}, content_type="application/json", **auth(session_token)
    )
    like(client, session_token, "games")

    body = client.get("/api/v1/me/languages/fr/discover", **auth(session_token)).json()

    assert body["lessons"][0]["slug"] == "interesse-games" and body["lessons"][0]["for_you"]
    assert not any(row["for_you"] for row in body["lessons"][1:])
    first = body["picks"][0]
    assert first["for_you"] and first["title"] in ("Squeezie", "Gotaga")
    assert first["url"].startswith("https://www.youtube.com/results?search_query=")
    series = next(row for row in body["picks"] if row["kind"] == "series")
    assert series["url"].startswith("https://www.google.com/search?q=")


def test_interest_lesson_opens_and_saves_like_any_other(client: Client, session_token: str) -> None:
    client.put(
        "/api/v1/me/languages/es", {}, content_type="application/json", **auth(session_token)
    )
    lesson = Lesson.objects.get(language_id="es", slug="interesse-futebol")

    opened = client.get(f"/api/v1/catalog/lessons/{lesson.pk}").json()
    saved = client.post(f"/api/v1/me/lessons/{lesson.pk}/cards", **auth(session_token))

    assert (
        opened["expressions"][0]["text"] == "el balón" and opened["expressions"][0]["image"] == "⚽"
    )
    assert len(saved.json()) == 6


def test_discover_needs_the_language(client: Client, session_token: str) -> None:
    response = client.get("/api/v1/me/languages/it/discover", **auth(session_token))

    assert response.status_code == 404
