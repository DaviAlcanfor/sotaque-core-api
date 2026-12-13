import pytest
from django.test import Client

from catalog.models import Lesson

pytestmark = pytest.mark.django_db

SEEDED_SLUGS = ["apresentacoes", "pedir-um-cafe", "na-padaria", "no-metro"]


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


def phrase_slugs(lessons: list[dict[str, str]]) -> list[str]:
    return [lesson["slug"] for lesson in lessons if lesson["kind"] == "phrases"]


def test_lists_only_published_lessons(client: Client) -> None:
    Lesson.objects.create(language_id="fr", slug="rascunho", title="Rascunho")

    lessons = client.get("/api/v1/catalog/languages/fr/lessons").json()

    assert phrase_slugs(lessons) == SEEDED_SLUGS
    assert "rascunho" not in {lesson["slug"] for lesson in lessons}


def test_every_language_has_seeded_lessons(client: Client) -> None:
    for code in ("en", "fr", "es", "it", "zh", "ar"):
        lessons = client.get(f"/api/v1/catalog/languages/{code}/lessons").json()
        extra = ["no-mercado-chines"] if code == "zh" else []
        assert phrase_slugs(lessons) == SEEDED_SLUGS + extra


def test_lesson_detail_brings_language_and_expressions(client: Client) -> None:
    seeded = Lesson.objects.get(language_id="zh", slug="pedir-um-cafe")

    lesson = client.get(f"/api/v1/catalog/lessons/{seeded.id}").json()

    assert lesson["language"]["tutor_name"] == "Lin"
    assert lesson["expressions"][2]["text"] == "多少钱？"
    assert lesson["expressions"][2]["romanization"] == "Duōshao qián?"


def test_unknown_language_is_404(client: Client) -> None:
    assert client.get("/api/v1/catalog/languages/xx/lessons").status_code == 404
