"""Assuntos da trilha de escrita: o que o aluno vê como "Números", "Comida" etc.

Os dados ficam em `data/glyph_groups.json`: a migração usa a mesma lista para ordenar as letras.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "glyph_groups.json"


@dataclass(frozen=True)
class GlyphGroup:
    slug: str
    title: str
    about: str
    symbols: tuple[
        str, ...
    ]  # na ordem em que se aprende; no francês um "símbolo" pode ter várias letras (eau)


@cache
def glyph_groups(code: str) -> list[GlyphGroup]:
    """Os assuntos de um idioma, na ordem da trilha; vazio se o idioma não os tem."""
    rows = json.loads(DATA.read_text(encoding="utf-8")).get(code, [])
    # No JSON, chinês e árabe usam uma string (um caractere por símbolo); o francês, uma lista.
    return [GlyphGroup(**{**row, "symbols": tuple(row["symbols"])}) for row in rows]
