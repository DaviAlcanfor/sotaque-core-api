from ninja import ModelSchema, Schema

from catalog.models import CefrLevel
from learning.models import Enrollment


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
