"""Os seis idiomas de `agent-api/domain/languages.py`, com os mesmos códigos e tutores."""

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

LANGUAGES = [
    {"code": "en", "name_pt": "Inglês", "tutor_name": "Sam"},
    {"code": "fr", "name_pt": "Francês", "tutor_name": "Camille"},
    {"code": "es", "name_pt": "Espanhol", "tutor_name": "Lucía"},
    {"code": "it", "name_pt": "Italiano", "tutor_name": "Giulia"},
    {
        "code": "zh",
        "name_pt": "Chinês",
        "tutor_name": "Lin",
        "writing_system": "different_alphabet",
        "romanization": "pinyin",
    },
    {
        "code": "ar",
        "name_pt": "Árabe",
        "tutor_name": "Layla",
        "text_direction": "rtl",
        "writing_system": "different_alphabet",
        "romanization": "transliteração",
    },
]


def add_languages(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    language_model = apps.get_model("catalog", "Language")

    for position, fields in enumerate(LANGUAGES):
        code = fields["code"]
        defaults = {key: value for key, value in fields.items() if key != "code"}
        language_model.objects.update_or_create(code=code, defaults={**defaults, "position": position})


def remove_languages(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("catalog", "Language").objects.filter(code__in=[lang["code"] for lang in LANGUAGES]).delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [migrations.RunPython(add_languages, remove_languages)]
