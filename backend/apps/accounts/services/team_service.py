from django.contrib.auth import get_user_model

from apps.accounts.models import Team, TeamMembership
from apps.core.exceptions import NotFoundDomainError, ValidationDomainError
from apps.core.services import BaseService

User = get_user_model()


class _CreateTeamOperation(BaseService):
    def _run(self, *, name: str, description: str = "", is_active: bool = True) -> Team:
        normalized_name = (name or "").strip()
        if not normalized_name:
            raise ValidationDomainError(
                code="team_name_required",
                message="O nome da equipe é obrigatório.",
                details={"name": ["Este campo é obrigatório."]},
            )
        if Team.objects.filter(name__iexact=normalized_name).exists():
            raise ValidationDomainError(
                code="team_name_already_exists",
                message="Já existe uma equipe com este nome.",
                details={"name": ["Nome de equipe já utilizado."]},
            )
        return Team.objects.create(
            name=normalized_name,
            description=description,
            is_active=is_active,
        )


class _UpdateTeamOperation(BaseService):
    def _run(self, *, team_id: int, **fields) -> Team:
        team = Team.objects.select_for_update().filter(pk=team_id).first()
        if team is None:
            raise NotFoundDomainError(code="team_not_found", message="Equipe não encontrada.")

        if "name" in fields:
            normalized_name = (fields["name"] or "").strip()
            if not normalized_name:
                raise ValidationDomainError(
                    code="team_name_required",
                    message="O nome da equipe é obrigatório.",
                    details={"name": ["Este campo é obrigatório."]},
                )
            if Team.objects.filter(name__iexact=normalized_name).exclude(pk=team.pk).exists():
                raise ValidationDomainError(
                    code="team_name_already_exists",
                    message="Já existe uma equipe com este nome.",
                    details={"name": ["Nome de equipe já utilizado."]},
                )
            team.name = normalized_name

        if "description" in fields:
            team.description = fields["description"]
        if "is_active" in fields:
            team.is_active = fields["is_active"]

        team.save()
        return team


class _DeleteTeamOperation(BaseService):
    def _run(self, *, team_id: int) -> None:
        team = Team.objects.select_for_update().filter(pk=team_id).first()
        if team is None:
            raise NotFoundDomainError(code="team_not_found", message="Equipe não encontrada.")
        team.delete()


class _AddTeamMemberOperation(BaseService):
    def _run(self, *, team_id: int, user_id: int) -> TeamMembership:
        team = Team.objects.filter(pk=team_id).first()
        if team is None:
            raise NotFoundDomainError(code="team_not_found", message="Equipe não encontrada.")
        user = User.objects.filter(pk=user_id).first()
        if user is None:
            raise NotFoundDomainError(code="user_not_found", message="Usuário não encontrado.")

        membership, _ = TeamMembership.objects.get_or_create(team=team, user=user)
        return membership


class _RemoveTeamMemberOperation(BaseService):
    def _run(self, *, team_id: int, user_id: int) -> None:
        team = Team.objects.filter(pk=team_id).first()
        if team is None:
            raise NotFoundDomainError(code="team_not_found", message="Equipe não encontrada.")
        deleted, _ = TeamMembership.objects.filter(team=team, user_id=user_id).delete()
        if deleted == 0:
            raise NotFoundDomainError(
                code="membership_not_found",
                message="Vínculo do usuário na equipe não encontrado.",
            )


class TeamManagementService:
    """Service for team CRUD and membership management."""

    def create_team(self, *, name: str, description: str = "", is_active: bool = True) -> Team:
        return _CreateTeamOperation().execute(
            name=name,
            description=description,
            is_active=is_active,
        )

    def update_team(self, *, team_id: int, **fields) -> Team:
        return _UpdateTeamOperation().execute(team_id=team_id, **fields)

    def delete_team(self, *, team_id: int) -> None:
        _DeleteTeamOperation().execute(team_id=team_id)

    def add_member(self, *, team_id: int, user_id: int) -> TeamMembership:
        return _AddTeamMemberOperation().execute(team_id=team_id, user_id=user_id)

    def remove_member(self, *, team_id: int, user_id: int) -> None:
        _RemoveTeamMemberOperation().execute(team_id=team_id, user_id=user_id)
