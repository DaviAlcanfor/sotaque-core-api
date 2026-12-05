from typing import Any, ClassVar

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class UserManager(BaseUserManager["User"]):
    """Login por e-mail: não existe username."""

    use_in_migrations = True

    def create_user(
        self, email: str, password: str | None = None, **extra: Any
    ) -> "User":  # Any: repassa campos do modelo, como no Django
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(
        self, email: str, password: str | None = None, **extra: Any
    ) -> "User":  # Any: idem
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)

        return self.create_user(email, password, **extra)


class User(AbstractUser):
    username = None  # type: ignore[assignment]  # o e-mail é o identificador
    email = models.EmailField("e-mail", unique=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[UserManager] = UserManager()  # type: ignore[assignment]

    def __str__(self) -> str:
        return self.email


def default_reminder_hours() -> list[int]:
    return [9, 19]  # os mesmos horários padrão do bot


class ReminderSettings(models.Model):
    """O que o aluno quer receber e quando. Por enquanto só guarda: o envio por push ainda não
    existe (o WhatsApp tem os lembretes dele no agents)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="reminders")
    hours = models.JSONField(
        "horários", default=default_reminder_hours, help_text="Horas do dia, 0 a 23."
    )
    review_due = models.BooleanField("revisão do dia", default=True)
    daily_mission = models.BooleanField("missão do dia", default=True)
    weekly_summary = models.BooleanField("resumo da semana", default=False)
    voice_replies = models.BooleanField("responder em áudio", default=False)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "lembretes"
        verbose_name_plural = "lembretes"

    def __str__(self) -> str:
        return f"{self.user} · {self.hours}"
