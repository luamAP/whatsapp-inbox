from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.core.exceptions import (
    AuthenticationDomainError,
    DomainError,
    NotFoundDomainError,
    PermissionDeniedError,
    ValidationDomainError,
)


def domain_exception_handler(exc: Exception, context: dict) -> Response | None:
    """Translate domain exceptions into standardized JSON error envelopes."""
    if isinstance(exc, ValidationDomainError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if isinstance(exc, AuthenticationDomainError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    if isinstance(exc, PermissionDeniedError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(exc, NotFoundDomainError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=status.HTTP_404_NOT_FOUND,
        )
    if isinstance(exc, DomainError):
        return Response(
            {"code": exc.code, "message": exc.message, "details": exc.details},
            status=status.HTTP_400_BAD_REQUEST,
        )

    response = drf_exception_handler(exc, context)
    if response is not None and isinstance(exc, AuthenticationFailed):
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail:
            code = str(detail.get("code", "authentication_failed"))
            message = str(detail.get("detail") or detail.get("message") or "Falha de autenticação.")
            response.data = {
                "code": code,
                "message": message,
                "details": {},
            }
    return response
