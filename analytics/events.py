"""Gravação de eventos. Evento é medida, não regra de produto: se falhar, o aluno não percebe."""

import logging
from collections.abc import Iterable

from django.db import DatabaseError, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from analytics.models import Channel, Event, EventType

logger = logging.getLogger("analytics")

Properties = dict[str, str | int | float | bool]


def pseudonym(channel: str, raw_id: str) -> str:
    """O id que vai para a análise. Os serviços mandam o id do canal (telefone, chatId, pk do
    app) e só o HMAC é gravado; o mesmo aluno no mesmo canal dá sempre o mesmo pseudônimo.
    Trocar a DJANGO_SECRET_KEY (ou o algoritmo, fixo aqui) quebra essa continuidade."""
    digest = salted_hmac("sotaque.analytics", f"{channel}:{raw_id}", algorithm="sha256")
    return digest.hexdigest()[:24]


def record_all(events: Iterable[Event]) -> int:
    """Grava num savepoint: se a tabela faltar ou um evento for recusado, o resto da
    requisição segue (e o erro fica no log, sem os dados do aluno)."""
    batch = list(events)
    try:
        with transaction.atomic():
            Event.objects.bulk_create(batch)
    except DatabaseError:
        logger.exception("analytics: %d evento(s) não gravados", len(batch))
        return 0
    return len(batch)


def app_event(
    user_pk: int,
    event_type: EventType,
    language: str | None = None,
    level: str | None = None,
    properties: Properties | None = None,
) -> Event:
    return Event(
        user_id=pseudonym(Channel.APP, str(user_pk)),
        occurred_at=timezone.now(),
        event_type=event_type,
        channel=Channel.APP,
        language=language,
        level=level,
        properties=properties or {},
    )
