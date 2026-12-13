"""Envio pelo Firebase Cloud Messaging (API HTTP v1)."""

import json
from typing import Final

from django.conf import settings
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SCOPES: Final = ["https://www.googleapis.com/auth/firebase.messaging"]
TIMEOUT_SECONDS: Final = 10


class FcmClient:
    def __init__(self) -> None:
        info = json.loads(settings.FIREBASE_SERVICE_ACCOUNT)
        credentials = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)  # type: ignore[no-untyped-call]
        self._session = AuthorizedSession(credentials)  # type: ignore[no-untyped-call]
        self._url = f"https://fcm.googleapis.com/v1/projects/{info['project_id']}/messages:send"

    def send(self, token: str, title: str, body: str) -> bool:
        """Envia uma notificação. `False` se o token morreu (app desinstalado)."""
        response = self._session.post(
            self._url,
            json={"message": {"token": token, "notification": {"title": title, "body": body}}},
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code == 404:  # UNREGISTERED
            return False
        response.raise_for_status()
        return True
