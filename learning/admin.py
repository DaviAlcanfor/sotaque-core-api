from django.contrib import admin

from learning.models import Enrollment, ReviewCard


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin[Enrollment]):
    list_display = ("user", "language", "level", "started_at")
    list_filter = ("language", "level")
    search_fields = ("user__email",)


@admin.register(ReviewCard)
class ReviewCardAdmin(admin.ModelAdmin[ReviewCard]):
    list_display = ("user", "language", "front", "box", "due_at")
    list_filter = ("language", "box")
    search_fields = ("user__email", "front")
