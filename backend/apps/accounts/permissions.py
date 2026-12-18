from rest_framework.permissions import BasePermission

from apps.accounts.models import UserRole


class IsAdminUserRole(BasePermission):
    """Allow access only to active users with ADMIN role."""

    message = "Acesso restrito a administradores."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) == UserRole.ADMIN
        )


class IsAgentOrAdmin(BasePermission):
    """Allow access to active users with ADMIN or AGENT role."""

    message = "Acesso restrito a usuários autenticados da operação."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and getattr(user, "role", None) in (UserRole.ADMIN, UserRole.AGENT)
        )


class IsSelfOrAdmin(BasePermission):
    """Allow access to the resource owner or an ADMIN user."""

    message = "Permissão insuficiente para acessar este recurso."

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        return bool(user and user.is_authenticated and user.is_active)

    def has_object_permission(self, request, view, obj) -> bool:
        user = getattr(request, "user", None)
        if not (user and user.is_authenticated and user.is_active):
            return False
        if getattr(user, "role", None) == UserRole.ADMIN:
            return True
        if obj == user:
            return True
        return getattr(obj, "user_id", None) == user.id
