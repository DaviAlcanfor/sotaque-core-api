"""Caixas de Leitner, iguais às do sotaque-agents (`domain/srs.py`).

App e chat agendam a revisão do mesmo jeito.
"""

from datetime import datetime, timedelta
from typing import Final, Literal

ReviewResult = Literal["again", "hard", "good"]

LEECH_LAPSES: Final = 3  # a cada 3 erros no mesmo cartão, vale um macete (como no agents)
FIRST_BOX: Final = 1
LAST_BOX: Final = 5
BOX_INTERVALS: Final[dict[int, timedelta]] = {
    1: timedelta(days=1),
    2: timedelta(days=2),
    3: timedelta(days=4),
    4: timedelta(days=7),
    5: timedelta(days=15),
}


def schedule(
    box: int, lapses: int, result: ReviewResult, now: datetime
) -> tuple[int, int, datetime]:
    """Errei volta para a primeira caixa; Difícil repete a caixa; Lembrei sobe uma.

    Devolve (caixa, erros, próxima revisão).
    """
    if result == "again":
        box, lapses = FIRST_BOX, lapses + 1
    elif result == "good":
        box = min(box + 1, LAST_BOX)

    return box, lapses, now + BOX_INTERVALS[box]


def needs_mnemonic(lapses: int) -> bool:
    return lapses > 0 and lapses % LEECH_LAPSES == 0
