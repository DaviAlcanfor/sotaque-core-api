"""Conteúdo do produto, editado pelo Django Admin: idiomas, lições e expressões."""

from django.db import models


class CefrLevel(models.TextChoices):
    A1 = "A1"
    A2 = "A2"
    B1 = "B1"
    B2 = "B2"


class TextDirection(models.TextChoices):
    LTR = "ltr", "Esquerda para a direita"
    RTL = "rtl", "Direita para a esquerda"


class WritingSystem(models.TextChoices):
    """Mesmo critério do `AlphabetKind` do agent-api: escrita nova ganha a trilha do alfabeto."""

    LATIN = "latin", "Latina"
    DIFFERENT = "different_alphabet", "Outro alfabeto"


class Language(models.Model):
    code = models.CharField("código", max_length=2, primary_key=True)
    name_pt = models.CharField("nome", max_length=40)
    tutor_name = models.CharField("tutor", max_length=40)
    text_direction = models.CharField(
        "direção do texto", max_length=3, choices=TextDirection.choices, default=TextDirection.LTR
    )
    writing_system = models.CharField(
        "escrita", max_length=20, choices=WritingSystem.choices, default=WritingSystem.LATIN
    )
    romanization = models.CharField(
        "romanização", max_length=20, blank=True, help_text="Ex.: pinyin. Vazio se não houver."
    )
    position = models.PositiveSmallIntegerField("ordem", default=0)
    is_available = models.BooleanField("disponível no app", default=True)

    class Meta:
        ordering = ("position", "code")
        verbose_name = "idioma"

    def __str__(self) -> str:
        return self.name_pt


class Lesson(models.Model):
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="lessons")
    slug = models.SlugField(max_length=60)
    title = models.CharField("título", max_length=80)
    summary = models.CharField("resumo", max_length=200, blank=True)
    level = models.CharField("nível", max_length=2, choices=CefrLevel.choices, default=CefrLevel.A1)
    position = models.PositiveSmallIntegerField("ordem", default=0)
    is_published = models.BooleanField("publicada", default=False)

    class Meta:
        ordering = ("language", "position", "id")
        verbose_name = "lição"
        verbose_name_plural = "lições"
        constraints = [
            models.UniqueConstraint(
                fields=("language", "slug"), name="unique_lesson_slug_per_language"
            )
        ]

    def __str__(self) -> str:
        return f"{self.language_id} · {self.title}"


class Expression(models.Model):
    """Frase ou palavra da lição; é o que o aluno salva e vira cartão de revisão."""

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="expressions")
    text = models.CharField("texto no idioma", max_length=200)
    translation_pt = models.CharField("tradução", max_length=200)
    romanization = models.CharField("romanização", max_length=200, blank=True)
    note_pt = models.CharField("nota", max_length=200, blank=True)
    position = models.PositiveSmallIntegerField("ordem", default=0)

    class Meta:
        ordering = ("lesson", "position", "id")
        verbose_name = "expressão"
        verbose_name_plural = "expressões"

    def __str__(self) -> str:
        return self.text
