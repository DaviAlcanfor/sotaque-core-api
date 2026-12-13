from typing import Any, ClassVar

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class UserManager(BaseUserManager["User"]):
    """Login por e-mail: não existe username."""

    use_in_migrations = True

    def create_user(
        self, email: str, password: str | None = None, **extra: Any
    ) -> "User":  # Any: repassa campos do modelo, como no Django
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)

        return user

    def create_superuser(
        self, email: str, password: str | None = None, **extra: Any
    ) -> "User":  # Any: idem
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)

        return self.create_user(email, password, **extra)


class Interest(models.TextChoices):
    """Os mesmos valores de `Interest` em `sotaque-agents/domain/levels.py`: mudou lá, muda aqui."""

    MUSIC = "music", "Música"
    RAP = "rap", "Rap e trap"
    ROCK = "rock", "Rock"
    KPOP = "kpop", "K-pop"
    BRAZILIAN_MUSIC = "brazilian_music", "Música brasileira"
    SERIES = "series", "Séries"
    MOVIES = "movies", "Filmes"
    ANIME = "anime", "Animes"
    BOOKS = "books", "Livros"
    GAMES = "games", "Games"
    ESPORTS = "esports", "E-sports"
    FOOTBALL = "football", "Futebol"
    BASKETBALL = "basketball", "Basquete"
    FORMULA1 = "formula1", "Fórmula 1"
    GYM = "gym", "Academia"
    RUNNING = "running", "Corrida"
    MARTIAL_ARTS = "martial_arts", "Lutas"
    TRAVEL = "travel", "Viagem"
    FOOD = "food", "Comida"
    COOKING = "cooking", "Cozinhar"
    COFFEE = "coffee", "Café"
    WORK = "work", "Trabalho"
    CAREER = "career", "Carreira"
    BUSINESS = "business", "Negócios"
    FINANCE = "finance", "Finanças"
    TECH = "tech", "Tecnologia"
    PROGRAMMING = "programming", "Programação"
    DATA = "data", "Dados"
    AI = "ai", "Inteligência artificial"
    SCIENCE = "science", "Ciência"
    SPACE = "space", "Espaço"
    HISTORY = "history", "História"
    PHILOSOPHY = "philosophy", "Filosofia"
    PSYCHOLOGY = "psychology", "Psicologia"
    ART = "art", "Arte"
    DESIGN = "design", "Design"
    PHOTOGRAPHY = "photography", "Fotografia"
    FASHION = "fashion", "Moda"
    NATURE = "nature", "Natureza"
    PETS = "pets", "Bichos"
    CARS = "cars", "Carros"
    SCHOOL = "school", "Escola"
    UNIVERSITY = "university", "Faculdade"
    EXCHANGE = "exchange", "Intercâmbio"


class User(AbstractUser):
    username = None  # type: ignore[assignment]  # o e-mail é o identificador
    email = models.EmailField("e-mail", unique=True)
    interests = models.JSONField(
        "interesses",
        default=list,
        blank=True,
        help_text="Valores de Interest; o tutor puxa assunto daqui.",
    )
    interest_details = models.JSONField(
        "detalhes dos interesses",
        default=dict,
        blank=True,
        help_text='Quais, dentro de cada interesse: {"games": ["Elden Ring"]}.',
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    objects: ClassVar[UserManager] = UserManager()  # type: ignore[assignment]

    def __str__(self) -> str:
        return self.email


def default_reminder_hours() -> list[int]:
    return [9, 19]  # os mesmos horários padrão do bot


class ReminderSettings(models.Model):
    """O que o aluno quer receber e quando. O push sai de `learning/push.py`; os lembretes do
    WhatsApp ficam no agents."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="reminders")
    hours = models.JSONField(
        "horários", default=default_reminder_hours, help_text="Horas do dia, 0 a 23."
    )
    review_due = models.BooleanField("revisão do dia", default=True)
    daily_mission = models.BooleanField("missão do dia", default=True)
    weekly_summary = models.BooleanField("resumo da semana", default=False)
    voice_replies = models.BooleanField("responder em áudio", default=False)
    updated_at = models.DateTimeField("atualizado em", auto_now=True)
    last_push_at = models.DateTimeField("último push", null=True, blank=True)
    pushes_today = models.PositiveSmallIntegerField("pushes no dia do último", default=0)

    class Meta:
        verbose_name = "lembretes"
        verbose_name_plural = "lembretes"

    def __str__(self) -> str:
        return f"{self.user} · {self.hours}"


class Device(models.Model):
    """Um aparelho que recebe push. O token é do FCM e muda de dono se outra conta entrar."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="devices")
    token = models.CharField("token do FCM", max_length=512, unique=True)
    updated_at = models.DateTimeField("visto em", auto_now=True)

    class Meta:
        verbose_name = "aparelho"

    def __str__(self) -> str:
        return f"{self.user} · {self.token[:12]}…"


class ChatLink(models.Model):
    """O aluno do WhatsApp/Telegram ligado à conta do app (um chat por conta)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="chat_link")
    chat_user_id = models.CharField("aluno no chat", max_length=100, unique=True)
    linked_at = models.DateTimeField("ligado em", auto_now_add=True)

    class Meta:
        verbose_name = "ligação com o chat"
        verbose_name_plural = "ligações com o chat"

    def __str__(self) -> str:
        return f"{self.user} · chat"


class PairingCode(models.Model):
    """Código de 6 dígitos que o app mostra e o aluno manda ao bot (`/conectar 123456`)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="pairing_code")
    code = models.CharField("código", max_length=6, unique=True)
    expires_at = models.DateTimeField("vale até")

    class Meta:
        verbose_name = "código de pareamento"
        verbose_name_plural = "códigos de pareamento"

    def __str__(self) -> str:
        return f"{self.user} · código"
