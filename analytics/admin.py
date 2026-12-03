from django.contrib import admin
from django.http import HttpRequest

from analytics.models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin[Event]):
    """Só leitura: eventos não se editam (o trigger do sotaque-database recusa)."""

    list_display = ("occurred_at", "event_type", "channel", "language", "user_id")
    list_filter = ("event_type", "channel", "language")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Event | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Event | None = None) -> bool:
        return False
