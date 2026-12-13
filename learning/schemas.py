from datetime import date, datetime
from typing import Literal

from ninja import Field, ModelSchema, Schema

from catalog.models import CefrLevel, Glyph
from learning.models import ChatMessage, DailyMission, Enrollment, ReviewCard
from learning.srs import ReviewResult


class EnrollmentOut(ModelSchema):
    class Meta:
        model = Enrollment
        fields = ("language", "level", "started_at")


class EnrollmentIn(Schema):
    level: CefrLevel = CefrLevel.A1


class MeOut(Schema):
    email: str
    first_name: str
    interests: list[str]
    interest_details: dict[str, list[str]]
    chat_linked: bool
    enrollments: list[EnrollmentOut]

    @staticmethod
    def resolve_chat_linked(obj: object) -> bool:
        return hasattr(obj, "chat_link")


class ReviewCardOut(ModelSchema):
    class Meta:
        model = ReviewCard
        fields = ("id", "language", "front", "back", "note", "mnemonic", "box", "due_at")


class DueReviewsOut(Schema):
    """Os próximos cartões vencidos e quantos vencem no total (a tela mostra "3/12")."""

    due_total: int
    cards: list[ReviewCardOut]


class ReviewAnswerIn(Schema):
    result: ReviewResult


class CorrectionOut(Schema):
    original: str
    corrected: str
    category: str
    explanation_pt: str


class ChatMessageOut(ModelSchema):
    corrections: list[CorrectionOut]

    class Meta:
        model = ChatMessage
        fields = ("id", "role", "text", "created_at", "session")


class ChatMessageIn(Schema):
    text: str = Field(min_length=1, max_length=2000)
    session: int | None = Field(default=None, ge=1)  # sem ela, segue a última conversa


class ChatSessionOut(Schema):
    session: int
    title: str  # o começo da primeira fala do aluno
    started_at: datetime
    messages: int


class LiveLineIn(Schema):
    role: ChatMessage.Role
    text: str = Field(min_length=1, max_length=2000)


class LiveTranscriptIn(Schema):
    """As falas de uma chamada ao vivo, como a legenda do app mostrou, ao desligar."""

    lines: list[LiveLineIn] = Field(min_length=1, max_length=200)
    seconds: int = Field(ge=0, le=4 * 60 * 60)


class ChatTurnOut(Schema):
    """A fala do aluno (com as correções) e a resposta do tutor."""

    sent: ChatMessageOut
    reply: ChatMessageOut
    mission_completed: bool = False  # esta fala concluiu a missão do dia


class DayActivityOut(Schema):
    day: date
    weekday: int
    activities: int


class LessonProgressOut(Schema):
    lesson_id: int
    saved: int
    total: int


class MistakeCountOut(Schema):
    category: str
    count: int


class ProgressOut(Schema):
    streak_days: int
    cards_total: int
    cards_mastered: int
    accuracy: float | None
    week: list[DayActivityOut]
    mistakes: list[MistakeCountOut]


class MissionOut(ModelSchema):
    class Meta:
        model = DailyMission
        fields = ("day", "title", "task", "hint_pt", "target_words", "completed_at")


class CaptionIn(Schema):
    text: str = Field(min_length=1, max_length=2000)


class CaptionOut(Schema):
    text_pt: str


class LiveSessionOut(Schema):
    """Chave efêmera do OpenAI Realtime: o app abre o WebSocket em `url` com ela."""

    client_secret: str
    expires_at: int
    url: str


class QuizQuestionOut(Schema):
    card_id: int
    instruction: str
    prompt: str
    options: list[str]
    answer: int
    note: str


class GlyphExampleOut(Schema):
    word: str
    reading: str
    meaning: str
    image: str = ""  # emoji do significado


class GlyphOut(ModelSchema):
    examples: list[GlyphExampleOut]

    class Meta:
        model = Glyph
        fields = (
            "symbol",
            "name",
            "hint_pt",
            "example_word",
            "example_reading",
            "example_meaning",
            "joins_next",
        )


class GlyphGroupOut(Schema):
    slug: str
    title: str
    about: str


class AlphabetLessonOut(Schema):
    number: int
    group: str  # slug do assunto; vazio no árabe
    state: Literal["done", "current", "locked"]
    due: int
    glyphs: list[GlyphOut]


class AlphabetTrackOut(Schema):
    """Trilha de escrita do aluno: feita, atual ou bloqueada, de três em três letras."""

    learned: int
    total: int
    lessons: list[AlphabetLessonOut]
    groups: list[GlyphGroupOut]  # os assuntos da trilha, em ordem; vazio no árabe


class OwnCardIn(Schema):
    """Cartão que o próprio aluno escreve."""

    front: str = Field(min_length=1, max_length=200)
    back: str = Field(min_length=1, max_length=200)


class ChoiceQuestionOut(Schema):
    area: Literal["reading", "vocabulary"]
    number: int
    text: str
    question: str
    options: list[str]


class PlacementTestOut(Schema):
    choices: list[ChoiceQuestionOut]
    writing: list[str]
    speaking: list[str]


class SpeakingOut(Schema):
    heard: str
    score: int


class PlacementIn(Schema):
    reading: list[str] = Field(max_length=10)  # o texto da opção escolhida, na ordem
    vocabulary: list[str] = Field(max_length=10)
    writing: list[str] = Field(max_length=4)
    speaking: list[int] = Field(max_length=4)  # as notas que a rota de fala devolveu


class PlacementOut(Schema):
    level: str
    scores: dict[str, int]


class InterestLessonOut(Schema):
    id: int
    slug: str
    title: str
    summary: str
    level: str
    kind: str
    topic: str
    for_you: bool


class RecommendationOut(Schema):
    kind: Literal["creator", "music", "series", "movie"]
    title: str
    by: str
    about_pt: str
    url: str
    for_you: bool


class DiscoverOut(Schema):
    lessons: list[InterestLessonOut]
    picks: list[RecommendationOut]
