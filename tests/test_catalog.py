import pytest
from django.test import Client

from catalog.models import Lesson

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_lesson(django_db_setup: None, django_db_blocker: object) -> Lesson:
    from django.core.management import call_command

    call_command("loaddata", "demo_fr")

    return Lesson.objects.get(slug="na-padaria")


def test_lists_the_six_seeded_languages_in_order(client: Client) -> None:
    languages = client.get("/api/v1/catalog/languages").json()

    assert [lang["code"] for lang in languages] == ["en", "fr", "es", "it", "zh", "ar"]
    assert [lang["tutor_name"] for lang in languages] == [
        "Sam",
        "Camille",
        "Lucía",
        "Luca",
        "Lin",
        "Layla",
    ]
    arabic = languages[-1]
    assert arabic["text_direction"] == "rtl"
    assert arabic["writing_system"] == "different_alphabet"


def test_lists_only_published_lessons(client: Client, demo_lesson: Lesson) -> None:
    Lesson.objects.create(language_id="fr", slug="rascunho", title="Rascunho")

    lessons = client.get("/api/v1/catalog/languages/fr/lessons").json()

    assert [lesson["slug"] for lesson in lessons] == ["na-padaria"]


def test_lesson_detail_brings_language_and_expressions(client: Client, demo_lesson: Lesson) -> None:
    lesson = client.get(f"/api/v1/catalog/lessons/{demo_lesson.id}").json()

    assert lesson["language"]["tutor_name"] == "Camille"
    assert lesson["expressions"][2]["text"] == "C'est combien ?"


def test_unknown_language_is_404(client: Client) -> None:
    assert client.get("/api/v1/catalog/languages/xx/lessons").status_code == 404
