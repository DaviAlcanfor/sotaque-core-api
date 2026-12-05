import pytest
from django.test import Client

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/reminders"
BODY = {"review_due": True, "daily_mission": False, "weekly_summary": True, "voice_replies": False}


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def test_a_new_learner_gets_the_bot_defaults(client: Client, session_token: str) -> None:
    body = client.get(URL, headers=auth(session_token)).json()

    assert body == {
        "hours": [9, 19],
        "review_due": True,
        "daily_mission": True,
        "weekly_summary": False,
        "voice_replies": False,
    }


def test_saving_keeps_sorted_unique_hours(client: Client, session_token: str) -> None:
    payload = {"hours": [21, 7, 21], **BODY}

    saved = client.put(URL, payload, "application/json", headers=auth(session_token))

    assert saved.status_code == 200
    assert saved.json()["hours"] == [7, 21]
    again = client.get(URL, headers=auth(session_token)).json()
    assert again["hours"] == [7, 21] and again["weekly_summary"] is True


def test_invalid_hours_are_refused(client: Client, session_token: str) -> None:
    late = client.put(URL, {"hours": [24], **BODY}, "application/json", headers=auth(session_token))
    many = client.put(
        URL, {"hours": [1, 2, 3, 4, 5, 6], **BODY}, "application/json", headers=auth(session_token)
    )

    assert late.status_code == 422 and many.status_code == 422


def test_reminders_need_a_session(client: Client) -> None:
    assert client.get(URL).status_code == 401
