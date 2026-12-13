"""Do que você curte: lições de vocabulário e recomendações escolhidas pelos interesses do aluno."""

from dataclasses import dataclass
from urllib.parse import quote_plus

from accounts.models import User
from catalog.models import Lesson, LessonTopic, Pick, PickKind

YOUTUBE_SEARCH = "https://www.youtube.com/results?search_query="
WEB_SEARCH = "https://www.google.com/search?q="


@dataclass(frozen=True)
class InterestLesson:
    id: int
    slug: str
    title: str
    summary: str
    level: str
    kind: str
    topic: str
    for_you: bool


@dataclass(frozen=True)
class Recommendation:
    kind: str
    title: str
    by: str
    about_pt: str
    url: str
    for_you: bool


@dataclass(frozen=True)
class Discover:
    lessons: list[InterestLesson]
    picks: list[Recommendation]


def search_url(pick: Pick) -> str:
    """Busca, não link direto: canal que muda de endereço não quebra a recomendação."""
    if pick.kind in (PickKind.CREATOR, PickKind.MUSIC):
        return YOUTUBE_SEARCH + quote_plus(pick.title)
    return WEB_SEARCH + quote_plus(f"{pick.title} onde assistir")


def _matches(interests: list[str], mine: set[str]) -> bool:
    return bool(mine.intersection(interests))


def discover(user: User, code: str) -> Discover:
    """Tudo do idioma, o que bate com os interesses primeiro (marcado `for_you`)."""
    mine = set(user.interests)
    lessons = [
        InterestLesson(
            lesson.pk,
            lesson.slug,
            lesson.title,
            lesson.summary,
            lesson.level,
            lesson.kind,
            lesson.topic,
            _matches(lesson.interests, mine),
        )
        for lesson in Lesson.objects.filter(
            language_id=code, topic=LessonTopic.INTERESTS, is_published=True
        )
    ]
    picks = [
        Recommendation(
            pick.kind,
            pick.title,
            pick.by,
            pick.about_pt,
            search_url(pick),
            # Sem interesse marcado vale para todo mundo, mas só aparece "para você" quem bate.
            _matches(pick.interests, mine),
        )
        for pick in Pick.objects.filter(language_id=code, is_published=True)
    ]
    return Discover(
        sorted(lessons, key=lambda item: not item.for_you),
        sorted(picks, key=lambda item: not item.for_you),
    )
