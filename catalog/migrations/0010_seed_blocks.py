"""Divide as frases em blocos (sujeito, verbo...) para o app colorir e montar."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "blocks.json"


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    expression_model = apps.get_model("catalog", "Expression")
    for row in json.loads(DATA.read_text(encoding="utf-8")):
        expression_model.objects.filter(
            lesson__language_id=row["language"], text=row["text"], blocks=[]
        ).update(blocks=row["blocks"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0009_expression_blocks")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
