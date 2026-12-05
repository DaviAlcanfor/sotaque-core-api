from ninja import Field, ModelSchema, Schema

from accounts.models import ReminderSettings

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
