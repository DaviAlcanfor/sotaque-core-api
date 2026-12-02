from django.contrib import admin

from learning.models import Enrollment


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin[Enrollment]):
    list_display = ("user", "language", "level", "started_at")
    list_filter = ("language", "level")
    search_fields = ("user__email",)
