from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from catalog.groups import glyph_groups
from catalog.models import Glyph
from learning.models import ReviewCard

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/languages/ar/alphabet"


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


@pytest.fixture
def arabic(client: Client, session_token: str) -> str:
    client.put(
        "/api/v1/me/languages/ar", {"level": "A1"}, "application/json", headers=auth(session_token)
    )
    return session_token


def test_the_seed_has_the_28_arabic_letters_and_their_joins() -> None:
    letters = Glyph.objects.filter(language_id="ar")

    assert letters.count() == 28
    assert letters.first().symbol == "ا"  # type: ignore[union-attr]
    assert set(letters.filter(joins_next=False).values_list("symbol", flat=True)) == set("ادذرزو")
    assert letters.get(symbol="خ").example_word == "خبز"


def test_a_new_learner_starts_at_lesson_1_with_the_rest_locked(client: Client, arabic: str) -> None:
    body = client.get(URL, headers=auth(arabic)).json()

    assert (body["learned"], body["total"]) == (0, 28)
    assert len(body["lessons"]) == 12  # 28 letras, de 3 em 3 dentro de cada assunto
    assert [x["state"] for x in body["lessons"][:3]] == ["current", "locked", "locked"]
    assert [g["symbol"] for g in body["lessons"][0]["glyphs"]] == ["ا", "د", "ذ"]


def test_finishing_a_lesson_makes_cards_and_unlocks_the_next(client: Client, arabic: str) -> None:
    response = client.post(f"{URL}/lessons/1", headers=auth(arabic))

    assert response.status_code == 200
    body = response.json()
    assert [x["state"] for x in body["lessons"][:3]] == ["done", "current", "locked"]
    assert body["learned"] == 3
    cards = ReviewCard.objects.filter(glyph__isnull=False).order_by("glyph__position")
    assert [c.front for c in cards] == ["ا", "د", "ذ"]
    assert cards[1].note == "دب (dubb) = urso"
    assert all(c.due_at > timezone.now() for c in cards)  # voltam amanhã

    again = client.post(f"{URL}/lessons/1", headers=auth(arabic))
    assert again.status_code == 200 and ReviewCard.objects.count() == 3  # sem duplicar


def test_due_cards_show_on_their_lesson(client: Client, arabic: str) -> None:
    client.post(f"{URL}/lessons/1", headers=auth(arabic))
    ReviewCard.objects.filter(front="د").update(due_at=timezone.now() - timedelta(minutes=1))

    lesson = client.get(URL, headers=auth(arabic)).json()["lessons"][0]

    assert lesson["due"] == 1


def test_a_locked_lesson_cannot_be_finished(client: Client, arabic: str) -> None:
    assert client.post(f"{URL}/lessons/3", headers=auth(arabic)).status_code == 409
    assert client.post(f"{URL}/lessons/99", headers=auth(arabic)).status_code == 404


def test_the_track_needs_the_enrollment(client: Client, session_token: str) -> None:
    assert client.get(URL, headers=auth(session_token)).status_code == 404


def test_a_latin_language_has_a_sound_track(client: Client, session_token: str) -> None:
    client.put(
        "/api/v1/me/languages/fr", {"level": "A1"}, "application/json", headers=auth(session_token)
    )

    body = client.get("/api/v1/me/languages/fr/alphabet", headers=auth(session_token)).json()

    assert body["total"] == 18 and body["lessons"][0]["state"] == "current"


def test_chinese_characters_follow_topics_and_a_lesson_never_mixes_them(
    client: Client, session_token: str
) -> None:
    client.put(
        "/api/v1/me/languages/zh",
        {"level": "A1"},
        "application/json",
        headers=auth(session_token),
    )
    body = client.get("/api/v1/me/languages/zh/alphabet", headers=auth(session_token)).json()

    assert body["total"] == 68
    assert [g["slug"] for g in body["groups"]][:3] == ["numeros", "pessoas", "natureza"]
    assert all(g["title"] and g["about"] for g in body["groups"])
    for lesson in body["lessons"]:
        symbols = [g["symbol"] for g in lesson["glyphs"]]
        owners = {g.slug for g in glyph_groups("zh") if set(symbols) & set(g.symbols)}
        assert owners == {lesson["group"]}, symbols
        assert len(symbols) <= 3
    assert [g["symbol"] for g in body["lessons"][0]["glyphs"]] == ["一", "二", "三"]
    assert body["lessons"][3]["group"] == "numeros"  # 11 números: 3 + 3 + 3 + 2


def test_every_chinese_character_belongs_to_exactly_one_topic() -> None:
    listed = [s for g in glyph_groups("zh") for s in g.symbols]

    assert sorted(listed) == sorted(
        Glyph.objects.filter(language_id="zh").values_list("symbol", flat=True)
    )
    assert not Glyph.objects.filter(language_id="zh", group="").exists()
    assert list(Glyph.objects.filter(language_id="zh").values_list("symbol", flat=True)) == list(
        listed
    )


def test_arabic_letters_follow_topics_and_start_with_the_ones_that_do_not_join(
    client: Client, arabic: str
) -> None:
    body = client.get(URL, headers=auth(arabic)).json()

    assert body["total"] == 28
    assert [g["slug"] for g in body["groups"]][:2] == ["sem-ligacao", "barquinho"]
    assert [g["symbol"] for g in body["lessons"][0]["glyphs"]] == ["ا", "د", "ذ"]
    for lesson in body["lessons"]:
        owners = {
            g.slug
            for g in glyph_groups("ar")
            if {x["symbol"] for x in lesson["glyphs"]} & set(g.symbols)
        }
        assert owners == {lesson["group"]}
    # as seis primeiras são justamente as que não ligam à seguinte
    assert not any(g["joins_next"] for x in body["lessons"][:2] for g in x["glyphs"])


def test_every_arabic_letter_belongs_to_exactly_one_topic() -> None:
    listed = [s for g in glyph_groups("ar") for s in g.symbols]

    assert list(Glyph.objects.filter(language_id="ar").values_list("symbol", flat=True)) == list(
        listed
    )
    assert not Glyph.objects.filter(language_id="ar", group="").exists()


def test_the_last_chinese_topic_teaches_the_time_particles_in_two_lessons(
    client: Client, session_token: str
) -> None:
    client.put(
        "/api/v1/me/languages/zh",
        {"level": "A1"},
        "application/json",
        headers=auth(session_token),
    )
    body = client.get("/api/v1/me/languages/zh/alphabet", headers=auth(session_token)).json()

    last = [lesson for lesson in body["lessons"] if lesson["group"] == "tempo"]
    assert [[g["symbol"] for g in lesson["glyphs"]] for lesson in last] == [
        ["了", "过", "在"],
        ["的", "吧", "呢"],
    ]
    assert body["lessons"][-1]["group"] == "tempo"


def test_french_sounds_come_in_topics_with_four_examples_each(
    client: Client, session_token: str
) -> None:
    client.put(
        "/api/v1/me/languages/fr",
        {"level": "A1"},
        "application/json",
        headers=auth(session_token),
    )
    body = client.get("/api/v1/me/languages/fr/alphabet", headers=auth(session_token)).json()

    assert body["total"] == 18
    assert [g["slug"] for g in body["groups"]][:2] == ["vogais-acento", "vogais-bico"]
    for lesson in body["lessons"]:
        symbols = {g["symbol"] for g in lesson["glyphs"]}
        owners = {g.slug for g in glyph_groups("fr") if symbols & set(g.symbols)}
        assert owners == {lesson["group"]}, symbols
        for glyph in lesson["glyphs"]:
            assert len(glyph["examples"]) == 4
            assert all(e["word"] and e["meaning"] and e["image"] for e in glyph["examples"])
    nasal = next(lesson for lesson in body["lessons"] if lesson["group"] == "nasais")
    assert [g["symbol"] for g in nasal["glyphs"]] == ["an", "on", "in"]
