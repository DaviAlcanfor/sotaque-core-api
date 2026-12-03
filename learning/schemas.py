from ninja import ModelSchema, Schema

from catalog.models import CefrLevel
from learning.models import Enrollment, ReviewCard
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
    enrollments: list[EnrollmentOut]


class ReviewCardOut(ModelSchema):
    class Meta:
        model = ReviewCard
        fields = ("id", "language", "front", "back", "note", "box", "due_at")


class DueReviewsOut(Schema):
    """Os próximos cartões vencidos e quantos vencem no total (a tela mostra "3/12")."""

    due_total: int
    cards: list[ReviewCardOut]


class ReviewAnswerIn(Schema):
    result: ReviewResult
