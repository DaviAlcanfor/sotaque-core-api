from datetime import datetime

from ninja import Field, Schema

from analytics.models import Channel, EventType
from catalog.models import CefrLevel

MAX_BATCH = 500


class EventIn(Schema):
    user_id: str = Field(min_length=1, max_length=100)  # id do canal; vira pseudônimo ao gravar
    occurred_at: datetime
    event_type: EventType
    channel: Channel
    language: str | None = Field(default=None, min_length=2, max_length=2)
    level: CefrLevel | None = None
    # Sem conteúdo: tamanho da mensagem sim, a mensagem não (docs/eventos.md).
    properties: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=10)


class EventBatchIn(Schema):
    events: list[EventIn] = Field(min_length=1, max_length=MAX_BATCH)


class EventBatchOut(Schema):
    accepted: int
