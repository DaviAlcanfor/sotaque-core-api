"""Catálogo público: idiomas disponíveis e lições publicadas."""

from django.db.models import QuerySet
from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Router

from catalog.models import Language, Lesson, LessonTopic
from catalog.schemas import LanguageOut, LessonOut, LessonSummaryOut

router = Router(tags=["catálogo"])


def published_lessons() -> QuerySet[Lesson]:
    return Lesson.objects.filter(is_published=True, language__is_available=True)


@router.get("/languages", response=list[LanguageOut])
def list_languages(request: HttpRequest) -> QuerySet[Language]:
    return Language.objects.filter(is_available=True)


@router.get("/languages/{code}/lessons", response=list[LessonSummaryOut])
def list_lessons(request: HttpRequest, code: str) -> QuerySet[Lesson]:
    language = get_object_or_404(Language, code=code, is_available=True)

    # As de interesse saem em /me/languages/{code}/discover, filtradas pelo gosto do aluno.
    return published_lessons().filter(language=language).exclude(topic=LessonTopic.INTERESTS)


@router.get("/lessons/{lesson_id}", response=LessonOut)
def get_lesson(request: HttpRequest, lesson_id: int) -> Lesson:
    lessons = published_lessons().select_related("language").prefetch_related("expressions")

    return get_object_or_404(lessons, id=lesson_id)
