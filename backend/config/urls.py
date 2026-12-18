from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.permissions import AllowAny

from apps.accounts.permissions import IsAdminUserRole
from apps.core.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthCheckView.as_view(), name="health-check"),
    path("api/v1/", include("apps.accounts.urls")),
]

if getattr(settings, "ENABLE_API_DOCS", False):
    _docs_permissions = [AllowAny] if settings.DEBUG else [IsAdminUserRole]
    urlpatterns += [
        path(
            "api/schema/",
            SpectacularAPIView.as_view(permission_classes=_docs_permissions),
            name="api-schema",
        ),
        path(
            "api/docs/",
            SpectacularSwaggerView.as_view(
                url_name="api-schema",
                permission_classes=_docs_permissions,
            ),
            name="api-docs",
        ),
        path(
            "api/redoc/",
            SpectacularRedocView.as_view(
                url_name="api-schema",
                permission_classes=_docs_permissions,
            ),
            name="api-redoc",
        ),
    ]
