"""Ajustes da conta do aluno logado: lembretes (/me/reminders), perfil (/me/profile) e a
ligação com o WhatsApp/Telegram (/me/chat-link e, do agents, /internal/chat-links)."""

import secrets
from datetime import timedelta
from typing import Final

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Status
from ninja.errors import HttpError

from accounts.models import ChatLink, Device, PairingCode, ReminderSettings, User
from accounts.schemas import (
    ChatLinkIn,
    ChatLinkOut,
    ChatLinkResultOut,
    DeviceIn,
    PairingCodeOut,
    ProfileIn,
    ProfileOut,
    RemindersIn,
    RemindersOut,
)
from analytics.api import InternalKey
from learning.chat_import import import_chat_learner

PAIRING_TTL: Final = timedelta(minutes=10)
# Tentativas erradas por aluno do chat por hora: 6 dígitos não podem ser adivinhados pelo bot.
# ponytail: cache local do processo; com várias instâncias, cada uma conta a sua.
MAX_PAIRING_MISSES: Final = 5

router = Router(tags=["aluno"], auth=x_session_token_auth)
profile_router = Router(tags=["aluno"], auth=x_session_token_auth)
chat_link_router = Router(tags=["aluno"], auth=x_session_token_auth)
internal_router = Router(tags=["interno"], auth=InternalKey())
device_router = Router(tags=["aluno"], auth=x_session_token_auth)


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


@device_router.put("", response={204: None})
def put_device(request: HttpRequest, payload: DeviceIn) -> Status[None]:
    """O app registra o aparelho para receber push."""
    Device.objects.update_or_create(token=payload.token, defaults={"user": _user(request)})
    return Status(204, None)


@device_router.delete("", response={204: None})
def delete_device(request: HttpRequest, payload: DeviceIn) -> Status[None]:
    """Ao sair da conta, o aparelho deixa de receber."""
    Device.objects.filter(token=payload.token, user=_user(request)).delete()
    return Status(204, None)


@profile_router.put("", response=ProfileOut)
def put_profile(request: HttpRequest, payload: ProfileIn) -> User:
    """Nome e interesses, pedidos depois do primeiro idioma e editáveis no Perfil."""
    user = _user(request)
    user.first_name = payload.first_name.strip()
    user.interests = list(dict.fromkeys(payload.interests))  # sem repetir, na ordem escolhida
    user.interest_details = {
        key.value: values
        for key, values in payload.interest_details.items()
        if key.value in user.interests and values  # só do que continua marcado
    }
    user.save(update_fields=["first_name", "interests", "interest_details"])
    return user


@chat_link_router.get("", response=ChatLinkOut)
def get_chat_link(request: HttpRequest) -> ChatLinkOut:
    return ChatLinkOut(linked=ChatLink.objects.filter(user=_user(request)).exists())


@chat_link_router.post("/code", response=PairingCodeOut)
def new_pairing_code(request: HttpRequest) -> PairingCode:
    """Código novo (o anterior deixa de valer). O aluno manda `/conectar <código>` no chat."""
    user = _user(request)
    if ChatLink.objects.filter(user=user).exists():
        raise HttpError(409, "Sua conta já está ligada ao WhatsApp.")

    while True:  # 1 milhão de códigos para poucos pedidos ao mesmo tempo: colisão é rara
        try:
            with transaction.atomic():
                pairing, _ = PairingCode.objects.update_or_create(
                    user=user,
                    defaults={
                        "code": f"{secrets.randbelow(10**6):06d}",
                        "expires_at": timezone.now() + PAIRING_TTL,
                    },
                )
                return pairing
        except IntegrityError:
            continue


@internal_router.post("/chat-links", response=ChatLinkResultOut)
def link_chat(request: HttpRequest, payload: ChatLinkIn) -> ChatLinkResultOut:
    """O agents repassa o `/conectar`: liga o chat à conta e copia idiomas e cartões."""
    misses_key = f"pairing-misses:{payload.chat_user_id}"
    if cache.get(misses_key, 0) >= MAX_PAIRING_MISSES:
        raise HttpError(429, "Tentativas demais. Espere uma hora.")

    pairing = (
        PairingCode.objects.select_related("user")
        .filter(code=payload.code, expires_at__gt=timezone.now())
        .first()
    )
    if pairing is None:
        cache.set(misses_key, cache.get(misses_key, 0) + 1, timeout=3600)
        raise HttpError(404, "Código inválido ou vencido.")
    if ChatLink.objects.filter(chat_user_id=payload.chat_user_id).exists():
        raise HttpError(409, "Este chat já está ligado a uma conta.")

    user = pairing.user
    with transaction.atomic():
        ChatLink.objects.create(user=user, chat_user_id=payload.chat_user_id)
        pairing.delete()
        if not user.first_name and payload.name.strip():
            user.first_name = payload.name.strip()
            user.save(update_fields=["first_name"])
        imported = import_chat_learner(user, payload.learners, payload.cards)

    return ChatLinkResultOut(first_name=user.first_name, cards_imported=imported)
