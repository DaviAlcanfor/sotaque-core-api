"""Os caracteres chineses passam a seguir assuntos (números, comida...) em vez de uma fila só."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "glyph_groups.json"
PARK = 1000  # posições livres enquanto a ordem muda (a posição é única por idioma)


def group(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    glyph_model = apps.get_model("catalog", "Glyph")
    for code, groups in json.loads(DATA.read_text(encoding="utf-8")).items():
        if code != "zh":  # o árabe entra na 0014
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
    dependencies = [("catalog", "0012_lesson_topic")]

    operations = [
        migrations.AddField(
            model_name="glyph",
            name="group",
            field=models.CharField(
                blank=True,
                help_text="Chinês: assunto da lição (catalog/data/glyph_groups.json). Vazio: sem grupo.",
                max_length=20,
                verbose_name="assunto",
            ),
        ),
        migrations.RunPython(group, migrations.RunPython.noop),
    ]
