from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from apps.accounts.services.session_service import SessionActivityService
from apps.core.exceptions import AuthenticationDomainError


class SessionAwareJWTAuthentication(JWTAuthentication):
    """JWT authentication that enforces sliding Redis inactivity TTL per session id (sid)."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None

        user, validated_token = result
        if not user.is_active:
            raise AuthenticationFailed({"code": "user_inactive", "detail": "Usuário inativo."})

        sid = validated_token.get("sid")
        try:
            SessionActivityService().touch_session(user.id, sid)
        except AuthenticationDomainError as exc:
            raise AuthenticationFailed({"code": exc.code, "detail": exc.message}) from exc

        return user, validated_token
