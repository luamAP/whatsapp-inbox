from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import Q, UniqueConstraint
from django.db.models.functions import Lower

from apps.core.models import TimeStampedModel


class UserRole(models.TextChoices):
    ADMIN = "ADMIN", "Administrador"
    AGENT = "AGENT", "Atendente"


class UserAvailability(models.TextChoices):
    ONLINE = "ONLINE", "Online"
    BUSY = "BUSY", "Ocupado"
    OFFLINE = "OFFLINE", "Offline"


class UserManager(BaseUserManager):
    """Custom manager supporting email login and Etapa 1 create_user compatibility."""

    use_in_migrations = True

    def _create_user(self, email: str | None, password: str | None, **extra_fields):
        username = extra_fields.pop("username", None)
        if not email and username:
            email = f"{username}@local.invalid"
        if not email:
            raise ValueError("O campo email é obrigatório.")

        normalized_email = self.normalize_email(email).strip().lower()
        if not username:
            username = normalized_email.split("@", 1)[0]
        username = str(username).strip()
        if not username:
            raise ValueError("O campo username é obrigatório.")

        user = self.model(email=normalized_email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str | None = None, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", UserRole.AGENT)
        return self._create_user(email=email, password=password, **extra_fields)

    def create_superuser(self, email: str | None = None, password: str | None = None, **extra_fields):
        extra_fields["role"] = UserRole.ADMIN
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_active"] = True
        return self._create_user(email=email, password=password, **extra_fields)


class User(AbstractUser):
    """Custom user model using email for login and username for internal identification."""

    email = models.EmailField("email address", unique=True)
    username = models.CharField("username", max_length=150, unique=True)
    role = models.CharField(
        max_length=16,
        choices=UserRole.choices,
        default=UserRole.AGENT,
        db_index=True,
    )
    display_name = models.CharField(max_length=150, blank=True, default="")
    availability = models.CharField(
        max_length=16,
        choices=UserAvailability.choices,
        default=UserAvailability.OFFLINE,
        db_index=True,
    )
    signature = models.TextField(blank=True, default="")
    ui_settings = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    objects = UserManager()

    class Meta:
        db_table = "accounts_user"
        constraints = [
            UniqueConstraint(Lower("email"), name="uq_accounts_user_email_ci"),
            UniqueConstraint(Lower("username"), name="uq_accounts_user_username_ci"),
        ]

    def __str__(self) -> str:
        return self.username or self.email


class AuthSecuritySettings(TimeStampedModel):
    """Singleton security configuration managed by administrators."""

    singleton_key = models.PositiveSmallIntegerField(default=1, unique=True, editable=False)
    expire_session_on_tab_close = models.BooleanField(default=False)
    session_inactivity_timeout_minutes = models.PositiveIntegerField(default=60)

    class Meta:
        db_table = "accounts_auth_security_settings"
        constraints = [
            models.CheckConstraint(
                condition=Q(session_inactivity_timeout_minutes__gte=5),
                name="ck_accounts_security_inactivity_min_5",
            ),
        ]

    def __str__(self) -> str:
        return f"AuthSecuritySettings(timeout={self.session_inactivity_timeout_minutes}m)"


class PasswordResetCode(TimeStampedModel):
    """Hashed OTP verification code for password reset via email."""

    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="password_reset_codes",
    )
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField(db_index=True)
    used_at = models.DateTimeField(null=True, blank=True)
    invalidated_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)

    class Meta:
        db_table = "accounts_password_reset_code"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"PasswordResetCode(user_id={self.user_id}, expires_at={self.expires_at})"


class Team(TimeStampedModel):
    """Operational team / department anticipated from Etapa 8 (D-01)."""

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    members = models.ManyToManyField(
        "accounts.User",
        through="TeamMembership",
        related_name="teams",
    )

    class Meta:
        db_table = "accounts_team"
        ordering = ["name"]
        constraints = [
            UniqueConstraint(Lower("name"), name="uq_accounts_team_name_ci"),
        ]

    def __str__(self) -> str:
        return self.name


class TeamMembership(TimeStampedModel):
    """Membership linking users to teams."""

    team = models.ForeignKey(
        Team,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="team_memberships",
    )

    class Meta:
        db_table = "accounts_team_membership"
        constraints = [
            UniqueConstraint(fields=["team", "user"], name="uq_accounts_team_membership"),
        ]

    def __str__(self) -> str:
        return f"TeamMembership(team_id={self.team_id}, user_id={self.user_id})"
