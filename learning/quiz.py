"""Quiz de múltipla escolha montado dos cartões do aluno, sem modelo de IA.

Responder usa a mesma rota da revisão (`POST /me/reviews/{id}`): acertar ou errar no quiz
move o cartão nas caixas de Leitner e conta no progresso.
"""

import random
from dataclasses import dataclass

from accounts.models import User
from catalog.models import Expression
from learning.models import ReviewCard

QUIZ_SIZE = 5
WRONG_OPTIONS = 3


@dataclass(frozen=True)
class QuizQuestion:
    card_id: int
    instruction: str
    prompt: str
    options: list[str]
    answer: int  # índice da certa em `options`
    note: str


def build_quiz(
    user: User,
    code: str,
    rng: random.Random | None = None,
    lesson_id: int | None = None,
    expression_id: int | None = None,
) -> list[QuizQuestion]:
    """Até 5 perguntas, dos cartões que vencem antes. As alternativas erradas são do mesmo tipo
    da certa: tradução com tradução (cartão de lição), frase no idioma com frase no idioma
    (cartão de correção). Cartão sem 3 alternativas plausíveis fica de fora."""
    rng = rng or random.Random()
    mine = ReviewCard.objects.filter(user=user, language_id=code)
    if lesson_id is not None:
        mine = mine.filter(expression__lesson_id=lesson_id)
    cards = list(mine.order_by("due_at", "id"))
    # A frase em que o aluno tocou vem primeiro.
    cards.sort(key=lambda c: expression_id is None or c.expression_id != expression_id)
    published = Expression.objects.filter(lesson__language_id=code, lesson__is_published=True)
    translations = {c.back for c in cards if c.expression_id} | set(
        published.values_list("translation_pt", flat=True)
    )
    phrases = {c.back for c in cards if not c.expression_id} | set(
        published.values_list("text", flat=True)
    )

    questions: list[QuizQuestion] = []
    for card in cards:
        meaning = card.expression_id is not None  # o verso é a tradução em português
        pool = sorted((translations if meaning else phrases) - {card.back})
        if len(pool) < WRONG_OPTIONS:
            continue
        options = [*rng.sample(pool, WRONG_OPTIONS), card.back]
        rng.shuffle(options)
        questions.append(
            QuizQuestion(
                card_id=card.id,
                instruction="O que quer dizer?" if meaning else "Qual é a forma certa?",
                prompt=card.front,
                options=options,
                answer=options.index(card.back),
                note=card.note,
            )
        )
        if len(questions) == QUIZ_SIZE:
            break
    return questions
