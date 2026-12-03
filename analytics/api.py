"""Entrada de eventos dos outros serviços (agents e gateways), autenticada pela chave interna."""

import secrets

from django.conf import settings
from django.http import HttpRequest
from ninja import Router
from ninja.security import APIKeyHeader

from analytics.events import pseudonym, record_all
from analytics.models import Event
from analytics.schemas import EventBatchIn, EventBatchOut


class InternalKey(APIKeyHeader):
    param_name = "X-Internal-Key"

    def authenticate(self, request: HttpRequest, key: str | None) -> bool:
        expected = settings.INTERNAL_API_KEY
        return bool(expected and key and secrets.compare_digest(key, expected))


router = Router(tags=["interno"], auth=InternalKey())


@router.post("/events", response=EventBatchOut)
def receive_events(request: HttpRequest, payload: EventBatchIn) -> EventBatchOut:
    accepted = record_all(
        Event(**event.dict() | {"user_id": pseudonym(event.channel, event.user_id)})
        for event in payload.events
    )
    return EventBatchOut(accepted=accepted)
