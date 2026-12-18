from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts.models import UserAvailability
from apps.accounts.services.auth_service import _revoke_user_outstanding_tokens
from apps.accounts.services.session_service import SessionActivityService
from apps.core.exceptions import ValidationDomainError
from apps.core.services import BaseService


class _UpdateProfileOperation(BaseService):
    ALLOWED_FIELDS = {
        "display_name",
        "first_name",
        "last_name",
        "signature",
        "ui_settings",
        "availability",
    }

    def _run(self, *, user, **fields):
        updated_fields = []
        for attr in self.ALLOWED_FIELDS:
            if attr in fields:
                value = fields[attr]
                if attr == "availability" and value not in UserAvailability.values:
                    raise ValidationDomainError(
                        code="invalid_availability",
                        message="Disponibilidade inválida.",
                        details={"availability": ["Valores permitidos: ONLINE, BUSY, OFFLINE."]},
                    )
                setattr(user, attr, value)
                updated_fields.append(attr)

        if updated_fields:
            updated_fields.append("updated_at")
            user.save(update_fields=updated_fields)
        return user


class _ChangePasswordOperation(BaseService):
    def _run(self, *, user, current_password: str, new_password: str) -> None:
        if not user.check_password(current_password or ""):
            raise ValidationDomainError(
                code="invalid_current_password",
                message="A senha atual está incorreta.",
                details={"current_password": ["Senha atual incorreta."]},
            )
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

        _revoke_user_outstanding_tokens(user.id)
        self.register_post_commit(
            lambda: SessionActivityService().revoke_all_user_sessions(user.id)
        )


class _UpdateAvailabilityOperation(BaseService):
    def _run(self, *, user, availability: str):
        if availability not in UserAvailability.values:
            raise ValidationDomainError(
                code="invalid_availability",
                message="Disponibilidade inválida.",
                details={"availability": ["Valores permitidos: ONLINE, BUSY, OFFLINE."]},
            )
        user.availability = availability
        user.save(update_fields=["availability", "updated_at"])
        return user


class ProfileService:
    """Service for self-service profile updates and password changes."""

    def update_profile(self, *, user, **fields):
        return _UpdateProfileOperation().execute(user=user, **fields)

    def change_password(self, *, user, current_password: str, new_password: str) -> None:
        _ChangePasswordOperation().execute(
            user=user,
            current_password=current_password,
            new_password=new_password,
        )


class AvailabilityService:
    """Service for updating user operational availability."""

    def update_availability(self, *, user, availability: str):
        return _UpdateAvailabilityOperation().execute(user=user, availability=availability)
