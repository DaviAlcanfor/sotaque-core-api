"""Trilha de escrita (árabe e chinês): lições de três letras, liberadas uma depois da outra.

O estado do aluno não tem tabela própria: uma lição está feita quando as letras dela já viraram
cartões de revisão (`ReviewCard.glyph`). Concluir a lição é criar esses cartões.
"""

from dataclasses import dataclass
from itertools import groupby
from typing import Literal

from django.utils import timezone

from accounts.models import User
from catalog.groups import GlyphGroup, glyph_groups
from catalog.models import Glyph
from learning.models import ReviewCard
from learning.srs import BOX_INTERVALS, FIRST_BOX

ALPHABET_LESSON_SIZE = 3  # o mesmo LESSON_BATCH do agents; uma lição nunca mistura assuntos

LessonState = Literal["done", "current", "locked"]


@dataclass(frozen=True)
class AlphabetLesson:
    number: int
    state: LessonState
    due: int  # cartões desta lição que vencem hoje
    glyphs: list[Glyph]
    group: str = ""  # assunto (chinês); vazio quando o idioma não tem


@dataclass(frozen=True)
class AlphabetTrack:
    learned: int
    total: int
    lessons: list[AlphabetLesson]
    groups: list[GlyphGroup]


class LessonLockedError(Exception):
    """A lição ainda não foi liberada: falta concluir a anterior."""


def alphabet_track(user: User, code: str) -> AlphabetTrack:
    glyphs = list(Glyph.objects.filter(language_id=code))
    now = timezone.now()
    cards = {
        card.glyph_id: card
        for card in ReviewCard.objects.filter(user=user, glyph__language_id=code)
    }

    lessons: list[AlphabetLesson] = []
    current_given = False
    for batch in _batches(glyphs):
        done = all(g.id in cards for g in batch)
        state: LessonState
        if done:
            state = "done"
        elif not current_given:
            state, current_given = "current", True
        else:
            state = "locked"
        due = sum(1 for g in batch if g.id in cards and cards[g.id].due_at <= now)
        lessons.append(AlphabetLesson(len(lessons) + 1, state, due, batch, batch[0].group))

    groups = [g for g in glyph_groups(code) if any(x.group == g.slug for x in glyphs)]
    return AlphabetTrack(learned=len(cards), total=len(glyphs), lessons=lessons, groups=groups)


def _batches(glyphs: list[Glyph]) -> list[list[Glyph]]:
    """De três em três, começando de novo a cada assunto (as letras vêm em ordem de posição)."""
    batches: list[list[Glyph]] = []
    for _, run in groupby(glyphs, key=lambda g: g.group):
        items = list(run)
        batches += [
            items[i : i + ALPHABET_LESSON_SIZE] for i in range(0, len(items), ALPHABET_LESSON_SIZE)
        ]
    return batches


def complete_lesson(user: User, code: str, number: int) -> AlphabetTrack:
    """Cada letra da lição vira cartão para amanhã. Concluir de novo não duplica nada."""
    lesson = next((x for x in alphabet_track(user, code).lessons if x.number == number), None)
    if lesson is None:
        raise LookupError(number)
    if lesson.state == "locked":
        raise LessonLockedError(number)

    for glyph in lesson.glyphs:
        ReviewCard.objects.get_or_create(
            user=user,
            glyph=glyph,
            defaults={
                "language_id": code,
                "front": glyph.symbol,
                "back": f"{glyph.name} · {glyph.hint_pt}"[:200],
                "note": _example(glyph),
                "box": FIRST_BOX,
                "due_at": timezone.now() + BOX_INTERVALS[FIRST_BOX],
            },
        )

    return alphabet_track(user, code)


def _example(glyph: Glyph) -> str:
    if not glyph.example_word:
        return ""
    return f"{glyph.example_word} ({glyph.example_reading}) = {glyph.example_meaning}"[:200]
