"""Teste de nivelamento: leitura, vocabulário, escrita e pronúncia.

As perguntas são conteúdo fixo (`catalog/data/placement.json`), na ordem A1, A2, B1, B2.
Leitura e vocabulário são múltipla escolha; a escrita é corrigida pelo tutor; a pronúncia mede
o quanto a transcrição de voz bate com a frase pedida (é "deu para entender?", não fonética).
"""

import json
import random
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from catalog.models import CefrLevel
from learning.tutor import Correction

DATA = Path(__file__).resolve().parents[1] / "catalog" / "data" / "placement.json"
LEVEL_CUTS: Final = ((80, CefrLevel.B2), (60, CefrLevel.B1), (35, CefrLevel.A2))
CHOICE_AREAS: Final = ("reading", "vocabulary")


@dataclass(frozen=True)
class ChoiceQuestion:
    area: str
    number: int
    text: str
    question: str
    options: list[str]


@dataclass(frozen=True)
class PlacementTest:
    choices: list[ChoiceQuestion]
    writing: list[str]  # frases em português para escrever no idioma
    speaking: list[str]  # frases no idioma para ler em voz alta


@lru_cache
def bank() -> dict[str, Any]:  # Any: JSON de conteúdo
    data: dict[str, Any] = json.loads(DATA.read_text(encoding="utf-8"))
    return data


def shuffled(options: list[str], seed: str) -> list[str]:
    """Ordem embaralhada mas fixa: a mesma na hora de mostrar e na de corrigir."""
    mixed = list(options)
    random.Random(seed).shuffle(mixed)
    return mixed


def placement_test(code: str) -> PlacementTest:
    content = bank()[code]
    choices = [
        ChoiceQuestion(
            area,
            number,
            item["text"],
            item["question"],
            shuffled(item["options"], f"{code}{area}{number}"),
        )
        for area in CHOICE_AREAS
        for number, item in enumerate(content[area])
    ]
    return PlacementTest(choices, content["writing"], content["speaking"])


def choice_score(code: str, area: str, picked: list[str]) -> int:
    """A primeira opção do conteúdo é a certa."""
    items: list[dict[str, Any]] = bank()[code][area]
    pairs = zip(items, picked, strict=False)
    right = sum(1 for item, answer in pairs if answer == item["options"][0])
    return round(100 * right / len(items))


def writing_score(answers: list[str], corrections: list[Correction], expected: int) -> int:
    """Frase em branco vale 0; sem erro vale 1; um erro vale meio."""
    points = 0.0
    for answer in answers[:expected]:
        if not answer.strip():
            continue
        mistakes = sum(c.original.lower() in answer.lower() for c in corrections)
        points += max(0.0, 1 - mistakes / 2)
    return round(100 * points / expected)


def _letters(text: str) -> str:
    """Só letras e números, sem acento nem pontuação, para comparar fala com texto."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if ch.isalnum())


def speaking_score(expected: str, heard: str) -> int:
    return round(100 * SequenceMatcher(None, _letters(expected), _letters(heard)).ratio())


def suggested_level(scores: dict[str, int]) -> CefrLevel:
    average = sum(scores.values()) / len(scores)
    return next((level for cut, level in LEVEL_CUTS if average >= cut), CefrLevel.A1)
