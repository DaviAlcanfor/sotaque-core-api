"""O que o aluno já tinha no chat (idiomas, níveis e cartões) entra na conta do app ao ligar.

O agents manda os dados junto com o código de pareamento; ele continua com os dele (cópia).
"""

from accounts.models import User
from accounts.schemas import ChatCardIn, ChatLearnerIn
from catalog.models import CefrLevel, Glyph, Language
from learning.models import Enrollment, ReviewCard


def import_chat_learner(user: User, learners: list[ChatLearnerIn], cards: list[ChatCardIn]) -> int:
    """Matricula nos idiomas que faltam e copia os cartões que a conta ainda não tem.
    Devolve quantos cartões entraram."""
    available = set(Language.objects.filter(is_available=True).values_list("code", flat=True))
    for learner in learners:
        if learner.language in available and learner.level in CefrLevel.values:
            # Matrícula que já existe no app fica como está (o nível de lá vale).
            Enrollment.objects.get_or_create(
                user=user, language_id=learner.language, defaults={"level": learner.level}
            )

    enrolled = set(Enrollment.objects.filter(user=user).values_list("language_id", flat=True))
    have = set(ReviewCard.objects.filter(user=user).values_list("language_id", "front"))
    glyphs = {(g.language_id, g.symbol): g for g in Glyph.objects.filter(language_id__in=enrolled)}
    have_glyphs = set(
        ReviewCard.objects.filter(user=user, glyph__isnull=False).values_list("glyph_id", flat=True)
    )

    new: list[ReviewCard] = []
    for card in cards:
        if card.language not in enrolled or (card.language, card.front) in have:
            continue
        glyph = glyphs.get((card.language, card.symbol)) if card.symbol else None
        if glyph is not None:
            if glyph.id in have_glyphs:
                continue
            have_glyphs.add(glyph.id)
        have.add((card.language, card.front))
        new.append(
            ReviewCard(
                user=user,
                language_id=card.language,
                glyph=glyph,
                front=card.front,
                back=card.back,
                box=card.box,
                lapses=card.lapses,
                due_at=card.due_at,
            )
        )
    ReviewCard.objects.bulk_create(new)

    return len(new)
