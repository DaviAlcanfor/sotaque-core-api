import random
from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from catalog.models import Expression, Lesson
from learning.models import ReviewCard
from learning.quiz import build_quiz

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def empty_catalog() -> None:
    """O quiz tira alternativas do catálogo: sem as lições semeadas, o teste controla tudo."""
    Lesson.objects.all().delete()


@pytest.fixture
def user() -> User:
    return User.objects.create_user("aluno@example.com", "x")


def lesson_cards(user: User, n: int) -> list[ReviewCard]:
    lesson = Lesson.objects.create(language_id="fr", slug="l", title="L", is_published=True)
    cards = []
    for i in range(n):
        e = Expression.objects.create(
            lesson=lesson, text=f"phrase {i}", translation_pt=f"frase {i}"
        )
        cards.append(
            ReviewCard.objects.create(
                user=user,
                language_id="fr",
                expression=e,
                front=e.text,
                back=e.translation_pt,
                due_at=timezone.now(),
            )
        )
    return cards


def test_options_are_the_same_kind_as_the_answer(user: User) -> None:
    lesson_cards(user, 4)
    ReviewCard.objects.create(
        user=user,
        language_id="fr",
        front='Corrija: "je vais"',
        back="je suis allé",
        note="Passé composé.",
        due_at=timezone.now(),
    )

    questions = build_quiz(user, "fr", random.Random(1))

    meaning = [q for q in questions if q.instruction == "O que quer dizer?"]
    fix = next(q for q in questions if q.instruction == "Qual é a forma certa?")
    for q in meaning:
        assert all(o.startswith("frase ") for o in q.options)  # só traduções
        assert q.options[q.answer] == q.prompt.replace("phrase", "frase")
    assert fix.options[fix.answer] == "je suis allé"
    assert all(not o.startswith("frase ") for o in fix.options)  # só frases em francês
    assert fix.note == "Passé composé."
    assert all(len(set(q.options)) == 4 for q in questions)


def test_at_most_five_questions_due_first(user: User) -> None:
    cards = lesson_cards(user, 8)
    ReviewCard.objects.filter(pk=cards[7].pk).update(due_at=timezone.now() - timedelta(days=3))

    questions = build_quiz(user, "fr", random.Random(2))

    assert len(questions) == 5
    assert questions[0].card_id == cards[7].id


def test_a_card_without_three_plausible_wrong_options_is_left_out(user: User) -> None:
    lesson_cards(user, 2)  # só 1 alternativa errada possível

    assert build_quiz(user, "fr") == []


def test_quiz_route_needs_the_language_enrolled(client: Client, session_token: str) -> None:
    headers = {"X-Session-Token": session_token}
    url = "/api/v1/me/languages/fr/quiz"
    assert client.get(url, headers=headers).status_code == 404
    client.put("/api/v1/me/languages/fr", {"level": "A1"}, "application/json", headers=headers)
    assert client.get(url, headers=headers).json() == []
