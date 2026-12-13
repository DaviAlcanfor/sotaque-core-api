"""Disparo dos pushes, chamado de hora em hora por um cron com a chave interna."""

from django.conf import settings
from django.http import HttpRequest
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from analytics.api import InternalKey
from learning.fcm import FcmClient
from learning.push import dispatch

router = Router(tags=["interno"], auth=InternalKey())


class PushDispatchOut(Schema):
    notified: int


@router.post("/push/dispatch", response=PushDispatchOut)
def dispatch_push(request: HttpRequest) -> PushDispatchOut:
    if not settings.FIREBASE_SERVICE_ACCOUNT:
        raise HttpError(503, "Push desligado: falta FIREBASE_SERVICE_ACCOUNT.")
    return PushDispatchOut(notified=dispatch(FcmClient(), timezone.now()))
