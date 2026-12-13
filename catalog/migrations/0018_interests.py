"""Tópico "Interesses": vocabulário por gosto do aluno, e recomendações (criadores, música, séries, filmes)."""

import json
from pathlib import Path

import django.db.models.deletion
from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

DATA = Path(__file__).resolve().parents[1] / "data"
FIRST_POSITION = 60


def seed(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    language_model = apps.get_model("catalog", "Language")
    lesson_model = apps.get_model("catalog", "Lesson")
    expression_model = apps.get_model("catalog", "Expression")
    pick_model = apps.get_model("catalog", "Pick")
    codes = set(language_model.objects.values_list("code", flat=True))

    lessons = json.loads((DATA / "interest_lessons.json").read_text(encoding="utf-8"))
    slugs = list(dict.fromkeys(row["slug"] for row in lessons))
    for row in (r for r in lessons if r["language"] in codes):
        lesson, _ = lesson_model.objects.update_or_create(
            language_id=row["language"],
            slug=row["slug"],
            defaults={
                "title": row["title"],
                "summary": row["summary"],
                "kind": "vocabulary",
                "topic": "interesses",
                "interests": row["interests"],
                "position": FIRST_POSITION + slugs.index(row["slug"]),
                "is_published": True,
            },
        )
        lesson.expressions.all().delete()
        for position, word in enumerate(row["words"], start=1):
            expression_model.objects.create(lesson=lesson, position=position, **word)

    picks = json.loads((DATA / "picks.json").read_text(encoding="utf-8"))
    pick_model.objects.all().delete()
    for position, row in enumerate(r for r in picks if r["language"] in codes):
        pick_model.objects.create(
            language_id=row["language"],
            kind=row["kind"],
            title=row["title"],
            by=row["by"],
            about_pt=row["about_pt"],
            interests=row["interests"],
            position=position,
        )


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0017_french_sounds"),
    ]

    operations = [
        migrations.AddField(
            model_name="lesson",
            name="interests",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text='Tópico "Interesses": para quem marcou algum destes (valores de Interest).',
                verbose_name="interesses",
            ),
        ),
        migrations.AlterField(
            model_name="lesson",
            name="topic",
            field=models.CharField(
                blank=True,
                choices=[
                    ("dia-a-dia", "Dia a dia"),
                    ("situacoes", "Situações"),
                    ("vocabulario", "Vocabulário"),
                    ("gramatica", "Gramática"),
                    ("interesses", "Interesses"),
                ],
                help_text="Seção da tela de tópicos. Vazio: o app usa o tipo.",
                max_length=12,
                verbose_name="tópico",
            ),
        ),
        migrations.CreateModel(
            name="Pick",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "kind",
                    models.CharField(
                        choices=[
                            ("creator", "Criador de conteúdo"),
                            ("music", "Música"),
                            ("series", "Série"),
                            ("movie", "Filme"),
                        ],
                        max_length=8,
                        verbose_name="tipo",
                    ),
                ),
                ("title", models.CharField(max_length=80, verbose_name="nome")),
                (
                    "by",
                    models.CharField(
                        blank=True,
                        help_text="Artista, plataforma ou nome em português.",
                        max_length=60,
                        verbose_name="complemento",
                    ),
                ),
                (
                    "about_pt",
                    models.CharField(max_length=160, verbose_name="por que ver"),
                ),
                (
                    "interests",
                    models.JSONField(
                        blank=True,
                        default=list,
                        help_text="Valores de Interest. Vazio: vale para todo mundo.",
                        verbose_name="interesses",
                    ),
                ),
                (
                    "position",
                    models.PositiveSmallIntegerField(default=0, verbose_name="ordem"),
                ),
                (
                    "is_published",
                    models.BooleanField(default=True, verbose_name="publicada"),
                ),
                (
                    "language",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="picks",
                        to="catalog.language",
                    ),
                ),
            ],
            options={
                "verbose_name": "recomendação",
                "verbose_name_plural": "recomendações",
                "ordering": ("language", "position"),
            },
        ),
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
