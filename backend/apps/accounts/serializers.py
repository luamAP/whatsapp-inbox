from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import (
    AuthSecuritySettings,
    Team,
    TeamMembership,
    UserAvailability,
    UserRole,
)

User = get_user_model()


class UserSummarySerializer(serializers.ModelSerializer):
    """Public user representation exposed in auth, profile and team memberships."""

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "role",
            "display_name",
            "first_name",
            "last_name",
            "availability",
            "signature",
            "ui_settings",
            "is_active",
            "created_at" if hasattr(User, "created_at") else "date_joined",
            "updated_at",
        ]
        read_only_fields = fields


class UserPublicSerializer(serializers.ModelSerializer):
    """Standardized user payload for auth, profile and agent endpoints."""

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "role",
            "display_name",
            "first_name",
            "last_name",
            "availability",
            "signature",
            "ui_settings",
            "is_active",
            "date_joined",
            "updated_at",
        ]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class RefreshTokenSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=False, allow_blank=True)


class AuthSecuritySettingsSerializer(serializers.ModelSerializer):
    session_inactivity_timeout_minutes = serializers.IntegerField(min_value=5, required=False)

    class Meta:
        model = AuthSecuritySettings
        fields = [
            "expire_session_on_tab_close",
            "session_inactivity_timeout_minutes",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=4, max_length=16)


class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(min_length=4, max_length=16)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)


class ProfileUpdateSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    signature = serializers.CharField(required=False, allow_blank=True)
    ui_settings = serializers.JSONField(required=False)
    availability = serializers.ChoiceField(choices=UserAvailability.choices, required=False)


class AvailabilityUpdateSerializer(serializers.Serializer):
    availability = serializers.ChoiceField(choices=UserAvailability.choices)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)


class AgentCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.ChoiceField(choices=UserRole.choices, default=UserRole.AGENT)
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    signature = serializers.CharField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)


class AgentUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False)
    username = serializers.CharField(max_length=150, required=False)
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        trim_whitespace=False,
    )
    role = serializers.ChoiceField(choices=UserRole.choices, required=False)
    display_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    signature = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class TeamMemberSummarySerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user.id", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    role = serializers.CharField(source="user.role", read_only=True)
    display_name = serializers.CharField(source="user.display_name", read_only=True)
    availability = serializers.CharField(source="user.availability", read_only=True)

    class Meta:
        model = TeamMembership
        fields = ["id", "username", "email", "role", "display_name", "availability", "created_at"]
        read_only_fields = fields


class TeamSerializer(serializers.ModelSerializer):
    members = TeamMemberSummarySerializer(source="memberships", many=True, read_only=True)

    class Meta:
        model = Team
        fields = ["id", "name", "description", "is_active", "members", "created_at", "updated_at"]
        read_only_fields = ["id", "members", "created_at", "updated_at"]


class TeamWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)


class TeamMemberAddSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(min_value=1)
