from uuid import uuid4

import redis
from django.conf import settings

from apps.accounts.models import AuthSecuritySettings
from apps.core.exceptions import AuthenticationDomainError, ValidationDomainError
from apps.core.services import BaseService


class _UpdateSecuritySettingsOperation(BaseService):
    """Atomic update operation for AuthSecuritySettings singleton."""

    def _run(
        self,
        *,
        expire_session_on_tab_close: bool | None = None,
        session_inactivity_timeout_minutes: int | None = None,
    ) -> AuthSecuritySettings:
        settings_obj, _ = AuthSecuritySettings.objects.select_for_update().get_or_create(
            singleton_key=1,
            defaults={
                "expire_session_on_tab_close": settings.EXPIRE_SESSION_ON_TAB_CLOSE,
                "session_inactivity_timeout_minutes": max(
                    5, int(settings.SESSION_INACTIVITY_TIMEOUT_MINUTES)
                ),
            },
        )
        if expire_session_on_tab_close is not None:
            settings_obj.expire_session_on_tab_close = bool(expire_session_on_tab_close)
        if session_inactivity_timeout_minutes is not None:
            timeout = int(session_inactivity_timeout_minutes)
            if timeout < 5:
                raise ValidationDomainError(
                    code="invalid_inactivity_timeout",
                    message="O tempo de inatividade deve ser de no mínimo 5 minutos.",
                    details={"session_inactivity_timeout_minutes": ["Valor mínimo é 5 minutos."]},
                )
            settings_obj.session_inactivity_timeout_minutes = timeout
        settings_obj.save()
        return settings_obj


class SecuritySettingsService:
    """Service for reading and updating global authentication security settings."""

    def get_settings(self) -> AuthSecuritySettings:
        settings_obj, _ = AuthSecuritySettings.objects.get_or_create(
            singleton_key=1,
            defaults={
                "expire_session_on_tab_close": settings.EXPIRE_SESSION_ON_TAB_CLOSE,
                "session_inactivity_timeout_minutes": max(
                    5, int(settings.SESSION_INACTIVITY_TIMEOUT_MINUTES)
                ),
            },
        )
        return settings_obj

    def update_settings(
        self,
        *,
        expire_session_on_tab_close: bool | None = None,
        session_inactivity_timeout_minutes: int | None = None,
    ) -> AuthSecuritySettings:
        return _UpdateSecuritySettingsOperation().execute(
            expire_session_on_tab_close=expire_session_on_tab_close,
            session_inactivity_timeout_minutes=session_inactivity_timeout_minutes,
        )


class SessionActivityService:
    """Tracks sliding-window session inactivity in Redis by session id (sid)."""

    ACTIVE_KEY_PREFIX = "auth:session:active:"
    USER_SESSIONS_PREFIX = "auth:user:sessions:"

    def __init__(self, redis_client: redis.Redis | None = None) -> None:
        self._client = redis_client

    def _get_client(self) -> redis.Redis:
        if self._client is None:
            self._client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        return self._client

    def _active_key(self, sid: str) -> str:
        return f"{self.ACTIVE_KEY_PREFIX}{sid}"

    def _user_sessions_key(self, user_id: int) -> str:
        return f"{self.USER_SESSIONS_PREFIX}{user_id}"

    def _get_timeout_seconds(self) -> int:
        timeout_minutes = SecuritySettingsService().get_settings().session_inactivity_timeout_minutes
        return max(5, int(timeout_minutes)) * 60

    def create_session(self, user_id: int) -> str:
        sid = uuid4().hex
        timeout_seconds = self._get_timeout_seconds()
        client = self._get_client()
        client.set(self._active_key(sid), str(user_id), ex=timeout_seconds)
        client.sadd(self._user_sessions_key(user_id), sid)
        return sid

    def touch_session(self, user_id: int, sid: str | None) -> None:
        if not sid:
            raise AuthenticationDomainError(
                code="session_inactivity_expired",
                message="Sessão encerrada por inatividade. Faça login novamente.",
            )
        client = self._get_client()
        active_key = self._active_key(sid)
        owner = client.get(active_key)
        if owner is None or str(owner) != str(user_id):
            raise AuthenticationDomainError(
                code="session_inactivity_expired",
                message="Sessão encerrada por inatividade. Faça login novamente.",
            )
        client.expire(active_key, self._get_timeout_seconds())

    def revoke_session(self, user_id: int | None, sid: str | None) -> None:
        if not sid:
            return
        client = self._get_client()
        client.delete(self._active_key(sid))
        if user_id is not None:
            client.srem(self._user_sessions_key(user_id), sid)

    def revoke_all_user_sessions(self, user_id: int) -> None:
        client = self._get_client()
        user_key = self._user_sessions_key(user_id)
        sids = list(client.smembers(user_key) or [])
        if sids:
            client.delete(*[self._active_key(sid) for sid in sids])
        client.delete(user_key)
