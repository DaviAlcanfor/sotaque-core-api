from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from accounts.models import ChatLink, Device, ReminderSettings, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin[User]):
    ordering = ("email",)
    list_display = ("email", "first_name", "is_staff", "date_joined")
    search_fields = ("email", "first_name")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Perfil", {"fields": ("first_name", "last_name")}),
        ("Permissões", {"fields": ("is_active", "is_staff", "is_superuser", "groups")}),
        ("Datas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),)


@admin.register(ReminderSettings)
class ReminderSettingsAdmin(admin.ModelAdmin[ReminderSettings]):
    list_display = ("user", "hours", "review_due", "daily_mission", "weekly_summary", "updated_at")
    search_fields = ("user__email",)


# Desfazer a ligação com o chat (o aluno pede ao suporte).
admin.site.register(ChatLink)


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin[Device]):
    list_display = ("user", "updated_at")
