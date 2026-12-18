class DomainError(Exception):
    """Base exception for domain business rule errors."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class ValidationDomainError(DomainError):
    """Raised when domain validation fails."""


class PermissionDeniedError(DomainError):
    """Raised when an actor lacks permission for a domain action."""


class NotFoundDomainError(DomainError):
    """Raised when a requested domain entity does not exist."""


class AuthenticationDomainError(DomainError):
    """Raised when authentication or session validation fails."""
