"""Cada palavra do vocabulário ganha uma imagem (emoji) pelo significado em português."""

import json
from pathlib import Path

from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data" / "emoji.json"


def fill(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    expression_model = apps.get_model("catalog", "Expression")
    images = json.loads(DATA.read_text(encoding="utf-8"))
    for expression in expression_model.objects.filter(lesson__kind="vocabulary", image=""):
        image = images.get(expression.translation_pt, "")
        if image:
            expression_model.objects.filter(pk=expression.pk).update(image=image)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0015_chinese_particles")]

    operations = [
        migrations.AddField(
            model_name="expression",
            name="image",
            field=models.CharField(
                blank=True,
                help_text="Emoji que mostra o significado (vocabulário). Vazio: sem imagem.",
                max_length=16,
                verbose_name="imagem",
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
