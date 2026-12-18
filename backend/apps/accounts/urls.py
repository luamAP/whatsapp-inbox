from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.accounts.views import (
    AgentViewSet,
    AuthSecuritySettingsView,
    AuthViewSet,
    ProfileAvailabilityView,
    ProfileChangePasswordView,
    ProfileView,
    TeamViewSet,
)

router = DefaultRouter()
router.register("auth", AuthViewSet, basename="auth")
router.register("agents", AgentViewSet, basename="agents")
router.register("teams", TeamViewSet, basename="teams")

urlpatterns = [
    path("auth/settings/", AuthSecuritySettingsView.as_view(), name="auth-settings"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path(
        "profile/availability/",
        ProfileAvailabilityView.as_view(),
        name="profile-availability",
    ),
    path(
        "profile/change-password/",
        ProfileChangePasswordView.as_view(),
        name="profile-change-password",
    ),
    path("", include(router.urls)),
]
