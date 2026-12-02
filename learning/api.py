"""Rotas do aluno logado. A sessão vem do allauth (header `X-Session-Token`)."""

from allauth.headless.contrib.ninja.security import x_session_token_auth
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from accounts.models import User
from catalog.models import Language
from learning.models import Enrollment
from learning.schemas import EnrollmentIn, EnrollmentOut, MeOut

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
