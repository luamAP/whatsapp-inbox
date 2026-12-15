import pytest
from django.contrib.auth import get_user_model
from django.db import models

from apps.core.exceptions import (
    DomainError,
    PermissionDeniedError,
    ValidationDomainError,
)
from apps.core.models import TimeStampedModel
from apps.core.services import BaseService

User = get_user_model()


def test_timestamped_model_is_abstract_with_expected_fields():
    """TimeStampedModel must be abstract and define created_at and updated_at."""
    assert TimeStampedModel._meta.abstract is True
    field_names = {f.name for f in TimeStampedModel._meta.get_fields()}
    assert {"created_at", "updated_at"}.issubset(field_names)
    created_field = TimeStampedModel._meta.get_field("created_at")
    updated_field = TimeStampedModel._meta.get_field("updated_at")
    assert isinstance(created_field, models.DateTimeField)
    assert isinstance(updated_field, models.DateTimeField)


def test_domain_exceptions_hierarchy_and_attributes():
    """DomainError hierarchy preserves code, message, and details."""
    assert issubclass(DomainError, Exception)
    assert issubclass(ValidationDomainError, DomainError)
    assert issubclass(PermissionDeniedError, DomainError)

    err = ValidationDomainError(
        code="invalid_payload",
        message="Campo obrigatório ausente.",
        details={"field": "name"},
    )
    assert err.code == "invalid_payload"
    assert err.message == "Campo obrigatório ausente."
    assert err.details == {"field": "name"}
    assert str(err) == "Campo obrigatório ausente."

    perm_err = PermissionDeniedError(code="forbidden", message="Sem permissão.")
    assert perm_err.code == "forbidden"
    assert perm_err.message == "Sem permissão."
    assert perm_err.details == {}


@pytest.mark.django_db(transaction=True)
def test_base_service_commits_and_runs_post_commit_after_commit():
    """BaseService commits DB changes and fires on_commit callbacks only after commit."""
    events: list[str] = []

    class CreateUserService(BaseService):
        def _run(self, username: str) -> User:
            user = User.objects.create_user(username=username, password="test-password")
            self.register_post_commit(lambda: events.append(f"committed:{user.username}"))
            # Callback must not run before transaction commits
            assert events == []
            return user

    created = CreateUserService().execute("service_ok_user")
    assert created.username == "service_ok_user"
    assert User.objects.filter(username="service_ok_user").exists()
    assert events == ["committed:service_ok_user"]


@pytest.mark.django_db(transaction=True)
def test_base_service_rolls_back_and_skips_post_commit_on_exception():
    """BaseService rolls back DB changes and does NOT fire on_commit when _run fails."""
    events: list[str] = []

    class FailingUserService(BaseService):
        def _run(self, username: str) -> None:
            User.objects.create_user(username=username, password="test-password")
            self.register_post_commit(lambda: events.append("should_not_run"))
            raise ValidationDomainError(code="forced_error", message="Rollback test")

    with pytest.raises(ValidationDomainError) as exc_info:
        FailingUserService().execute("service_fail_user")

    assert exc_info.value.code == "forced_error"
    assert User.objects.count() == 0
    assert events == []
