"""Cada lição ganha o tópico em que aparece na tela inicial."""

from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

BY_SLUG = {
    "apresentacoes": "dia-a-dia",
    "vocab-verbos": "dia-a-dia",
    "vocab-casa-cidade": "dia-a-dia",
    "vocab-numeros": "dia-a-dia",
    "pedir-um-cafe": "situacoes",
    "na-padaria": "situacoes",
    "no-metro": "situacoes",
    "no-mercado-chines": "situacoes",
    "vocab-comida": "vocabulario",
    "vocab-mercado": "vocabulario",
}


def fill(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    lesson_model = apps.get_model("catalog", "Lesson")
    for lesson in lesson_model.objects.filter(topic=""):  # o que já tem tópico veio do Admin
        topic = "gramatica" if lesson.kind == "grammar" else BY_SLUG.get(lesson.slug, "")
        if topic:
            lesson_model.objects.filter(pk=lesson.pk).update(topic=topic)


class Migration(migrations.Migration):
    dependencies = [("catalog", "0011_block_romanization")]

    operations = [
        migrations.AddField(
            model_name="lesson",
            name="topic",
            field=models.CharField(
                blank=True,
                choices=[
                    ("dia-a-dia", "Dia a dia"),
                    ("situacoes", "Situações"),
                    ("vocabulario", "Vocabulário"),
                    ("gramatica", "Gramática"),
                ],
                help_text="Seção da tela de tópicos. Vazio: o app usa o tipo.",
                max_length=12,
                verbose_name="tópico",
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
