import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import UserRole

User = get_user_model()


class Command(BaseCommand):
    help = "Cria ou atualiza de forma idempotente o administrador inicial sem senha hardcoded."

    def add_arguments(self, parser) -> None:
        parser.add_argument("--email", type=str, default=None)
        parser.add_argument("--username", type=str, default=None)
        parser.add_argument("--password", type=str, default=None)
        parser.add_argument("--display-name", type=str, default=None)
        parser.add_argument("--reset-password", action="store_true", default=False)

    def handle(self, *args, **options) -> None:
        email = (options["email"] or os.environ.get("INITIAL_ADMIN_EMAIL") or "").strip().lower()
        username = (options["username"] or os.environ.get("INITIAL_ADMIN_USERNAME") or "").strip()
        password = options["password"] or os.environ.get("INITIAL_ADMIN_PASSWORD") or ""
        display_name = (
            options["display_name"]
            if options["display_name"] is not None
            else os.environ.get("INITIAL_ADMIN_DISPLAY_NAME", "")
        ).strip()
        reset_password = bool(options["reset_password"])

        if not email:
            raise CommandError("Informe --email ou INITIAL_ADMIN_EMAIL.")
        if not username:
            raise CommandError("Informe --username ou INITIAL_ADMIN_USERNAME.")

        existing = User.objects.filter(email__iexact=email).first()
        if existing is None:
            existing = User.objects.filter(username__iexact=username).first()

        if existing is not None:
            existing.email = email
            existing.username = username
            existing.role = UserRole.ADMIN
            existing.is_staff = True
            existing.is_superuser = True
            existing.is_active = True
            if display_name:
                existing.display_name = display_name
            if reset_password:
                if not password:
                    raise CommandError("Informe --password ou INITIAL_ADMIN_PASSWORD para --reset-password.")
                existing.set_password(password)
            existing.save()
            self.stdout.write(
                self.style.SUCCESS(f"Administrador inicial atualizado (id={existing.id}, username={existing.username}).")
            )
            return

        if not password:
            raise CommandError("Informe --password ou INITIAL_ADMIN_PASSWORD para criar o administrador inicial.")

        admin_user = User.objects.create_superuser(
            email=email,
            username=username,
            password=password,
            display_name=display_name,
        )
        self.stdout.write(
            self.style.SUCCESS(f"Administrador inicial criado (id={admin_user.id}, username={admin_user.username}).")
        )
