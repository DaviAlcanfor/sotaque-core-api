from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    name = "analytics"
    verbose_name = "Análise"

    def ready(self) -> None:
        from analytics import signals  # noqa: F401  registra os receivers
