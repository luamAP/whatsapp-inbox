import redis
from django.conf import settings
from django.db import connections
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Public health check endpoint verifying PostgreSQL and Redis connectivity."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def _check_database(self) -> bool:
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return True
        except Exception:
            return False

    def _check_redis(self) -> bool:
        try:
            client = redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            return bool(client.ping())
        except Exception:
            return False

    def get(self, request, *args, **kwargs) -> Response:
        db_ok = self._check_database()
        redis_ok = self._check_redis()

        services = {
            "database": "ok" if db_ok else "error",
            "redis": "ok" if redis_ok else "error",
        }
        all_ok = db_ok and redis_ok

        return Response(
            {
                "status": "ok" if all_ok else "degraded",
                "services": services,
            },
            status=status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
