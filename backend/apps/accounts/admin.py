from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import (
    AuthSecuritySettings,
    PasswordResetCode,
    Team,
    TeamMembership,
    User,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("id",)
    list_display = ("id", "username", "email", "role", "availability", "is_active", "is_staff")
    list_filter = ("role", "availability", "is_active", "is_staff")
    search_fields = ("username", "email", "display_name")
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Perfil Operacional",
            {
                "fields": (
                    "role",
                    "display_name",
                    "availability",
                    "signature",
                    "ui_settings",
                )
            },
        ),
    )


@admin.register(AuthSecuritySettings)
class AuthSecuritySettingsAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "expire_session_on_tab_close",
        "session_inactivity_timeout_minutes",
        "updated_at",
    )


@admin.register(PasswordResetCode)
class PasswordResetCodeAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "expires_at", "attempts", "max_attempts", "used_at", "invalidated_at")
    list_filter = ("used_at", "invalidated_at")
    search_fields = ("user__email", "user__username")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("id", "team", "user", "created_at")
    search_fields = ("team__name", "user__username", "user__email")
