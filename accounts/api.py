"""Ajustes da conta do aluno logado (montado em /me/reminders)."""

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from accounts.models import ReminderSettings, User
from accounts.schemas import RemindersIn, RemindersOut

router = Router(tags=["aluno"], auth=x_session_token_auth)


def _settings(request: HttpRequest) -> ReminderSettings:
    user = request.user
    if not isinstance(user, User):  # o auth do router já barra; isto é para o tipo
        raise HttpError(401, "Sessão inválida.")
    settings, _ = ReminderSettings.objects.get_or_create(user=user)
    return settings


@router.get("", response=RemindersOut)
def get_reminders(request: HttpRequest) -> ReminderSettings:
    """Os lembretes do aluno; quem nunca mexeu recebe o padrão (9h e 19h, revisão e missão)."""
    return _settings(request)


@router.put("", response=RemindersOut)
def put_reminders(request: HttpRequest, payload: RemindersIn) -> ReminderSettings:
    if any(not 0 <= hour <= 23 for hour in payload.hours):
        raise HttpError(422, "Horário inválido: use horas de 0 a 23.")

    settings = _settings(request)
    settings.hours = sorted(set(payload.hours))
    settings.review_due = payload.review_due
    settings.daily_mission = payload.daily_mission
    settings.weekly_summary = payload.weekly_summary
    settings.voice_replies = payload.voice_replies
    settings.save()

    return settings
