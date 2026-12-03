"""Cliente do agent-api: o core monta o contexto autorizado e recebe a proposta do turno.

Contrato espelhado de `sotaque-agents/src/agent_api/schemas/tutor.py`. Mudou lá, muda aqui.
"""

import urllib.error
import urllib.request

from django.conf import settings
from pydantic import BaseModel, Field, ValidationError

TIMEOUT_S = 60  # correção + resposta: duas chamadas ao modelo


class HistoryLine(BaseModel):
    role: str  # ChatMessage.Role; o agent-api valida os valores
    text: str


class TurnContext(BaseModel):
    language: str
    level: str
    learner_name: str = ""
    history: list[HistoryLine] = Field(default_factory=list)
    text: str


class Correction(BaseModel):
    original: str
    corrected: str
    category: str
    explanation_pt: str


class TurnProposal(BaseModel):
    reply: str
    corrections: list[Correction] = Field(default_factory=list)
    natural_version: str | None = None


class TutorUnavailableError(Exception):
    """O agent-api não respondeu ou respondeu algo fora do contrato."""


def ask_tutor(context: TurnContext) -> TurnProposal:
    request = urllib.request.Request(
        f"{settings.AGENT_API_URL}/v1/tutor/turns",
        data=context.model_dump_json().encode(),
        headers={"Content-Type": "application/json", "X-Internal-Key": settings.AGENT_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310  URL vem do Settings
            return TurnProposal.model_validate_json(response.read())
    except (urllib.error.URLError, TimeoutError, ValidationError) as exc:
        raise TutorUnavailableError from exc
