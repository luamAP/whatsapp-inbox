from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts.models import UserRole
from apps.accounts.services.auth_service import _revoke_user_outstanding_tokens
from apps.accounts.services.session_service import SessionActivityService
from apps.core.exceptions import NotFoundDomainError, ValidationDomainError
from apps.core.services import BaseService

User = get_user_model()


def _ensure_not_last_active_admin(target_user) -> None:
    other_active_admins = (
        User.objects.select_for_update()
        .filter(role=UserRole.ADMIN, is_active=True)
        .exclude(pk=target_user.pk)
    )
    if not other_active_admins.exists():
        raise ValidationDomainError(
            code="last_admin_protected",
            message="Não é possível desativar ou rebaixar o último administrador ativo.",
        )


class _CreateAgentOperation(BaseService):
    def _run(
        self,
        *,
        email: str,
        username: str,
        password: str,
        role: str = UserRole.AGENT,
        display_name: str = "",
        first_name: str = "",
        last_name: str = "",
        signature: str = "",
        is_active: bool = True,
    ):
        normalized_email = (email or "").strip().lower()
        normalized_username = (username or "").strip()

        if not normalized_email:
            raise ValidationDomainError(
                code="email_required",
                message="O e-mail é obrigatório.",
                details={"email": ["Este campo é obrigatório."]},
            )
        if not normalized_username:
            raise ValidationDomainError(
                code="username_required",
                message="O nome de usuário é obrigatório.",
                details={"username": ["Este campo é obrigatório."]},
            )
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise ValidationDomainError(
                code="email_already_exists",
                message="Já existe um usuário com este e-mail.",
                details={"email": ["Este e-mail já está em uso."]},
            )
        if User.objects.filter(username__iexact=normalized_username).exists():
            raise ValidationDomainError(
                code="username_already_exists",
                message="Já existe um usuário com este username.",
                details={"username": ["Este username já está em uso."]},
            )
        if role not in UserRole.values:
            raise ValidationDomainError(
                code="invalid_role",
                message="Papel de usuário inválido.",
                details={"role": ["Papel deve ser ADMIN ou AGENT."]},
            )

        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise ValidationDomainError(
                code="invalid_password",
                message="A senha não atende aos requisitos de segurança.",
                details={"password": list(exc.messages)},
            ) from exc

        return User.objects.create_user(
            email=normalized_email,
            username=normalized_username,
            password=password,
            role=role,
            display_name=display_name,
            first_name=first_name,
            last_name=last_name,
            signature=signature,
            is_active=is_active,
        )


class _UpdateAgentOperation(BaseService):
    def _run(self, *, agent_id: int, **fields):
        user = User.objects.select_for_update().filter(pk=agent_id).first()
        if user is None:
            raise NotFoundDomainError(
                code="agent_not_found",
                message="Atendente não encontrado.",
            )

        new_role = fields.get("role", user.role)
        new_is_active = fields.get("is_active", user.is_active)

        if user.role == UserRole.ADMIN and user.is_active:
            if new_role != UserRole.ADMIN or not new_is_active:
                _ensure_not_last_active_admin(user)

        if "email" in fields:
            normalized_email = (fields["email"] or "").strip().lower()
            if not normalized_email:
                raise ValidationDomainError(
                    code="email_required",
                    message="O e-mail é obrigatório.",
                    details={"email": ["Este campo é obrigatório."]},
                )
            if (
                User.objects.filter(email__iexact=normalized_email)
                .exclude(pk=user.pk)
                .exists()
            ):
                raise ValidationDomainError(
                    code="email_already_exists",
                    message="Já existe um usuário com este e-mail.",
                    details={"email": ["Este e-mail já está em uso."]},
                )
            user.email = normalized_email

        if "username" in fields:
            normalized_username = (fields["username"] or "").strip()
            if not normalized_username:
                raise ValidationDomainError(
                    code="username_required",
                    message="O username é obrigatório.",
                    details={"username": ["Este campo é obrigatório."]},
                )
            if (
                User.objects.filter(username__iexact=normalized_username)
                .exclude(pk=user.pk)
                .exists()
            ):
                raise ValidationDomainError(
                    code="username_already_exists",
                    message="Já existe um usuário com este username.",
                    details={"username": ["Este username já está em uso."]},
                )
            user.username = normalized_username

        for attr in ("role", "display_name", "first_name", "last_name", "signature", "is_active"):
            if attr in fields:
                setattr(user, attr, fields[attr])

        if "password" in fields and fields["password"]:
            try:
                validate_password(fields["password"], user=user)
            except DjangoValidationError as exc:
                raise ValidationDomainError(
                    code="invalid_password",
                    message="A senha não atende aos requisitos de segurança.",
                    details={"password": list(exc.messages)},
                ) from exc
            user.set_password(fields["password"])

        user.save()

        if not user.is_active:
            _revoke_user_outstanding_tokens(user.id)
            self.register_post_commit(
                lambda: SessionActivityService().revoke_all_user_sessions(user.id)
            )
        return user


class _ActivateAgentOperation(BaseService):
    def _run(self, *, agent_id: int):
        user = User.objects.select_for_update().filter(pk=agent_id).first()
        if user is None:
            raise NotFoundDomainError(
                code="agent_not_found",
                message="Atendente não encontrado.",
            )
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active", "updated_at"])
        return user


class _DeactivateAgentOperation(BaseService):
    def _run(self, *, agent_id: int):
        user = User.objects.select_for_update().filter(pk=agent_id).first()
        if user is None:
            raise NotFoundDomainError(
                code="agent_not_found",
                message="Atendente não encontrado.",
            )
        if user.role == UserRole.ADMIN and user.is_active:
            _ensure_not_last_active_admin(user)

        if user.is_active:
            user.is_active = False
            user.save(update_fields=["is_active", "updated_at"])

        _revoke_user_outstanding_tokens(user.id)
        self.register_post_commit(
            lambda: SessionActivityService().revoke_all_user_sessions(user.id)
        )
        return user


class AgentManagementService:
    """Service for administrative CRUD and activation lifecycle of agents."""

    def create_agent(self, **kwargs):
        return _CreateAgentOperation().execute(**kwargs)

    def update_agent(self, *, agent_id: int, **fields):
        return _UpdateAgentOperation().execute(agent_id=agent_id, **fields)

    def activate_agent(self, *, agent_id: int):
        return _ActivateAgentOperation().execute(agent_id=agent_id)

    def deactivate_agent(self, *, agent_id: int):
        return _DeactivateAgentOperation().execute(agent_id=agent_id)
