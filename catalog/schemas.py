from ninja import ModelSchema, Schema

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
        fields = ("id", "slug", "title", "summary", "level", "kind", "topic")


class BlockOut(Schema):
    text: str
    role: str  # subject, verb, object, time, place, adjective, article, noun, particle, ...
    gloss: str
    romanization: str = ""  # pinyin ou transliteração da peça; vazio nos idiomas de alfabeto latino


class ExpressionOut(ModelSchema):
    blocks: list[BlockOut]

    class Meta:
        model = Expression
        fields = ("id", "text", "translation_pt", "romanization", "note_pt", "image")


class LessonOut(LessonSummaryOut):
    body_pt: str
    language: LanguageOut
    expressions: list[ExpressionOut]
