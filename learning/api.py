"""Rotas do aluno logado. A sessão vem do allauth (header `X-Session-Token`)."""

import logging
from dataclasses import dataclass

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.db import transaction
from django.db.models import Count, Max, Min
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import File, Router, Status, UploadedFile
from ninja.errors import HttpError

from accounts.models import User
from analytics.events import Properties, app_event, pseudonym, record_all
from analytics.models import EventType
from catalog.models import Expression, Language, Lesson
from learning.alphabet import AlphabetTrack, LessonLockedError, alphabet_track, complete_lesson
from learning.discover import Discover, discover
from learning.models import (
    ChatMessage,
    DailyMission,
    Enrollment,
    PlacementResult,
    ReviewCard,
    StudyDay,
)
from learning.placement import (
    PlacementTest,
    choice_score,
    placement_test,
    speaking_score,
    suggested_level,
    writing_score,
)
from learning.progress import LessonProgress, Progress, lesson_progress, progress, record_study
from learning.quiz import QuizQuestion, build_quiz
from learning.schemas import (
    AlphabetTrackOut,
    CaptionIn,
    CaptionOut,
    ChatMessageIn,
    ChatMessageOut,
    ChatSessionOut,
    ChatTurnOut,
    CorrectionOut,
    DiscoverOut,
    DueReviewsOut,
    EnrollmentIn,
    EnrollmentOut,
    LessonProgressOut,
    LiveSessionOut,
    LiveTranscriptIn,
    MeOut,
    MissionOut,
    OwnCardIn,
    PlacementIn,
    PlacementOut,
    PlacementTestOut,
    ProgressOut,
    QuizQuestionOut,
    ReviewAnswerIn,
    ReviewCardOut,
    SpeakingOut,
)
from learning.srs import BOX_INTERVALS, FIRST_BOX, needs_mnemonic, schedule
from learning.tutor import (
    CallCorrectionIn,
    Correction,
    HistoryLine,
    LiveContext,
    LiveSession,
    MissionIn,
    MnemonicIn,
    NoSpeechError,
    TurnContext,
    TutorUnavailableError,
    ask_mission,
    ask_mnemonic,
    ask_tutor,
    correct_call,
    open_live,
    transcribe,
    translate,
)

logger = logging.getLogger("learning")

# Quantos cartões vencidos a tela recebe de uma vez; o resto vem na próxima chamada.
DUE_BATCH = 20
# Falas que a tela recebe ao abrir e que vão ao tutor como contexto (controle de custo).
CHAT_PAGE = 50
HISTORY_LIMIT = 20
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # o mesmo limite do agent-api


@dataclass(frozen=True)
class DueReviews:
    """O que a rota de revisão devolve; o Ninja converte em `DueReviewsOut`."""

    due_total: int
    cards: list[ReviewCard]


router = Router(tags=["aluno"], auth=x_session_token_auth)


def current_user(request: HttpRequest) -> User:
    """O `auth` do router garante que só chega aqui usuário autenticado."""
    user = request.user
    if not isinstance(user, User):
        raise HttpError(401, "Sessão inválida.")

    return user


@router.get("", response=MeOut)
def get_me(request: HttpRequest) -> User:
    return current_user(request)


@router.put("/languages/{code}", response=EnrollmentOut)
def enroll(request: HttpRequest, code: str, payload: EnrollmentIn) -> Enrollment:
    """Começa um idioma ou muda o nível dele; chamar de novo é seguro (idempotente)."""
    language = get_object_or_404(Language, code=code, is_available=True)

    user = current_user(request)
    previous = Enrollment.objects.filter(user=user, language=language).first()
    enrollment, _ = Enrollment.objects.update_or_create(
        user=user, language=language, defaults={"level": payload.level}
    )

    if previous is None:
        record_all([app_event(user.pk, EventType.ONBOARDING_DONE, code, enrollment.level)])
    elif enrollment.level > previous.level:  # A1 < A2 < B1 < B2 também como texto
        props: Properties = {"from": previous.level, "to": enrollment.level}
        record_all([app_event(user.pk, EventType.LEVEL_UP, code, enrollment.level, props)])

    return enrollment


@router.delete("/languages/{code}", response={204: None})
def leave(request: HttpRequest, code: str) -> Status[None]:
    """Tira o idioma do aluno: some do progresso, da revisão geral e do histórico desse idioma.

    Não tem volta; o app pede confirmação antes. Chamar de novo é seguro.
    """
    user = current_user(request)
    with transaction.atomic():
        for model in (ReviewCard, StudyDay, DailyMission, PlacementResult, ChatMessage):
            model.objects.filter(user=user, language_id=code).delete()
        Enrollment.objects.filter(user=user, language_id=code).delete()

    return Status(204, None)


@router.post("/expressions/{expression_id}/card", response=ReviewCardOut)
def save_expression(request: HttpRequest, expression_id: int) -> ReviewCard:
    """Guarda a expressão para revisar amanhã. Guardar de novo devolve o mesmo cartão."""
    expression = get_object_or_404(
        Expression.objects.select_related("lesson"), id=expression_id, lesson__is_published=True
    )

    card, _ = ReviewCard.objects.get_or_create(
        user=current_user(request),
        expression=expression,
        defaults={
            "language_id": expression.lesson.language_id,
            "front": expression.text,
            "back": expression.translation_pt,
            "note": expression.note_pt,
            "box": FIRST_BOX,
            "due_at": timezone.now() + BOX_INTERVALS[FIRST_BOX],
        },
    )

    return card


@router.post("/lessons/{lesson_id}/cards", response=list[ReviewCardOut])
def save_lesson(request: HttpRequest, lesson_id: int) -> list[ReviewCard]:
    """Abrir a lição guarda tudo dela para revisar; repetir não duplica."""
    lessons = Lesson.objects.filter(is_published=True)
    lesson = get_object_or_404(lessons, id=lesson_id)
    user = current_user(request)
    ReviewCard.objects.bulk_create(
        (new_card(user, expression, lesson.language_id) for expression in lesson.expressions.all()),
        ignore_conflicts=True,
    )
    return list(ReviewCard.objects.filter(user=user, expression__lesson=lesson))


def new_card(user: User, expression: Expression, language_id: str) -> ReviewCard:
    return ReviewCard(
        user=user,
        expression=expression,
        language_id=language_id,
        front=expression.text,
        back=expression.translation_pt,
        note=expression.note_pt,
        box=FIRST_BOX,
        due_at=timezone.now() + BOX_INTERVALS[FIRST_BOX],
    )


@router.get("/reviews", response=DueReviewsOut)
def all_due_reviews(request: HttpRequest) -> DueReviews:
    """A revisão geral: o que venceu em todos os idiomas, do mais atrasado ao mais novo."""
    due = ReviewCard.objects.filter(user=current_user(request), due_at__lte=timezone.now())
    return DueReviews(due_total=due.count(), cards=list(due[:DUE_BATCH]))


@router.get("/languages/{code}/cards", response=list[ReviewCardOut])
def list_cards(request: HttpRequest, code: str) -> list[ReviewCard]:
    """O baralho do aluno nesse idioma, do mais novo ao mais antigo."""
    cards = ReviewCard.objects.filter(user=current_user(request), language_id=code)
    return list(cards.order_by("-created_at", "-id"))


@router.post("/languages/{code}/cards", response=ReviewCardOut)
def create_card(request: HttpRequest, code: str, payload: OwnCardIn) -> ReviewCard:
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)
    return ReviewCard.objects.create(
        user=user,
        language_id=code,
        front=payload.front,
        back=payload.back,
        due_at=timezone.now(),
    )


@router.delete("/cards/{card_id}", response={204: None})
def delete_card(request: HttpRequest, card_id: int) -> Status[None]:
    get_object_or_404(ReviewCard, id=card_id, user=current_user(request)).delete()
    return Status(204, None)


@router.get("/languages/{code}/placement", response=PlacementTestOut)
def get_placement(request: HttpRequest, code: str) -> PlacementTest:
    get_object_or_404(Language, code=code, is_available=True)
    return placement_test(code)


@router.post("/languages/{code}/placement/speaking/{number}", response=SpeakingOut)
def grade_speaking(
    request: HttpRequest, code: str, number: int, audio: File[UploadedFile]
) -> SpeakingOut:
    """O aluno leu a frase `number` em voz alta."""
    get_object_or_404(Language, code=code, is_available=True)
    sentences = placement_test(code).speaking
    if not 0 <= number < len(sentences):
        raise HttpError(404, "Essa frase não existe.")
    if audio.size is None or audio.size > MAX_AUDIO_BYTES:
        raise HttpError(413, "Áudio grande demais (máximo de 10 MB).")
    try:
        heard = transcribe(code, audio.name or "audio.m4a", audio.read())
    except NoSpeechError:
        return SpeakingOut(heard="", score=0)
    except TutorUnavailableError as exc:
        raise HttpError(503, "Não consegui ouvir agora. Tente de novo.") from exc

    return SpeakingOut(heard=heard, score=speaking_score(sentences[number], heard))


@router.post("/languages/{code}/placement", response=PlacementOut)
def submit_placement(request: HttpRequest, code: str, payload: PlacementIn) -> PlacementResult:
    """Corrige o teste, guarda o perfil por área e já matricula no nível sugerido."""
    user = current_user(request)
    language = get_object_or_404(Language, code=code, is_available=True)
    scores = {
        "reading": choice_score(code, "reading", payload.reading),
        "vocabulary": choice_score(code, "vocabulary", payload.vocabulary),
    }

    written = [line for line in payload.writing if line.strip()]
    expected = len(placement_test(code).writing)
    try:
        corrections = (
            correct_call(
                CallCorrectionIn(language=code, level="B1", learner_name="", lines=written)
            )
            if written
            else []
        )
        scores["writing"] = writing_score(payload.writing, corrections, expected)
    except TutorUnavailableError:
        logger.warning("nivelamento sem a nota de escrita: o tutor não respondeu")

    if payload.speaking:  # pulou a fala (sem microfone): a área fica de fora
        clamped = [min(100, max(0, score)) for score in payload.speaking]
        scores["speaking"] = round(sum(clamped) / len(clamped))

    level = suggested_level(scores)
    Enrollment.objects.update_or_create(user=user, language=language, defaults={"level": level})
    return PlacementResult.objects.create(user=user, language=language, scores=scores, level=level)


@router.get("/languages/{code}/reviews", response=DueReviewsOut)
def due_reviews(request: HttpRequest, code: str) -> DueReviews:
    due = ReviewCard.objects.filter(
        user=current_user(request), language_id=code, due_at__lte=timezone.now()
    )

    return DueReviews(due_total=due.count(), cards=list(due[:DUE_BATCH]))


@router.post("/reviews/{card_id}", response=ReviewCardOut)
def answer_review(request: HttpRequest, card_id: int, payload: ReviewAnswerIn) -> ReviewCard:
    card = get_object_or_404(ReviewCard, id=card_id, user=current_user(request))

    card.box, card.lapses, card.due_at = schedule(
        card.box, card.lapses, payload.result, timezone.now()
    )
    if payload.result == "again" and needs_mnemonic(card.lapses):
        card.mnemonic = leech_tip(card) or card.mnemonic
    card.save(update_fields=["box", "lapses", "due_at", "mnemonic"])
    remembered = payload.result != "again"
    record_study(card.user, card.language_id, reviews=1, correct=int(remembered))
    correct: Properties = {"correct": remembered}
    record_all([app_event(card.user_id, EventType.CARD_REVIEWED, card.language_id, None, correct)])

    return card


def leech_tip(card: ReviewCard) -> str:
    """Macete para o cartão teimoso. Sem o tutor, a resposta segue sem macete."""
    enrollment = Enrollment.objects.filter(user_id=card.user_id, language_id=card.language_id)
    level = enrollment.values_list("level", flat=True).first() or "A1"
    context = MnemonicIn(
        language=card.language_id, level=level, card_front=card.front, card_back=card.back
    )
    try:
        return ask_mnemonic(context)[:300]
    except TutorUnavailableError:
        logger.warning("mnemonic unavailable")
        return ""


@router.get("/languages/{code}/progress", response=ProgressOut)
def get_progress(request: HttpRequest, code: str) -> Progress:
    """Sequência, cartões, acerto, atividade da semana e onde mais erra, nesse idioma."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)

    return progress(user, code)


@router.get("/languages/{code}/lesson-progress", response=list[LessonProgressOut])
def get_lesson_progress(request: HttpRequest, code: str) -> list[LessonProgress]:
    """Quantas expressões de cada lição o aluno já salvou."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)

    return lesson_progress(user, code)


@router.get("/languages/{code}/discover", response=DiscoverOut)
def get_discover(request: HttpRequest, code: str) -> Discover:
    """Vocabulário e recomendações de criadores, música, séries e filmes pelo gosto do aluno."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)

    return discover(user, code)


@router.get("/languages/{code}/quiz", response=list[QuizQuestionOut])
def get_quiz(
    request: HttpRequest,
    code: str,
    lesson_id: int | None = None,
    expression_id: int | None = None,
) -> list[QuizQuestion]:
    """Até 5 perguntas dos cartões do aluno; a resposta vai para POST /me/reviews/{card_id}."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)

    return build_quiz(user, code, lesson_id=lesson_id, expression_id=expression_id)


@router.get("/languages/{code}/alphabet", response=AlphabetTrackOut)
def get_alphabet(request: HttpRequest, code: str) -> AlphabetTrack:
    """Trilha de escrita (árabe, chinês). Idioma de alfabeto latino devolve a trilha vazia."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)

    return alphabet_track(user, code)


@router.post("/languages/{code}/alphabet/lessons/{number}", response=AlphabetTrackOut)
def finish_alphabet_lesson(request: HttpRequest, code: str, number: int) -> AlphabetTrack:
    """Conclui a lição: as letras dela viram cartões e a próxima é liberada."""
    user = current_user(request)
    get_object_or_404(Enrollment, user=user, language_id=code)
    try:
        return complete_lesson(user, code, number)
    except LookupError as exc:
        raise HttpError(404, "Essa lição não existe.") from exc
    except LessonLockedError as exc:
        raise HttpError(409, "Conclua a lição anterior primeiro.") from exc


@router.get("/languages/{code}/mission", response=MissionOut)
def get_mission(request: HttpRequest, code: str) -> DailyMission:
    """A missão de hoje: o agent-api cria na primeira vez do dia e ela fica guardada."""
    user = current_user(request)
    enrollment = get_object_or_404(Enrollment, user=user, language_id=code)
    today = timezone.localdate()
    mission = DailyMission.objects.filter(user=user, language_id=code, day=today).first()
    if mission is not None:
        return mission

    context = MissionIn(
        language=code,
        level=enrollment.level,
        learner_name=user.first_name,
        interests=user.interests,
        interest_details=user.interest_details,
    )
    try:
        plan = ask_mission(context)
    except TutorUnavailableError as exc:
        raise HttpError(503, "A missão de hoje não veio. Tente de novo.") from exc

    # get_or_create: dois pedidos ao mesmo tempo ficam com a mesma missão.
    mission, _ = DailyMission.objects.get_or_create(
        user=user,
        language_id=code,
        day=today,
        defaults={
            "title": plan.title[:120],
            "task": plan.task,
            "hint_pt": plan.hint_pt[:300],
            "target_words": plan.target_words[:5],
        },
    )
    return mission


@dataclass(frozen=True)
class ChatTurn:
    sent: ChatMessage
    reply: ChatMessage
    mission_completed: bool = False


def last_session(user: User, code: str) -> int:
    mine = ChatMessage.objects.filter(user=user, language_id=code)
    return int(mine.aggregate(last=Max("session"))["last"] or 1)


@router.get("/languages/{code}/chat/sessions", response=list[ChatSessionOut])
def chat_sessions(request: HttpRequest, code: str) -> list[ChatSessionOut]:
    """As conversas do aluno nesse idioma, da mais nova para a mais antiga."""
    mine = ChatMessage.objects.filter(user=current_user(request), language_id=code)
    totals = mine.values("session").annotate(started_at=Min("created_at"), messages=Count("id"))
    # A primeira fala do aluno em cada conversa vira o título.
    titles: dict[int, str] = {}
    for session, text in mine.filter(role="user").values_list("session", "text"):
        titles.setdefault(session, text[:60])
    return [
        ChatSessionOut(title=titles.get(row["session"], ""), **row)
        for row in totals.order_by("-session")
    ]


@router.get("/languages/{code}/chat/search", response=list[ChatMessageOut])
def search_chat(request: HttpRequest, code: str, q: str) -> list[ChatMessage]:
    """Onde uma palavra apareceu, em qualquer conversa; as mais novas primeiro."""
    term = q.strip()[:100]
    if not term:
        return []
    mine = ChatMessage.objects.filter(user=current_user(request), language_id=code)
    return list(mine.filter(text__icontains=term).order_by("-created_at", "-id")[:CHAT_PAGE])


@router.get("/languages/{code}/chat", response=list[ChatMessageOut])
def chat_history(request: HttpRequest, code: str, session: int | None = None) -> list[ChatMessage]:
    """As últimas falas da conversa nesse idioma, da mais antiga para a mais nova."""
    user = current_user(request)
    recent = ChatMessage.objects.filter(
        user=user, language_id=code, session=session or last_session(user, code)
    )
    return list(reversed(recent.order_by("-created_at", "-id")[:CHAT_PAGE]))


@router.post("/languages/{code}/chat", response=ChatTurnOut)
def send_chat(request: HttpRequest, code: str, payload: ChatMessageIn) -> ChatTurn:
    """Um turno: manda a fala e o histórico ao agent-api e grava as duas falas."""
    user = current_user(request)
    enrollment = get_object_or_404(Enrollment, user=user, language_id=code)

    return chat_turn(enrollment, payload.text, kind="text", session=payload.session)


@router.post("/languages/{code}/chat/audio", response=ChatTurnOut)
def send_chat_audio(
    request: HttpRequest, code: str, audio: File[UploadedFile], session: int | None = None
) -> ChatTurn:
    """O mesmo turno, falado: o agent-api transcreve e a transcrição vira a fala do aluno."""
    enrollment = get_object_or_404(Enrollment, user=current_user(request), language_id=code)
    if audio.size is None or audio.size > MAX_AUDIO_BYTES:
        raise HttpError(413, "Áudio grande demais (máximo de 10 MB).")

    try:
        text = transcribe(code, audio.name or "audio.m4a", audio.read())
    except NoSpeechError as exc:
        raise HttpError(422, "Não deu para entender o áudio. Tente de novo.") from exc
    except TutorUnavailableError as exc:
        raise HttpError(503, "O tutor não respondeu. Tente de novo.") from exc

    return chat_turn(enrollment, text[:2000], kind="audio", audio_bytes=audio.size, session=session)


@router.post("/languages/{code}/live", response=LiveSessionOut)
def start_live(request: HttpRequest, code: str) -> LiveSession:
    """Chamada ao vivo: o agent-api cria a sessão do Realtime com o tutor do idioma e o app
    conecta direto na OpenAI com a chave efêmera."""
    user = current_user(request)
    enrollment = get_object_or_404(Enrollment, user=user, language_id=code)
    context = LiveContext(
        language=code,
        level=enrollment.level,
        learner_name=user.first_name,
        interests=user.interests,
        interest_details=user.interest_details,
        safety_id=pseudonym("app", str(user.pk)),
    )
    try:
        return open_live(context)
    except TutorUnavailableError as exc:
        raise HttpError(503, "O modo ao vivo não está disponível agora. Tente de novo.") from exc


@router.post("/languages/{code}/live/translation", response=CaptionOut)
def translate_caption(request: HttpRequest, code: str, payload: CaptionIn) -> CaptionOut:
    """O aluno tocou na legenda do tutor: a fala em português."""
    get_object_or_404(Enrollment, user=current_user(request), language_id=code)
    try:
        return CaptionOut(text_pt=translate(code, payload.text))
    except TutorUnavailableError as exc:
        raise HttpError(503, "A tradução não veio. Tente de novo.") from exc


@router.post("/languages/{code}/live/transcript", response=list[CorrectionOut])
def save_live_transcript(
    request: HttpRequest, code: str, payload: LiveTranscriptIn
) -> list[Correction]:
    """Fim da chamada: as falas entram na conversa e no progresso, como as do chat, e os
    erros do aluno viram correção e cartão; a tela da chamada mostra as correções. A
    correção vem depois de gravar: se o tutor falhar, a chamada continua salva (lista vazia)."""
    user = current_user(request)
    enrollment = get_object_or_404(Enrollment, user=user, language_id=code)
    said = sum(line.role == ChatMessage.Role.USER for line in payload.lines)

    with transaction.atomic():
        session = last_session(user, code)
        saved = ChatMessage.objects.bulk_create(
            ChatMessage(
                user=user, language_id=code, role=line.role, text=line.text, session=session
            )
            for line in payload.lines
        )
        record_study(user, code, messages=said)
        record_all(
            [
                app_event(
                    user.pk,
                    EventType.LIVE_CALL,
                    code,
                    enrollment.level,
                    {"seconds": payload.seconds, "turns": said},
                )
            ]
        )

    learner_lines = [m for m in saved if m.role == ChatMessage.Role.USER]
    return correct_live_call(enrollment, learner_lines) if learner_lines else []


def correct_live_call(enrollment: Enrollment, lines: list[ChatMessage]) -> list[Correction]:
    """Cada erro fica na fala onde apareceu (ou na última, se o trecho não bater)."""
    # ponytail: chamada síncrona ao agent-api dentro da requisição; a tela da chamada
    # encerrada espera mostrando "Corrigindo…". Fila só se o tempo de resposta virar problema.
    user, code = enrollment.user, enrollment.language_id
    context = CallCorrectionIn(
        language=code,
        level=enrollment.level,
        learner_name=user.first_name,
        interests=user.interests,
        interest_details=user.interest_details,
        lines=[m.text for m in lines],
    )
    try:
        corrections = correct_call(context)
    except TutorUnavailableError:
        logger.warning("chamada ao vivo gravada sem correção: o tutor não respondeu")
        return []

    with transaction.atomic():
        for correction in corrections:
            where = next(
                (m for m in lines if correction.original.lower() in m.text.lower()), lines[-1]
            )
            where.corrections.append(correction.model_dump())
        ChatMessage.objects.bulk_update(lines, ["corrections"])
        cards_from_corrections(user, code, corrections)
        record_all(
            app_event(
                user.pk,
                EventType.CORRECTION_SHOWN,
                code,
                enrollment.level,
                {"category": c.category},
            )
            for c in corrections
        )
    return corrections


def chat_turn(
    enrollment: Enrollment,
    text: str,
    kind: str,
    audio_bytes: int | None = None,
    session: int | None = None,
) -> ChatTurn:
    user, code = enrollment.user, enrollment.language_id
    session = session or last_session(user, code)
    mine = ChatMessage.objects.filter(user=user, language_id=code, session=session)
    recent = mine.order_by("-created_at", "-id")
    history = [HistoryLine(role=m.role, text=m.text) for m in reversed(recent[:HISTORY_LIMIT])]
    context = TurnContext(
        language=code,
        level=enrollment.level,
        learner_name=user.first_name,
        interests=user.interests,
        interest_details=user.interest_details,
        history=history,
        text=text,
    )

    try:
        proposal = ask_tutor(context)
    except TutorUnavailableError as exc:
        raise HttpError(503, "O tutor não respondeu. Tente de novo.") from exc

    corrections = [c.model_dump() for c in proposal.corrections]
    with transaction.atomic():
        sent = ChatMessage.objects.create(
            user=user,
            language_id=code,
            session=session,
            role="user",
            text=text,
            corrections=corrections,
        )
        reply = ChatMessage.objects.create(
            user=user, language_id=code, session=session, role="assistant", text=proposal.reply
        )
        cards_from_corrections(user, code, proposal.corrections)
        record_study(user, code, messages=1)
        # Conclui a missão de hoje ainda aberta, se houver (update devolve quantas mudou).
        completed = DailyMission.objects.filter(
            user=user, language_id=code, day=timezone.localdate(), completed_at__isnull=True
        ).update(completed_at=timezone.now())
        size: Properties = {"kind": kind, "chars": len(text)}
        if audio_bytes is not None:
            size["bytes"] = audio_bytes
        level = enrollment.level
        record_all(
            [app_event(user.pk, EventType.MESSAGE_SENT, code, level, size)]
            + [
                app_event(
                    user.pk, EventType.CORRECTION_SHOWN, code, level, {"category": c.category}
                )
                for c in proposal.corrections
            ]
            + ([app_event(user.pk, EventType.MISSION_COMPLETED, code, level)] if completed else [])
        )

    return ChatTurn(sent=sent, reply=reply, mission_completed=bool(completed))


def cards_from_corrections(user: User, code: str, corrections: list[Correction]) -> None:
    """Cada erro corrigido vira cartão para amanhã, como no chat do WhatsApp
    (`cards_from_mistakes` no agents). O mesmo erro de novo não duplica o cartão."""
    due_at = timezone.now() + BOX_INTERVALS[FIRST_BOX]
    for correction in corrections:
        ReviewCard.objects.get_or_create(
            user=user,
            language_id=code,
            front=f'Corrija: "{correction.original}"'[:200],
            back=correction.corrected[:200],
            defaults={"note": correction.explanation_pt[:200], "due_at": due_at},
        )
