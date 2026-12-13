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


class LessonKind(models.TextChoices):
    PHRASES = "phrases", "Frases"
    VOCABULARY = "vocabulary", "Vocabulário"
    GRAMMAR = "grammar", "Gramática"


class LessonTopic(models.TextChoices):
    """Em que seção da tela de tópicos a lição aparece; vazio cai pelo `kind`."""

    DAILY = "dia-a-dia", "Dia a dia"
    SITUATIONS = "situacoes", "Situações"
    VOCABULARY = "vocabulario", "Vocabulário"
    GRAMMAR = "gramatica", "Gramática"
    INTERESTS = "interesses", "Interesses"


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
    kind = models.CharField(
        "tipo", max_length=10, choices=LessonKind.choices, default=LessonKind.PHRASES
    )
    topic = models.CharField(
        "tópico",
        max_length=12,
        choices=LessonTopic.choices,
        blank=True,
        help_text="Seção da tela de tópicos. Vazio: o app usa o tipo.",
    )
    interests = models.JSONField(
        "interesses",
        default=list,
        blank=True,
        help_text='Tópico "Interesses": para quem marcou algum destes (valores de Interest).',
    )
    body_pt = models.TextField("explicação", blank=True, help_text="Gramática: a regra.")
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
    image = models.CharField(
        "imagem",
        max_length=16,
        blank=True,
        help_text="Emoji que mostra o significado (vocabulário). Vazio: sem imagem.",
    )
    position = models.PositiveSmallIntegerField("ordem", default=0)
    # Lista de {"text", "role", "gloss", "romanization"?}: a frase em blocos, para colorir e montar.
    blocks = models.JSONField("blocos da frase", default=list, blank=True)

    class Meta:
        ordering = ("lesson", "position", "id")
        verbose_name = "expressão"
        verbose_name_plural = "expressões"

    def __str__(self) -> str:
        return self.text


class Glyph(models.Model):
    """Letra (árabe) ou caractere (chinês) da trilha de escrita, na ordem em que se aprende.

    A trilha agrupa de `ALPHABET_LESSON_SIZE` em `ALPHABET_LESSON_SIZE` (`learning/alphabet.py`).
    """

    language = models.ForeignKey(Language, on_delete=models.CASCADE, related_name="glyphs")
    position = models.PositiveSmallIntegerField("ordem")
    symbol = models.CharField("símbolo", max_length=4)
    name = models.CharField(
        "nome", max_length=40, help_text="Árabe: nome da letra. Chinês: pinyin."
    )
    hint_pt = models.CharField(
        "dica", max_length=200, help_text="Som (árabe) ou significado (chinês)."
    )
    example_word = models.CharField("palavra de exemplo", max_length=40, blank=True)
    example_reading = models.CharField("leitura do exemplo", max_length=40, blank=True)
    example_meaning = models.CharField("significado do exemplo", max_length=60, blank=True)
    # Lista de {"word", "reading", "meaning", "image"}: mais exemplos, cada um com imagem (emoji).
    examples = models.JSONField("exemplos", default=list, blank=True)
    group = models.CharField(
        "assunto",
        max_length=20,
        blank=True,
        help_text="Assunto da lição (catalog/data/glyph_groups.json). Vazio: sem grupo.",
    )
    joins_next = models.BooleanField(
        "liga à seguinte", default=False, help_text="Árabe: tem forma inicial e medial."
    )

    class Meta:
        ordering = ("language", "position")
        verbose_name = "letra"
        constraints = [
            models.UniqueConstraint(fields=("language", "position"), name="unique_glyph_position"),
            models.UniqueConstraint(fields=("language", "symbol"), name="unique_glyph_symbol"),
        ]

    def __str__(self) -> str:
        return f"{self.symbol} {self.name}"


class PickKind(models.TextChoices):
    CREATOR = "creator", "Criador de conteúdo"
    MUSIC = "music", "Música"
    SERIES = "series", "Série"
    MOVIE = "movie", "Filme"


class Pick(models.Model):
    """Recomendação para ouvir o idioma fora do app: criador, música, série ou filme."""

    language = models.ForeignKey(Language, on_delete=models.CASCADE, related_name="picks")
    kind = models.CharField("tipo", max_length=8, choices=PickKind.choices)
    title = models.CharField("nome", max_length=80)
    by = models.CharField(
        "complemento",
        max_length=60,
        blank=True,
        help_text="Artista, plataforma ou nome em português.",
    )
    about_pt = models.CharField("por que ver", max_length=160)
    interests = models.JSONField(
        "interesses",
        default=list,
        blank=True,
        help_text="Valores de Interest. Vazio: vale para todo mundo.",
    )
    position = models.PositiveSmallIntegerField("ordem", default=0)
    is_published = models.BooleanField("publicada", default=True)

    class Meta:
        ordering = ("language", "position")
        verbose_name = "recomendação"
        verbose_name_plural = "recomendações"

    def __str__(self) -> str:
        return f"{self.language_id} · {self.title}"
