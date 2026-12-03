"""Rotas do aluno logado. A sessão vem do allauth (header `X-Session-Token`)."""

from dataclasses import dataclass

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from accounts.models import User
from catalog.models import Expression, Language
from learning.models import Enrollment, ReviewCard
from learning.schemas import (
    DueReviewsOut,
    EnrollmentIn,
    EnrollmentOut,
    MeOut,
    ReviewAnswerIn,
    ReviewCardOut,
)
from learning.srs import BOX_INTERVALS, FIRST_BOX, schedule

# Quantos cartões vencidos a tela recebe de uma vez; o resto vem na próxima chamada.
DUE_BATCH = 20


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

    enrollment, _ = Enrollment.objects.update_or_create(
        user=current_user(request), language=language, defaults={"level": payload.level}
    )

    return enrollment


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
    card.save(update_fields=["box", "lapses", "due_at"])

    return card
