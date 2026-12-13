"""Vocabulário, gramática, frases mais naturais e os sons dos idiomas de alfabeto latino."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "content_v2.json"


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    lesson_model = apps.get_model("catalog", "Lesson")
    expression_model = apps.get_model("catalog", "Expression")
    glyph_model = apps.get_model("catalog", "Glyph")
    content = json.loads(DATA.read_text(encoding="utf-8"))

    def add(lesson, expressions) -> None:
        start = lesson.expressions.count()
        known = set(lesson.expressions.values_list("text", flat=True))
        expression_model.objects.bulk_create(
            expression_model(lesson=lesson, position=start + i, **row)
            for i, row in enumerate((r for r in expressions if r["text"] not in known), start=1)
        )

    for row in content["lessons"]:
        expressions = row.pop("expressions")
        lesson, created = lesson_model.objects.get_or_create(
            language_id=row.pop("language"),
            slug=row.pop("slug"),
            defaults={**row, "is_published": True},
        )
        if created:  # lição que já existe é de quem editou no Admin
            add(lesson, expressions)

    for row in content["more"]:
        lesson = lesson_model.objects.filter(language_id=row["language"], slug=row["slug"]).first()
        if lesson:
            add(lesson, row["expressions"])

    for row in content["glyphs"]:
        glyph_model.objects.get_or_create(
            language_id=row.pop("language"), symbol=row.pop("symbol"), defaults=row
        )


class Migration(migrations.Migration):
    dependencies = [("catalog", "0007_lesson_kind")]

    # Sem volta automática: apagar levaria junto o que foi editado no Admin.
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
