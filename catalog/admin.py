from django.contrib import admin

from catalog.models import Expression, Glyph, Language, Lesson, Pick


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin[Language]):
    list_display = (
        "code",
        "name_pt",
        "tutor_name",
        "text_direction",
        "writing_system",
        "is_available",
    )
    list_editable = ("is_available",)


class ExpressionInline(admin.TabularInline[Expression, Lesson]):
    model = Expression
    extra = 3
    fields = ("position", "text", "translation_pt", "romanization", "note_pt", "image")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin[Lesson]):
    list_display = ("title", "language", "kind", "topic", "level", "position", "is_published")
    list_filter = ("language", "kind", "topic", "level", "is_published")
    list_editable = ("position", "is_published")
    search_fields = ("title", "expressions__text", "expressions__translation_pt")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (ExpressionInline,)


@admin.register(Glyph)
class GlyphAdmin(admin.ModelAdmin[Glyph]):
    list_display = ("symbol", "name", "language", "group", "position", "hint_pt")
    list_filter = ("language", "group")
    list_editable = ("position",)
    search_fields = ("symbol", "name", "hint_pt")


@admin.register(Pick)
class PickAdmin(admin.ModelAdmin[Pick]):
    list_display = ("title", "by", "language", "kind", "position", "is_published")
    list_filter = ("language", "kind", "is_published")
    list_editable = ("position", "is_published")
    search_fields = ("title", "by", "about_pt")
