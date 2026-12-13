import pytest
from django.test import Client

from catalog.models import Lesson

URL = "/api/v1/me/languages/fr/lesson-progress"


@pytest.mark.django_db
def test_counts_the_saved_expressions_of_each_lesson(client: Client, session_token: str) -> None:
    headers = {"X-Session-Token": session_token}
    assert client.get(URL, headers=headers).status_code == 404  # ainda não estuda francês
    client.put(
        "/api/v1/me/languages/fr", {"level": "A1"}, content_type="application/json", headers=headers
    )
    lesson = Lesson.objects.filter(language_id="fr").order_by("position").first()
    assert lesson is not None
    expression = lesson.expressions.first()
    assert expression is not None
    client.post(f"/api/v1/me/expressions/{expression.pk}/card", headers=headers)

    rows = {row["lesson_id"]: row for row in client.get(URL, headers=headers).json()}

    assert rows[lesson.pk] == {"lesson_id": lesson.pk, "saved": 1, "total": 5}
    assert sum(row["saved"] for row in rows.values()) == 1
