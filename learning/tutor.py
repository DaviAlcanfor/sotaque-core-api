"""Cliente do agent-api: o core monta o contexto autorizado e recebe a proposta do turno.

Contrato espelhado de `sotaque-agents/src/agent_api/schemas/tutor.py`. Mudou lá, muda aqui.
"""

import base64
import http.client
import urllib.error
import urllib.request

from django.conf import settings
from pydantic import BaseModel, Field, ValidationError

TIMEOUT_S = 60  # por chamada ao agent-api (o turno faz duas chamadas ao modelo lá dentro)


class HistoryLine(BaseModel):
    role: str  # ChatMessage.Role; o agent-api valida os valores
    text: str


class TurnContext(BaseModel):
    language: str
    level: str
    learner_name: str = ""
    interests: list[str] = Field(default_factory=list)
    interest_details: dict[str, list[str]] = Field(default_factory=dict)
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


class CallCorrectionIn(BaseModel):
    language: str
    level: str
    learner_name: str = ""
    interests: list[str] = Field(default_factory=list)
    interest_details: dict[str, list[str]] = Field(default_factory=dict)
    lines: list[str]  # só as falas do aluno


class CallCorrectionOut(BaseModel):
    corrections: list[Correction] = Field(default_factory=list)


class TranscriptionIn(BaseModel):
    language: str
    filename: str
    audio_b64: str


class TranscriptionOut(BaseModel):
    transcript: str


class LiveContext(BaseModel):
    language: str
    level: str
    learner_name: str = ""
    interests: list[str] = Field(default_factory=list)
    interest_details: dict[str, list[str]] = Field(default_factory=dict)
    safety_id: str  # pseudônimo do aluno, nunca e-mail


class LiveSession(BaseModel):
    client_secret: str
    expires_at: int
    url: str


class MissionIn(BaseModel):
    language: str
    level: str
    learner_name: str = ""
    interests: list[str] = Field(default_factory=list)
    interest_details: dict[str, list[str]] = Field(default_factory=dict)


class MissionOut(BaseModel):
    title: str
    task: str
    hint_pt: str
    target_words: list[str] = Field(default_factory=list)


class MnemonicIn(BaseModel):
    language: str
    level: str
    card_front: str
    card_back: str


class MnemonicOut(BaseModel):
    tip_pt: str


class TranslationIn(BaseModel):
    language: str
    text: str


class TranslationOut(BaseModel):
    text_pt: str


class TutorUnavailableError(Exception):
    """O agent-api não respondeu ou respondeu algo fora do contrato."""


class NoSpeechError(Exception):
    """O áudio chegou, mas não tinha fala que desse para transcrever."""


def _post[T: BaseModel](path: str, body: BaseModel, out: type[T]) -> T:
    request = urllib.request.Request(
        f"{settings.AGENT_API_URL}{path}",
        data=body.model_dump_json().encode(),
        headers={"Content-Type": "application/json", "X-Internal-Key": settings.INTERNAL_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310  URL vem do Settings
            return out.model_validate_json(response.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 422 and path.endswith("/transcriptions"):
            raise NoSpeechError from exc
        raise TutorUnavailableError from exc
    # OSError cobre URLError e timeout; HTTPException, a conexão fechada sem resposta
    # (RemoteDisconnected).
    except (http.client.HTTPException, OSError, ValidationError) as exc:
        raise TutorUnavailableError from exc


def ask_tutor(context: TurnContext) -> TurnProposal:
    return _post("/v1/tutor/turns", context, TurnProposal)


def transcribe(language: str, filename: str, audio: bytes) -> str:
    body = TranscriptionIn(
        language=language, filename=filename, audio_b64=base64.b64encode(audio).decode()
    )
    return _post("/v1/tutor/transcriptions", body, TranscriptionOut).transcript


def open_live(context: LiveContext) -> LiveSession:
    return _post("/v1/tutor/live-sessions", context, LiveSession)


def correct_call(context: CallCorrectionIn) -> list[Correction]:
    return _post("/v1/tutor/call-corrections", context, CallCorrectionOut).corrections


def ask_mission(context: MissionIn) -> MissionOut:
    return _post("/v1/tutor/missions", context, MissionOut)


def ask_mnemonic(context: MnemonicIn) -> str:
    return _post("/v1/tutor/mnemonics", context, MnemonicOut).tip_pt


def translate(language: str, text: str) -> str:
    return _post(
        "/v1/tutor/translations", TranslationIn(language=language, text=text), TranslationOut
    ).text_pt
