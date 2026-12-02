"""O que o aluno estuda. Próximas entregas trazem sessões, tentativas e cartões para cá."""

from django.conf import settings
from django.db import models

from catalog.models import CefrLevel, Language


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
