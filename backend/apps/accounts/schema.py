from drf_spectacular.extensions import OpenApiAuthenticationExtension


class SessionAwareJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    """OpenAPI security scheme registration for SessionAwareJWTAuthentication."""

    target_class = "apps.accounts.authentication.SessionAwareJWTAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema) -> dict:
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }
