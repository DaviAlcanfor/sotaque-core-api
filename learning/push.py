"""Quem recebe qual push nesta hora. Regras em docs/app-mobile.md, seção Notificações."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Final, Protocol
from zoneinfo import ZoneInfo

from accounts.models import Device, ReminderSettings, User
from learning.models import ReviewCard, StudyDay

logger = logging.getLogger(__name__)

# ponytail: todo aluno no horário de Brasília, como o resto do produto.
LOCAL: Final = ZoneInfo("America/Sao_Paulo")
FIRST_HOUR: Final = 8
LAST_HOUR: Final = 21  # silêncio das 22h às 8h
MAX_PER_DAY: Final = 2
MISSION_HOUR: Final = 9
ACTIVE_WINDOW: Final = timedelta(days=7)


@dataclass(frozen=True)
class Notice:
    title: str
    body: str


class Sender(Protocol):
    def send(self, token: str, title: str, body: str) -> bool: ...


def pick(user: User, prefs: ReminderSettings, now: datetime) -> Notice | None:
    """A notificação de maior prioridade para esta hora, ou nenhuma."""
    local = now.astimezone(LOCAL)
    if not FIRST_HOUR <= local.hour <= LAST_HOUR or _sent_this_hour_or_enough(prefs, local):
        return None
    if StudyDay.objects.filter(user=user, day=local.date()).exists():
        return None

    if prefs.review_due and local.hour in prefs.hours:
        due = ReviewCard.objects.filter(user=user, due_at__lte=now).count()
        if due:
            cards = "1 carta vencida" if due == 1 else f"{due} cartas vencidas"
            return Notice("Hora de revisar", f"Você tem {cards}. Leva poucos minutos.")

    if prefs.daily_mission and local.hour == MISSION_HOUR:
        since = local.date() - ACTIVE_WINDOW
        if StudyDay.objects.filter(user=user, day__gte=since).exists():
            return Notice("Missão do dia", "Sua missão de hoje está esperando.")

    return None


def dispatch(sender: Sender, now: datetime) -> int:
    """Manda os pushes desta hora e devolve quantos alunos receberam."""
    notified = 0
    for user in User.objects.filter(devices__isnull=False).distinct():
        prefs, _ = ReminderSettings.objects.get_or_create(user=user)
        notice = pick(user, prefs, now)
        if notice is None:
            continue
        try:
            delivered = [_send(sender, device, notice) for device in user.devices.all()]
        except Exception:  # um aluno com problema não pode parar os outros
            logger.exception("push dispatch failed for user %s", user.pk)
            continue
        if any(delivered):
            _record(prefs, now)
            notified += 1
    return notified


def _send(sender: Sender, device: Device, notice: Notice) -> bool:
    alive = sender.send(device.token, notice.title, notice.body)
    if not alive:
        device.delete()
    return alive


def _sent_this_hour_or_enough(prefs: ReminderSettings, local: datetime) -> bool:
    if prefs.last_push_at is None:
        return False
    last = prefs.last_push_at.astimezone(LOCAL)
    if last.date() != local.date():
        return False
    return last.hour == local.hour or prefs.pushes_today >= MAX_PER_DAY


def _record(prefs: ReminderSettings, now: datetime) -> None:
    today = now.astimezone(LOCAL).date()
    same_day = (
        prefs.last_push_at is not None and prefs.last_push_at.astimezone(LOCAL).date() == today
    )
    prefs.pushes_today = prefs.pushes_today + 1 if same_day else 1
    prefs.last_push_at = now
    prefs.save(update_fields=["last_push_at", "pushes_today"])
