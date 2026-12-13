from datetime import datetime
from typing import Annotated

from ninja import Field, ModelSchema, Schema

from accounts.models import Interest, ReminderSettings

MAX_REMINDER_HOURS = 5


class RemindersOut(ModelSchema):
    class Meta:
        model = ReminderSettings
        fields = ("hours", "review_due", "daily_mission", "weekly_summary", "voice_replies")


class RemindersIn(Schema):
    hours: list[int] = Field(max_length=MAX_REMINDER_HOURS)
    review_due: bool
    daily_mission: bool
    weekly_summary: bool
    voice_replies: bool


InterestDetails = dict[
    Interest,
    Annotated[list[Annotated[str, Field(max_length=40)]], Field(max_length=10)],
]


class ProfileIn(Schema):
    first_name: str = Field(max_length=80)
    interests: list[Interest] = Field(max_length=len(Interest))
    interest_details: InterestDetails = Field(default_factory=dict)


class ProfileOut(Schema):
    first_name: str
    interests: list[Interest]
    interest_details: dict[str, list[str]]


class ChatLinkOut(Schema):
    linked: bool


class PairingCodeOut(Schema):
    code: str
    expires_at: datetime


class ChatLearnerIn(Schema):
    """Um idioma do aluno no chat."""

    language: str = Field(max_length=8)
    level: str = Field(max_length=2)


class ChatCardIn(Schema):
    language: str = Field(max_length=8)
    front: str = Field(max_length=200)
    back: str = Field(max_length=200)
    symbol: str | None = Field(default=None, max_length=8)  # cartões da trilha de escrita
    box: int = Field(ge=1, le=5)
    lapses: int = Field(ge=0, le=10_000)
    due_at: datetime


class ChatLinkIn(Schema):
    """O que o agents manda quando o aluno escreve `/conectar 123456` no chat."""

    code: str = Field(min_length=6, max_length=6)
    chat_user_id: str = Field(min_length=1, max_length=100)
    name: str = Field(default="", max_length=80)
    learners: list[ChatLearnerIn] = Field(default_factory=list, max_length=10)
    cards: list[ChatCardIn] = Field(default_factory=list, max_length=5000)


class ChatLinkResultOut(Schema):
    first_name: str
    cards_imported: int


class DeviceIn(Schema):
    token: str = Field(min_length=1, max_length=512)
