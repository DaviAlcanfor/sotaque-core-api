"""Eventos do BI. Catálogo e regras em `sotaque-database/docs/eventos.md`."""

from django.conf import settings
from django.db import models


class EventType(models.TextChoices):
    SIGNED_UP = "signed_up"
    ONBOARDING_DONE = "onboarding_done"
    MESSAGE_SENT = "message_sent"
    CORRECTION_SHOWN = "correction_shown"
    CARD_REVIEWED = "card_reviewed"
    MISSION_COMPLETED = "mission_completed"
    LEVEL_UP = "level_up"
    LIVE_CALL = "live_call"


class Channel(models.TextChoices):
    WHATSAPP = "whatsapp"
    TELEGRAM = "telegram"
    APP = "app"
    WEB = "web"


class Event(models.Model):
    """Uma linha de `analytics.events`. O Django só insere: tabela, triggers e views são do
    sotaque-database (`managed = False`). `user_id` é sempre o pseudônimo de
    `analytics.events.pseudonym`, nunca e-mail, telefone ou chatId."""

    event_id = models.BigAutoField(primary_key=True)
    user_id = models.TextField()
    occurred_at = models.DateTimeField()
    event_type = models.TextField(choices=EventType.choices)
    channel = models.TextField(choices=Channel.choices)
    # null como no SQL do sotaque-database (char(2) sem not null): evento sem idioma é NULL.
    language = models.CharField(max_length=2, null=True, blank=True)  # noqa: DJ001
    level = models.CharField(max_length=2, null=True, blank=True)  # noqa: DJ001
    properties = models.JSONField(default=dict)

    class Meta:
        managed = False
        db_table = settings.ANALYTICS_EVENTS_TABLE
        verbose_name = "evento"

    def __str__(self) -> str:
        return f"{self.event_type} · {self.channel} · {self.occurred_at:%Y-%m-%d %H:%M}"
