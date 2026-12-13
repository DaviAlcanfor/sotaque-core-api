import pytest
from django.test import Client

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/profile"


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


def test_name_and_interests_are_saved_and_show_in_me(client: Client, session_token: str) -> None:
    payload = {"first_name": "  Davi ", "interests": ["music", "travel", "music"]}

    saved = client.put(URL, payload, "application/json", headers=auth(session_token))

    assert saved.status_code == 200
    assert saved.json()["interests"] == ["music", "travel"]
    assert saved.json()["first_name"] == "Davi"
    me = client.get("/api/v1/me", headers=auth(session_token)).json()
    assert me["first_name"] == "Davi" and me["interests"] == ["music", "travel"]


def test_unknown_interest_is_refused(client: Client, session_token: str) -> None:
    payload = {"first_name": "Davi", "interests": ["astrologia"]}

    assert (
        client.put(URL, payload, "application/json", headers=auth(session_token)).status_code == 422
    )


def test_a_new_account_has_no_interests(client: Client, session_token: str) -> None:
    assert client.get("/api/v1/me", headers=auth(session_token)).json()["interests"] == []
