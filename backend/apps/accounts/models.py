from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Minimal custom user model frozen before the first project migration (D-03)."""

    class Meta:
        db_table = "accounts_user"
