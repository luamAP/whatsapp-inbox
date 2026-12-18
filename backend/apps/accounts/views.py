from django.contrib.auth import get_user_model
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Team, UserRole
from apps.accounts.permissions import IsAdminUserRole, IsAgentOrAdmin
from apps.accounts.serializers import (
    AgentCreateSerializer,
    AgentUpdateSerializer,
    AuthSecuritySettingsSerializer,
    AvailabilityUpdateSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PasswordResetVerifySerializer,
    ProfileUpdateSerializer,
    RefreshTokenSerializer,
    TeamMemberAddSerializer,
    TeamMemberSummarySerializer,
    TeamSerializer,
    TeamWriteSerializer,
    UserPublicSerializer,
)
from apps.accounts.services import (
    AgentManagementService,
    AuthService,
    AvailabilityService,
    PasswordResetService,
    ProfileService,
    SecuritySettingsService,
    TeamManagementService,
)

User = get_user_model()


class AuthViewSet(viewsets.ViewSet):
    """Authentication endpoints: login, refresh, logout and password reset."""

    def get_permissions(self):
        if self.action == "logout":
            return [IsAuthenticated()]
        return [AllowAny()]

    @action(detail=False, methods=["post"], url_path="login")
    def login(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = AuthService().login(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        return Response(
            {
                "access": result["access"],
                "refresh": result["refresh"],
                "user": UserPublicSerializer(result["user"]).data,
                "session_policy": result["session_policy"],
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="refresh")
    def refresh(self, request):
        serializer = RefreshTokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = AuthService().refresh_tokens(
            refresh_token=serializer.validated_data["refresh"]
        )
        return Response(tokens, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="logout")
    def logout(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sid = request.auth.get("sid") if request.auth is not None else None
        AuthService().logout(
            refresh_token=serializer.validated_data.get("refresh") or None,
            user_id=request.user.id,
            sid=sid,
        )
        return Response({"detail": "Sessão encerrada com sucesso."}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="password-reset")
    def password_reset(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordResetService().request_reset(email=serializer.validated_data["email"])
        return Response(
            {
                "detail": (
                    "Se o e-mail estiver cadastrado e ativo, "
                    "enviaremos um código de verificação."
                )
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="password-reset/verify")
    def password_reset_verify(self, request):
        serializer = PasswordResetVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = PasswordResetService().verify_code(
            email=serializer.validated_data["email"],
            code=serializer.validated_data["code"],
        )
        return Response(result, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="password-reset/confirm")
    def password_reset_confirm(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PasswordResetService().confirm_reset(
            email=serializer.validated_data["email"],
            code=serializer.validated_data["code"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response(
            {"detail": "Senha redefinida com sucesso."},
            status=status.HTTP_200_OK,
        )


class AuthSecuritySettingsView(APIView):
    """Admin-only view for reading and updating session security policies."""

    permission_classes = [IsAdminUserRole]

    def get(self, request):
        settings_obj = SecuritySettingsService().get_settings()
        return Response(
            AuthSecuritySettingsSerializer(settings_obj).data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request):
        serializer = AuthSecuritySettingsSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        settings_obj = SecuritySettingsService().update_settings(**serializer.validated_data)
        return Response(
            AuthSecuritySettingsSerializer(settings_obj).data,
            status=status.HTTP_200_OK,
        )


class ProfileView(APIView):
    """Self-service profile read/update for authenticated agents and admins."""

    permission_classes = [IsAgentOrAdmin]

    def get(self, request):
        return Response(UserPublicSerializer(request.user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = ProfileService().update_profile(
            user=request.user,
            **serializer.validated_data,
        )
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)


class ProfileAvailabilityView(APIView):
    """Self-service availability update endpoint."""

    permission_classes = [IsAgentOrAdmin]

    def patch(self, request):
        serializer = AvailabilityUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AvailabilityService().update_availability(
            user=request.user,
            availability=serializer.validated_data["availability"],
        )
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)


class ProfileChangePasswordView(APIView):
    """Self-service password change endpoint revoking previous sessions."""

    permission_classes = [IsAgentOrAdmin]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ProfileService().change_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        return Response(
            {"detail": "Senha alterada com sucesso. Faça login novamente."},
            status=status.HTTP_200_OK,
        )


class AgentViewSet(viewsets.ModelViewSet):
    """Strict admin-only CRUD and activation lifecycle for agents."""

    permission_classes = [IsAdminUserRole]
    queryset = User.objects.all().order_by("id")
    serializer_class = UserPublicSerializer

    def create(self, request, *args, **kwargs):
        serializer = AgentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AgentManagementService().create_agent(**serializer.validated_data)
        return Response(UserPublicSerializer(user).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        serializer = AgentUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = AgentManagementService().update_agent(
            agent_id=int(kwargs["pk"]),
            **serializer.validated_data,
        )
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)

    def partial_update(self, request, *args, **kwargs):
        serializer = AgentUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = AgentManagementService().update_agent(
            agent_id=int(kwargs["pk"]),
            **serializer.validated_data,
        )
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        user = AgentManagementService().deactivate_agent(agent_id=int(kwargs["pk"]))
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        user = AgentManagementService().activate_agent(agent_id=int(pk))
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="deactivate")
    def deactivate(self, request, pk=None):
        user = AgentManagementService().deactivate_agent(agent_id=int(pk))
        return Response(UserPublicSerializer(user).data, status=status.HTTP_200_OK)


class TeamViewSet(viewsets.ModelViewSet):
    """Teams CRUD for ADMIN and read-only own-membership listing for AGENT."""

    serializer_class = TeamSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsAgentOrAdmin()]
        return [IsAdminUserRole()]

    def get_queryset(self):
        base_qs = Team.objects.prefetch_related("memberships__user").order_by("name")
        user = getattr(self.request, "user", None)
        if getattr(self, "swagger_fake_view", False) or not getattr(
            user, "is_authenticated", False
        ):
            return base_qs.none()
        if getattr(user, "role", None) == UserRole.ADMIN:
            return base_qs
        return base_qs.filter(memberships__user=user).distinct()

    def create(self, request, *args, **kwargs):
        serializer = TeamWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        team = TeamManagementService().create_team(
            name=serializer.validated_data.get("name", ""),
            description=serializer.validated_data.get("description", ""),
            is_active=serializer.validated_data.get("is_active", True),
        )
        return Response(TeamSerializer(team).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        serializer = TeamWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        team = TeamManagementService().update_team(
            team_id=int(kwargs["pk"]),
            **serializer.validated_data,
        )
        return Response(TeamSerializer(team).data, status=status.HTTP_200_OK)

    def partial_update(self, request, *args, **kwargs):
        serializer = TeamWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        team = TeamManagementService().update_team(
            team_id=int(kwargs["pk"]),
            **serializer.validated_data,
        )
        return Response(TeamSerializer(team).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        TeamManagementService().delete_team(team_id=int(kwargs["pk"]))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="members")
    def add_member(self, request, pk=None):
        serializer = TeamMemberAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = TeamManagementService().add_member(
            team_id=int(pk),
            user_id=serializer.validated_data["user_id"],
        )
        return Response(
            TeamMemberSummarySerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["delete"], url_path=r"members/(?P<user_id>[0-9]+)")
    def remove_member(self, request, pk=None, user_id=None):
        TeamManagementService().remove_member(
            team_id=int(pk),
            user_id=int(user_id),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
