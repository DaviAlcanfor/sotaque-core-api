"""Letras do árabe e caracteres do chinês, vindos do currículo do agents (`alphabet/curriculum.py`)."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "glyphs.json"


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    glyph = apps.get_model("catalog", "Glyph")
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    glyph.objects.bulk_create(
        glyph(language_id=row.pop("language"), **row) for row in rows
    )


def unseed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Glyph").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_glyph")]

    operations = [migrations.RunPython(seed, unseed)]
