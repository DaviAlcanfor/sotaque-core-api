import pytest
from django.test import Client

from learning import api
from learning.tutor import MissionIn, MissionOut, TutorUnavailableError

pytestmark = pytest.mark.django_db

URL = "/api/v1/me/languages/fr/mission"


def auth(token: str) -> dict[str, str]:
    return {"X-Session-Token": token}


@pytest.fixture
def enrolled(client: Client, session_token: str) -> str:
    client.put(
        "/api/v1/me/languages/fr", {"level": "A2"}, "application/json", headers=auth(session_token)
    )
    return session_token


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[MissionIn]:
    calls: list[MissionIn] = []

    def fake(context: MissionIn) -> MissionOut:
        calls.append(context)
        return MissionOut(
            title="No café", task="Commande un café.", hint_pt="Use je voudrais.", target_words=[]
        )

    monkeypatch.setattr(api, "ask_mission", fake)
    return calls


def test_the_mission_is_made_once_a_day(
    client: Client, enrolled: str, asked: list[MissionIn]
) -> None:
    client.put(
        "/api/v1/me/profile",
        {"first_name": "Bia", "interests": ["travel"]},
        "application/json",
        headers=auth(enrolled),
    )

    first = client.get(URL, headers=auth(enrolled)).json()
    again = client.get(URL, headers=auth(enrolled)).json()

    assert first == again
    assert first["title"] == "No café"
    assert len(asked) == 1
    assert (asked[0].level, asked[0].learner_name, asked[0].interests) == ("A2", "Bia", ["travel"])


def test_without_the_tutor_the_mission_is_503(
    client: Client, enrolled: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_: MissionIn) -> MissionOut:
        raise TutorUnavailableError

    monkeypatch.setattr(api, "ask_mission", down)

    assert client.get(URL, headers=auth(enrolled)).status_code == 503


def test_the_mission_needs_the_enrollment(client: Client, session_token: str) -> None:
    assert client.get(URL, headers=auth(session_token)).status_code == 404
