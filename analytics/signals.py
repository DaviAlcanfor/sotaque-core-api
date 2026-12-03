from allauth.account.signals import user_signed_up
from django.dispatch import receiver
from django.http import HttpRequest

from accounts.models import User
from analytics.events import app_event, record_all
from analytics.models import EventType


@receiver(user_signed_up)
def on_signed_up(request: HttpRequest, user: User, **_kwargs: object) -> None:
    record_all([app_event(user.pk, EventType.SIGNED_UP)])
