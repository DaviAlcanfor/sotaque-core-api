"""Progresso por idioma: o que a tela de progresso do app mostra, sempre a partir de dado real."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from accounts.models import User
from catalog.models import Lesson
from learning.models import ChatMessage, ReviewCard, StudyDay

WEEK = 7
RECENT_DAYS = 30  # janela do acerto e dos erros: o que mudou no último mês
MASTERED_BOX = 4  # caixas 4 e 5: o cartão já volta só depois de uma semana ou mais


def record_study(
    user: User, code: str, *, messages: int = 0, reviews: int = 0, correct: int = 0
) -> None:
    """Soma ao dia de hoje (Brasília). F() evita perder contagem com duas requisições juntas."""
    day, _ = StudyDay.objects.get_or_create(user=user, language_id=code, day=timezone.localdate())
    StudyDay.objects.filter(pk=day.pk).update(
        messages=F("messages") + messages,
        reviews=F("reviews") + reviews,
        correct=F("correct") + correct,
    )


@dataclass(frozen=True)
class DayActivity:
    day: date
    activities: int

    @property
    def weekday(self) -> int:
        """1 = segunda … 7 = domingo (ISO); o app mostra a inicial sem precisar de calendário."""
        return self.day.isoweekday()


@dataclass(frozen=True)
class LessonProgress:
    lesson_id: int
    saved: int  # expressões da lição que o aluno já guardou como cartão
    total: int


def lesson_progress(user: User, code: str) -> list[LessonProgress]:
    lessons = Lesson.objects.filter(language_id=code, is_published=True).annotate(
        total=Count("expressions", distinct=True),
        saved=Count(
            "expressions__review_cards",
            filter=Q(expressions__review_cards__user=user),
            distinct=True,
        ),
    )
    return [LessonProgress(lesson.pk, lesson.saved, lesson.total) for lesson in lessons]


@dataclass(frozen=True)
class MistakeCount:
    category: str
    count: int


@dataclass(frozen=True)
class Progress:
    streak_days: int
    cards_total: int
    cards_mastered: int
    accuracy: float | None  # None: nenhuma revisão no período
    week: list[DayActivity]  # 7 dias, do mais antigo a hoje
    mistakes: list[MistakeCount]  # do mais frequente ao menos


def streak(active_days: set[date], today: date) -> int:
    """Dias seguidos com estudo até hoje. Se hoje ainda não teve estudo, a sequência que
    terminou ontem continua valendo até o fim do dia."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count += 1
        day -= timedelta(days=1)
    return count


def progress(user: User, code: str) -> Progress:
    today = timezone.localdate()
    since = today - timedelta(days=RECENT_DAYS)
    days = StudyDay.objects.filter(user=user, language_id=code)

    active = set(days.filter(day__gte=today - timedelta(days=366)).values_list("day", flat=True))
    by_day = {
        d.day: d.messages + d.reviews for d in days.filter(day__gt=today - timedelta(days=WEEK))
    }
    recent = days.filter(day__gt=since).aggregate(reviews=Sum("reviews"), correct=Sum("correct"))
    reviewed = recent["reviews"] or 0

    cards = ReviewCard.objects.filter(user=user, language_id=code)
    categories: Counter[str] = Counter(
        correction["category"]
        for corrections in ChatMessage.objects.filter(
            user=user, language_id=code, role=ChatMessage.Role.USER, created_at__date__gt=since
        ).values_list("corrections", flat=True)
        for correction in corrections
    )

    return Progress(
        streak_days=streak(active, today),
        cards_total=cards.count(),
        cards_mastered=cards.filter(box__gte=MASTERED_BOX).count(),
        accuracy=(recent["correct"] or 0) / reviewed if reviewed else None,
        week=[
            DayActivity(day, by_day.get(day, 0))
            for day in (today - timedelta(days=offset) for offset in range(WEEK - 1, -1, -1))
        ],
        mistakes=[
            MistakeCount(category, count)
            for category, count in sorted(categories.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
    )
