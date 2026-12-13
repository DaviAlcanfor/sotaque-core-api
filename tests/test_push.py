from datetime import UTC, datetime, timedelta

import pytest
from django.test import Client

from accounts.models import Device, ReminderSettings, User
from catalog.models import Language
from learning.models import ReviewCard, StudyDay
from learning.push import dispatch

DEVICES = "/api/v1/me/devices"
NINE_AM = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)  # 9h em Brasília


class FakeSender:
    def __init__(self, alive: bool = True) -> None:
        self.alive = alive
        self.sent: list[tuple[str, str]] = []

    def send(self, token: str, title: str, body: str) -> bool:
        self.sent.append((token, title))
        return self.alive


@pytest.fixture
def user(db: None) -> User:
    user = User.objects.create_user(email="push@example.com", password="uma-senha-boa-123")
    Device.objects.create(user=user, token="aparelho")
    return user


def add_due_card(user: User) -> None:
    ReviewCard.objects.create(
        user=user,
        language=Language.objects.get(code="fr"),
        front="bonjour",
        back="bom dia",
        due_at=NINE_AM - timedelta(days=1),
    )


def test_due_review_is_sent_once_per_hour(user: User) -> None:
    add_due_card(user)
    sender = FakeSender()

    assert dispatch(sender, NINE_AM) == 1
    assert dispatch(sender, NINE_AM + timedelta(minutes=30)) == 0
    assert sender.sent == [("aparelho", "Hora de revisar")]


def test_nothing_to_practice_stays_quiet(user: User) -> None:
    assert dispatch(FakeSender(), NINE_AM) == 0


def test_no_push_outside_the_chosen_hour_or_after_studying(user: User) -> None:
    add_due_card(user)
    assert dispatch(FakeSender(), NINE_AM + timedelta(hours=1)) == 0

    StudyDay.objects.create(user=user, language_id="fr", day=NINE_AM.date(), reviews=1)
    assert dispatch(FakeSender(), NINE_AM) == 0


def test_quiet_hours_and_daily_limit(user: User) -> None:
    add_due_card(user)
    ReminderSettings.objects.create(user=user, hours=[3, 9, 13, 19])

    assert dispatch(FakeSender(), NINE_AM - timedelta(hours=6)) == 0  # 3h
    assert dispatch(FakeSender(), NINE_AM) == 1
    assert dispatch(FakeSender(), NINE_AM + timedelta(hours=4)) == 1
    assert dispatch(FakeSender(), NINE_AM + timedelta(hours=10)) == 0


def test_dead_token_is_removed(user: User) -> None:
    add_due_card(user)

    assert dispatch(FakeSender(alive=False), NINE_AM) == 0
    assert not Device.objects.exists()


@pytest.mark.django_db
def test_register_and_remove_device(client: Client, session_token: str) -> None:
    headers = {"X-Session-Token": session_token}
    body = {"token": "abc"}

    for _ in range(2):
        response = client.put(DEVICES, body, content_type="application/json", headers=headers)
        assert response.status_code == 204
    assert Device.objects.count() == 1

    response = client.delete(DEVICES, body, content_type="application/json", headers=headers)
    assert response.status_code == 204
    assert not Device.objects.exists()


@pytest.mark.django_db
def test_dispatch_needs_the_key_and_the_credential(client: Client) -> None:
    url = "/api/v1/internal/push/dispatch"

    assert client.post(url).status_code == 401
    assert client.post(url, headers={"X-Internal-Key": "internal-test"}).status_code == 503


def study(user: User, days_ago: int) -> None:
    day = NINE_AM.date() - timedelta(days=days_ago)
    StudyDay.objects.create(user=user, language_id="fr", day=day, messages=1)


def titles(now: datetime) -> list[str]:
    sender = FakeSender()
    dispatch(sender, now)
    return [title for _, title in sender.sent]


def test_streak_at_risk_at_eight_pm(user: User) -> None:
    for days_ago in (1, 2, 3):
        study(user, days_ago)

    assert titles(NINE_AM + timedelta(hours=11)) == ["Sua sequência está em risco"]


@pytest.mark.parametrize(("days_ago", "expected"), [(3, ["Bora voltar?"]), (4, []), (30, [])])
def test_comeback_only_on_the_third_and_seventh_day(
    user: User, days_ago: int, expected: list[str]
) -> None:
    ReminderSettings.objects.create(user=user, hours=[13], daily_mission=False)
    study(user, days_ago)

    assert titles(NINE_AM + timedelta(hours=4)) == expected


def test_weekly_summary_goes_out_even_after_studying(user: User) -> None:
    ReminderSettings.objects.create(user=user, weekly_summary=True)
    sunday_6pm = NINE_AM + timedelta(days=6, hours=9)
    StudyDay.objects.create(user=user, language_id="fr", day=sunday_6pm.date(), messages=1)

    assert titles(sunday_6pm) == ["Resumo da semana"]
