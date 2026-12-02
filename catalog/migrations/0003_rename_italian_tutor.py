"""O tutor de italiano passa a ser o Luca: tutores meio a meio (três homens, três mulheres)."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def rename_to_luca(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Language").objects.filter(code="it").update(tutor_name="Luca")


def rename_back_to_giulia(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Language").objects.filter(code="it").update(tutor_name="Giulia")


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_seed_languages")]

    operations = [migrations.RunPython(rename_to_luca, rename_back_to_giulia)]
