"""Pinyin e transliteração em cada bloco, para as peças do chinês e do árabe."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "blocks.json"


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Só troca os blocos que ainda têm os mesmos textos: não pisa em edição feita no admin."""
    expression_model = apps.get_model("catalog", "Expression")
    for row in json.loads(DATA.read_text(encoding="utf-8")):
        texts = [block["text"] for block in row["blocks"]]
        for expression in expression_model.objects.filter(
            lesson__language_id=row["language"], text=row["text"]
        ):
            if [block["text"] for block in expression.blocks] == texts:
                expression.blocks = row["blocks"]
                expression.save(update_fields=["blocks"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0010_seed_blocks")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
