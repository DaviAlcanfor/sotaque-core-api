"""Sons do francês: 18 sons em assuntos, cada um com 4 exemplos com imagem."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data"
PARK = 1000  # posições livres enquanto a ordem muda (a posição é única por idioma)


def sounds(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    glyph_model = apps.get_model("catalog", "Glyph")
    language_model = apps.get_model("catalog", "Language")
    if not language_model.objects.filter(pk="fr").exists():
        return

    data = json.loads((DATA / "french_sounds.json").read_text(encoding="utf-8"))
    by_symbol = {row["symbol"]: row for row in data["sounds"]}
    groups = json.loads((DATA / "glyph_groups.json").read_text(encoding="utf-8"))["fr"]

    glyphs = {g.symbol: g for g in glyph_model.objects.filter(language_id="fr")}
    for glyph in glyphs.values():
        glyph_model.objects.filter(pk=glyph.pk).update(position=glyph.position + PARK)

    position = 0
    for group in groups:
        for symbol in group["symbols"]:
            row = by_symbol[symbol]
            first = row["examples"][0]
            position += 1
            fields = {
                "position": position,
                "group": group["slug"],
                "name": row["name"],
                "hint_pt": row["hint_pt"],
                "example_word": first["word"],
                "example_reading": first["reading"],
                "example_meaning": first["meaning"],
                "examples": row["examples"],
            }
            existing = glyphs.pop(symbol, None)
            if existing is None:
                glyph_model.objects.create(language_id="fr", symbol=symbol, **fields)
            else:
                glyph_model.objects.filter(pk=existing.pk).update(**fields)

    # Sons que alguém criou no Admin e não estão na lista seguem no fim, sem assunto.
    for glyph in sorted(glyphs.values(), key=lambda g: g.position):
        position += 1
        glyph_model.objects.filter(pk=glyph.pk).update(position=position)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0016_expression_image")]

    operations = [
        migrations.AddField(
            model_name="glyph",
            name="examples",
            field=models.JSONField(blank=True, default=list, verbose_name="exemplos"),
        ),
        migrations.AlterField(
            model_name="glyph",
            name="group",
            field=models.CharField(
                blank=True,
                help_text="Assunto da lição (catalog/data/glyph_groups.json). Vazio: sem grupo.",
                max_length=20,
                verbose_name="assunto",
            ),
        ),
        migrations.RunPython(sounds, migrations.RunPython.noop),
    ]
