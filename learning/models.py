"""O que o aluno estuda: matrículas por idioma e os cartões de revisão."""

from django.conf import settings
from django.db import models

from catalog.models import CefrLevel, Expression, Glyph, Language


class Enrollment(models.Model):
    """Um idioma que o aluno estuda, com nível próprio (o progresso é sempre por idioma)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="enrollments"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="enrollments")
    level = models.CharField("nível", max_length=2, choices=CefrLevel.choices, default=CefrLevel.A1)
    started_at = models.DateTimeField("início", auto_now_add=True)

    class Meta:
        ordering = ("started_at",)
        verbose_name = "matrícula"
        constraints = [
            models.UniqueConstraint(
                fields=("user", "language"), name="unique_enrollment_per_language"
            )
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.language_id} {self.level}"


class ReviewCard(models.Model):
    """Cartão de revisão do aluno.

    Nasce de uma expressão da lição, de uma letra da trilha de escrita ou de uma correção;
    a próxima data sai das caixas de Leitner (`learning/srs.py`).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="review_cards"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="review_cards")
    expression = models.ForeignKey(
        Expression, on_delete=models.SET_NULL, null=True, blank=True, related_name="review_cards"
    )
    glyph = models.ForeignKey(
        Glyph, on_delete=models.SET_NULL, null=True, blank=True, related_name="review_cards"
    )
    front = models.CharField("frente", max_length=200)
    back = models.CharField("verso", max_length=200)
    note = models.CharField("nota", max_length=200, blank=True)
    mnemonic = models.CharField("macete", max_length=300, blank=True)
    box = models.PositiveSmallIntegerField("caixa", default=1)
    lapses = models.PositiveSmallIntegerField("erros", default=0)
    due_at = models.DateTimeField("próxima revisão", db_index=True)
    created_at = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        ordering = ("due_at", "id")
        verbose_name = "cartão de revisão"
        verbose_name_plural = "cartões de revisão"
        constraints = [
            models.UniqueConstraint(
                fields=("user", "expression"), name="unique_card_per_expression"
            ),
            models.UniqueConstraint(fields=("user", "glyph"), name="unique_card_per_glyph"),
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.front}"


class ChatMessage(models.Model):
    """Uma fala da conversa com o tutor no app. As correções ficam na fala do aluno."""

    class Role(models.TextChoices):
        USER = "user", "aluno"
        ASSISTANT = "assistant", "tutor"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="chat_messages")
    role = models.CharField("quem fala", max_length=9, choices=Role.choices)
    # Cada "Nova conversa" do aluno é um número; o tutor só recebe o histórico da mesma.
    session = models.PositiveIntegerField("conversa", default=1)
    text = models.TextField("texto")
    # Lista de {original, corrected, category, explanation_pt}, como o agent-api devolve.
    corrections = models.JSONField("correções", default=list, blank=True)
    created_at = models.DateTimeField("enviada em", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("created_at", "id")
        verbose_name = "fala da conversa"
        verbose_name_plural = "falas da conversa"

    def __str__(self) -> str:
        return f"{self.user} · {self.role}: {self.text[:40]}"


class StudyDay(models.Model):
    """O que o aluno fez num dia (horário de Brasília) num idioma. Base da tela de progresso:
    sequência de dias, atividade da semana e acerto nas revisões."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="study_days"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="study_days")
    day = models.DateField("dia")
    messages = models.PositiveIntegerField("falas na conversa", default=0)
    reviews = models.PositiveIntegerField("cartões revisados", default=0)
    correct = models.PositiveIntegerField("revisões certas", default=0)

    class Meta:
        ordering = ("-day",)
        verbose_name = "dia de estudo"
        verbose_name_plural = "dias de estudo"
        constraints = [
            models.UniqueConstraint(fields=("user", "language", "day"), name="unique_study_day")
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.language_id} {self.day}"


class DailyMission(models.Model):
    """A missão do dia (horário de Brasília) num idioma. O agent-api cria; o core guarda para a
    missão não mudar a cada vez que o app abre."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="missions"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="missions")
    day = models.DateField("dia")
    title = models.CharField("título", max_length=120)
    task = models.TextField("tarefa")
    hint_pt = models.CharField("dica", max_length=300, blank=True)
    target_words = models.JSONField("palavras-alvo", default=list, blank=True)
    # A primeira fala na conversa depois da missão do dia a conclui (como no WhatsApp).
    completed_at = models.DateTimeField("concluída em", null=True, blank=True)

    class Meta:
        ordering = ("-day",)
        verbose_name = "missão do dia"
        verbose_name_plural = "missões do dia"
        constraints = [
            models.UniqueConstraint(fields=("user", "language", "day"), name="unique_daily_mission")
        ]

    def __str__(self) -> str:
        return f"{self.user} · {self.language_id} {self.day}: {self.title}"


class PlacementResult(models.Model):
    """Um teste de nivelamento: a nota de 0 a 100 de cada área e o nível sugerido."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="placements"
    )
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="placements")
    # {"reading": 75, "vocabulary": 50, ...}; área que não deu para avaliar fica de fora.
    scores = models.JSONField("notas", default=dict)
    level = models.CharField("nível", max_length=2, choices=CefrLevel.choices)
    created_at = models.DateTimeField("feito em", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "teste de nivelamento"
        verbose_name_plural = "testes de nivelamento"

    def __str__(self) -> str:
        return f"{self.user} · {self.language_id} {self.level}"
