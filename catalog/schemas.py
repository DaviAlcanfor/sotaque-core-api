from ninja import ModelSchema

from catalog.models import Expression, Language, Lesson


class LanguageOut(ModelSchema):
    class Meta:
        model = Language
        fields = (
            "code",
            "name_pt",
            "tutor_name",
            "text_direction",
            "writing_system",
            "romanization",
        )


class LessonSummaryOut(ModelSchema):
    class Meta:
        model = Lesson
        fields = ("id", "slug", "title", "summary", "level", "kind")


class ExpressionOut(ModelSchema):
    class Meta:
        model = Expression
        fields = ("id", "text", "translation_pt", "romanization", "note_pt")


class LessonOut(LessonSummaryOut):
    body_pt: str
    language: LanguageOut
    expressions: list[ExpressionOut]
