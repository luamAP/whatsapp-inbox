import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import update_last_login
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import PasswordResetCode
from apps.accounts.services.session_service import (
    SecuritySettingsService,
    SessionActivityService,
)
from apps.accounts.tasks import send_password_reset_code_email_task
from apps.core.exceptions import AuthenticationDomainError, ValidationDomainError
from apps.core.services import BaseService

User = get_user_model()


def _revoke_user_outstanding_tokens(user_id: int) -> None:
    for token in OutstandingToken.objects.filter(user_id=user_id):
        BlacklistedToken.objects.get_or_create(token=token)


class AuthService:
    """Authentication service issuing session-aware JWT pairs and handling logout."""

    def login(self, *, email: str, password: str) -> dict:
        normalized_email = (email or "").strip().lower()
        user = User.objects.filter(email__iexact=normalized_email).first()
        if user is None or not user.is_active or not user.check_password(password):
            raise AuthenticationDomainError(
                code="invalid_credentials",
                message="E-mail ou senha inválidos, ou usuário inativo.",
            )

        sid = SessionActivityService().create_session(user.id)
        refresh = RefreshToken.for_user(user)
        refresh["sid"] = sid
        access = refresh.access_token
        access["sid"] = sid

        if settings.SIMPLE_JWT.get("UPDATE_LAST_LOGIN", True):
            update_last_login(None, user)

        sec = SecuritySettingsService().get_settings()
        return {
            "access": str(access),
            "refresh": str(refresh),
            "user": user,
            "session_policy": {
                "expire_session_on_tab_close": sec.expire_session_on_tab_close,
                "session_inactivity_timeout_minutes": sec.session_inactivity_timeout_minutes,
            },
        }

    def refresh_tokens(self, *, refresh_token: str) -> dict:
        try:
            token = RefreshToken(refresh_token)
        except TokenError as exc:
            raise AuthenticationDomainError(
                code="invalid_refresh_token",
                message="Token de atualização inválido ou expirado.",
            ) from exc

        user_id = token.get("user_id")
        sid = token.get("sid")
        user = User.objects.filter(id=user_id, is_active=True).first()
        if user is None:
            raise AuthenticationDomainError(
                code="invalid_refresh_token",
                message="Usuário não encontrado ou inativo.",
            )

        SessionActivityService().touch_session(user.id, sid)

        if settings.SIMPLE_JWT.get("BLACKLIST_AFTER_ROTATION", True):
            try:
                token.blacklist()
            except AttributeError:
                pass

        new_refresh = RefreshToken.for_user(user)
        new_refresh["sid"] = sid
        new_access = new_refresh.access_token
        new_access["sid"] = sid

        return {
            "access": str(new_access),
            "refresh": str(new_refresh),
        }

    def logout(
        self,
        *,
        refresh_token: str | None = None,
        user_id: int | None = None,
        sid: str | None = None,
    ) -> None:
        resolved_sid = sid
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                if resolved_sid is None:
                    resolved_sid = token.get("sid")
                token.blacklist()
            except TokenError:
                pass

        SessionActivityService().revoke_session(user_id, resolved_sid)


class _RequestPasswordResetOperation(BaseService):
    def _run(self, *, email: str) -> None:
        normalized_email = (email or "").strip().lower()
        user = User.objects.filter(email__iexact=normalized_email, is_active=True).first()
        if user is None:
            return

        now = timezone.now()
        cooldown = int(getattr(settings, "PASSWORD_RESET_RESEND_COOLDOWN_SECONDS", 60))
        latest = PasswordResetCode.objects.filter(user=user).order_by("-created_at").first()
        if latest and (now - latest.created_at).total_seconds() < cooldown:
            return

        PasswordResetCode.objects.filter(
            user=user,
            used_at__isnull=True,
            invalidated_at__isnull=True,
        ).update(invalidated_at=now)

        code_length = max(4, int(getattr(settings, "PASSWORD_RESET_CODE_LENGTH", 6)))
        ttl_minutes = max(1, int(getattr(settings, "PASSWORD_RESET_CODE_TTL_MINUTES", 15)))
        max_attempts = max(1, int(getattr(settings, "PASSWORD_RESET_MAX_ATTEMPTS", 5)))
        code = "".join(secrets.choice("0123456789") for _ in range(code_length))

        PasswordResetCode.objects.create(
            user=user,
            code_hash=make_password(code),
            expires_at=now + timedelta(minutes=ttl_minutes),
            max_attempts=max_attempts,
        )

        self.register_post_commit(
            lambda: send_password_reset_code_email_task.delay(
                user_id=user.id,
                recipient_email=user.email,
                username=user.username,
                code=code,
                ttl_minutes=ttl_minutes,
            )
        )


class _VerifyPasswordResetCodeOperation(BaseService):
    def _run(self, *, email: str, code: str) -> dict:
        normalized_email = (email or "").strip().lower()
        user = User.objects.filter(email__iexact=normalized_email, is_active=True).first()
        if user is None:
            raise ValidationDomainError(
                code="invalid_reset_code",
                message="Código de verificação inválido ou expirado.",
            )

        now = timezone.now()
        reset_code = (
            PasswordResetCode.objects.select_for_update()
            .filter(
                user=user,
                used_at__isnull=True,
                invalidated_at__isnull=True,
                expires_at__gt=now,
            )
            .order_by("-created_at")
            .first()
        )
        if reset_code is None:
            raise ValidationDomainError(
                code="invalid_reset_code",
                message="Código de verificação inválido ou expirado.",
            )

        if not check_password(code or "", reset_code.code_hash):
            reset_code.attempts += 1
            if reset_code.attempts >= reset_code.max_attempts:
                reset_code.invalidated_at = now
            reset_code.save(update_fields=["attempts", "invalidated_at", "updated_at"])
            return {
                "valid": False,
                "error": ValidationDomainError(
                    code="invalid_reset_code",
                    message="Código de verificação inválido ou expirado.",
                ),
            }

        return {"valid": True, "expires_at": reset_code.expires_at}


class _ConfirmPasswordResetOperation(BaseService):
    def _run(self, *, email: str, code: str, new_password: str) -> dict:
        normalized_email = (email or "").strip().lower()
        user = User.objects.filter(email__iexact=normalized_email, is_active=True).first()
        if user is None:
            raise ValidationDomainError(
                code="invalid_reset_code",
                message="Código de verificação inválido ou expirado.",
            )

        now = timezone.now()
        reset_code = (
            PasswordResetCode.objects.select_for_update()
            .filter(
                user=user,
                used_at__isnull=True,
                invalidated_at__isnull=True,
                expires_at__gt=now,
            )
            .order_by("-created_at")
            .first()
        )
        if reset_code is None:
            raise ValidationDomainError(
                code="invalid_reset_code",
                message="Código de verificação inválido ou expirado.",
            )

        if not check_password(code or "", reset_code.code_hash):
            reset_code.attempts += 1
            if reset_code.attempts >= reset_code.max_attempts:
                reset_code.invalidated_at = now
            reset_code.save(update_fields=["attempts", "invalidated_at", "updated_at"])
            return {
                "ok": False,
                "error": ValidationDomainError(
                    code="invalid_reset_code",
                    message="Código de verificação inválido ou expirado.",
                ),
            }

        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise ValidationDomainError(
                code="invalid_password",
                message="A nova senha não atende aos requisitos de segurança.",
                details={"new_password": list(exc.messages)},
            ) from exc

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])

        reset_code.used_at = now
        reset_code.save(update_fields=["used_at", "updated_at"])

        _revoke_user_outstanding_tokens(user.id)
        self.register_post_commit(
            lambda: SessionActivityService().revoke_all_user_sessions(user.id)
        )
        return {"ok": True}


class PasswordResetService:
    """Service orchestrating OTP password reset via email."""

    def request_reset(self, *, email: str) -> None:
        _RequestPasswordResetOperation().execute(email=email)

    def verify_code(self, *, email: str, code: str) -> dict:
        result = _VerifyPasswordResetCodeOperation().execute(email=email, code=code)
        if not result.get("valid", False):
            raise result["error"]
        return result

    def confirm_reset(self, *, email: str, code: str, new_password: str) -> None:
        result = _ConfirmPasswordResetOperation().execute(
            email=email,
            code=code,
            new_password=new_password,
        )
        if not result.get("ok", True):
            raise result["error"]
