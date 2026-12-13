"""Quem recebe qual push nesta hora. Regras em docs/app-mobile.md, seção Notificações."""

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Final, Protocol
from zoneinfo import ZoneInfo

from accounts.models import Device, ReminderSettings, User
from learning.models import ReviewCard, StudyDay
from learning.progress import streak

logger = logging.getLogger(__name__)

# ponytail: todo aluno no horário de Brasília, como o resto do produto.
LOCAL: Final = ZoneInfo("America/Sao_Paulo")
FIRST_HOUR: Final = 8
LAST_HOUR: Final = 21  # silêncio das 22h às 8h
MAX_PER_DAY: Final = 2
MISSION_HOUR: Final = 9
STREAK_HOUR: Final = 20
SUMMARY_HOUR: Final = 18
SUNDAY: Final = 6
ACTIVE_WINDOW: Final = timedelta(days=7)
MIN_STREAK: Final = 3
COMEBACK_DAYS: Final = (3, 7)  # depois disso, para de chamar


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
    today = local.date()
    active = set(
        StudyDay.objects.filter(user=user, day__gte=today - timedelta(days=366)).values_list(
            "day", flat=True
        )
    )
    if today in active:  # quem já praticou hoje só recebe o resumo
        return _weekly_summary(prefs, local, active)

    return (
        _due_review(user, prefs, now, local.hour)
        or _streak_at_risk(prefs, local, active)
        or _daily_mission(prefs, local, active)
        or _weekly_summary(prefs, local, active)
        or _comeback(prefs, local, active)
    )


def _due_review(user: User, prefs: ReminderSettings, now: datetime, hour: int) -> Notice | None:
    if not prefs.review_due or hour not in prefs.hours:
        return None
    due = ReviewCard.objects.filter(user=user, due_at__lte=now).count()
    if not due:
        return None
    cards = "1 carta vencida" if due == 1 else f"{due} cartas vencidas"
    return Notice("Hora de revisar", f"Você tem {cards}. Leva poucos minutos.")


def _streak_at_risk(prefs: ReminderSettings, local: datetime, active: set[date]) -> Notice | None:
    # Sem horários escolhidos o aluno desligou os lembretes.
    if not prefs.hours or local.hour != STREAK_HOUR:
        return None
    days = streak(active, local.date())
    if days < MIN_STREAK:
        return None
    return Notice("Sua sequência está em risco", f"{days} dias seguidos. Uma fala já salva o dia.")


def _daily_mission(prefs: ReminderSettings, local: datetime, active: set[date]) -> Notice | None:
    recent = any(day >= local.date() - ACTIVE_WINDOW for day in active)
    if not prefs.daily_mission or local.hour != MISSION_HOUR or not recent:
        return None
    return Notice("Missão do dia", "Sua missão de hoje está esperando.")


def _weekly_summary(prefs: ReminderSettings, local: datetime, active: set[date]) -> Notice | None:
    if not prefs.weekly_summary or local.weekday() != SUNDAY or local.hour != SUMMARY_HOUR:
        return None
    studied = sum(1 for day in active if day > local.date() - ACTIVE_WINDOW)
    if not studied:
        return None
    days = "1 dia" if studied == 1 else f"{studied} dias"
    return Notice("Resumo da semana", f"Você praticou em {days} nesta semana.")


def _comeback(prefs: ReminderSettings, local: datetime, active: set[date]) -> Notice | None:
    if not prefs.hours or local.hour != min(prefs.hours) or not active:
        return None
    if (local.date() - max(active)).days not in COMEBACK_DAYS:
        return None
    return Notice("Bora voltar?", "Faz uns dias que não conversamos. Um minuto já ajuda.")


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
