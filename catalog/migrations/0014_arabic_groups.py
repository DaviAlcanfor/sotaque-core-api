"""As letras árabes passam a seguir assuntos (letras que não se ligam, família do barquinho...)."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "glyph_groups.json"
PARK = 1000  # posições livres enquanto a ordem muda (a posição é única por idioma)


def group(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    glyph_model = apps.get_model("catalog", "Glyph")
    for code, groups in json.loads(DATA.read_text(encoding="utf-8")).items():
        if code != "ar":  # o chinês entrou na 0013
            continue
        glyphs = {g.symbol: g for g in glyph_model.objects.filter(language_id=code)}
        for glyph in glyphs.values():
            glyph_model.objects.filter(pk=glyph.pk).update(position=glyph.position + PARK)

        position = 0
        for row in groups:
            for symbol in row["symbols"]:
                if symbol in glyphs:
                    position += 1
                    glyph_model.objects.filter(pk=glyphs.pop(symbol).pk).update(
                        position=position, group=row["slug"]
                    )
        # Letras que alguém criou no Admin e não estão na lista seguem no fim, sem assunto.
        for glyph in sorted(glyphs.values(), key=lambda g: g.position):
            position += 1
            glyph_model.objects.filter(pk=glyph.pk).update(position=position)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0013_glyph_group")]

    operations = [migrations.RunPython(group, migrations.RunPython.noop)]
