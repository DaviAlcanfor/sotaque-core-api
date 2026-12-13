"""Lições A1 iniciais dos seis idiomas. Depois de aplicadas, são editadas pelo Django Admin."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "lessons.json"


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    lesson_model = apps.get_model("catalog", "Lesson")
    expression_model = apps.get_model("catalog", "Expression")
    for row in json.loads(DATA.read_text(encoding="utf-8")):
        expressions = row.pop("expressions")
        lesson, created = lesson_model.objects.get_or_create(
            language_id=row.pop("language"),
            slug=row.pop("slug"),
            defaults={**row, "level": "A1", "is_published": True},
        )
        if not created:  # lição que já existe é de quem editou no Admin
            continue
        expression_model.objects.bulk_create(
            expression_model(lesson=lesson, position=position, **expression)
            for position, expression in enumerate(expressions, start=1)
        )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0005_seed_glyphs")]

    # Sem volta automática: apagar levaria junto o que foi editado no Admin.
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
