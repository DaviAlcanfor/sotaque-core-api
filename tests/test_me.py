import pytest
from django.test import Client

from catalog.models import Expression
from learning.models import ReviewCard

pytestmark = pytest.mark.django_db


def test_me_requires_a_session(client: Client) -> None:
    assert client.get("/api/v1/me").status_code == 401


def test_me_after_signup_has_no_languages_yet(client: Client, session_token: str) -> None:
    response = client.get("/api/v1/me", headers={"X-Session-Token": session_token})

    assert response.status_code == 200
    assert response.json() == {
        "email": "aluno@example.com",
        "first_name": "",
        "interests": [],
        "interest_details": {},
        "chat_linked": False,
        "enrollments": [],
    }


def test_enrolling_twice_updates_the_level(client: Client, session_token: str) -> None:
    headers = {"X-Session-Token": session_token}
    url = "/api/v1/me/languages/fr"

    client.put(url, {"level": "A1"}, content_type="application/json", headers=headers)
    response = client.put(url, {"level": "A2"}, content_type="application/json", headers=headers)

    assert response.json()["level"] == "A2"
    enrollments = client.get("/api/v1/me", headers=headers).json()["enrollments"]
    assert [(e["language"], e["level"]) for e in enrollments] == [("fr", "A2")]


def test_cannot_enroll_in_unknown_language(client: Client, session_token: str) -> None:
    response = client.put(
        "/api/v1/me/languages/xx",
        {},
        content_type="application/json",
        headers={"X-Session-Token": session_token},
    )

    assert response.status_code == 404


def test_leaving_a_language_removes_it_and_its_cards(client: Client, session_token: str) -> None:
    headers = {"X-Session-Token": session_token}
    for code in ("fr", "en"):
        client.put(
            f"/api/v1/me/languages/{code}",
            {"level": "A1"},
            content_type="application/json",
            headers=headers,
        )
    english = Expression.objects.filter(lesson__language_id="en").first()
    french = Expression.objects.filter(lesson__language_id="fr").first()
    assert english is not None and french is not None
    for expression in (english, french):
        client.post(f"/api/v1/me/expressions/{expression.pk}/card", headers=headers)

    response = client.delete("/api/v1/me/languages/en", headers=headers)
    again = client.delete("/api/v1/me/languages/en", headers=headers)

    assert response.status_code == 204
    assert again.status_code == 204
    enrollments = client.get("/api/v1/me", headers=headers).json()["enrollments"]
    assert [e["language"] for e in enrollments] == ["fr"]
    assert list(ReviewCard.objects.values_list("language_id", flat=True)) == ["fr"]
