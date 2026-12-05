"""Ajustes da conta do aluno logado: lembretes (/me/reminders) e perfil (/me/profile)."""

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from accounts.models import ReminderSettings, User
from accounts.schemas import ProfileIn, ProfileOut, RemindersIn, RemindersOut

router = Router(tags=["aluno"], auth=x_session_token_auth)
profile_router = Router(tags=["aluno"], auth=x_session_token_auth)


def _user(request: HttpRequest) -> User:
    user = request.user
    if not isinstance(user, User):  # o auth do router já barra; isto é para o tipo
        raise HttpError(401, "Sessão inválida.")
    return user


def _settings(request: HttpRequest) -> ReminderSettings:
    settings, _ = ReminderSettings.objects.get_or_create(user=_user(request))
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


@profile_router.put("", response=ProfileOut)
def put_profile(request: HttpRequest, payload: ProfileIn) -> User:
    """Nome e interesses, pedidos depois do primeiro idioma e editáveis no Perfil."""
    user = _user(request)
    user.first_name = payload.first_name.strip()
    user.interests = list(dict.fromkeys(payload.interests))  # sem repetir, na ordem escolhida
    user.save(update_fields=["first_name", "interests"])
    return user
