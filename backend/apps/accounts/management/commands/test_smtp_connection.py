import smtplib

from django.conf import settings
from django.core.mail import get_connection, send_mail
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Valida manualmente a conectividade ou envio via SMTP configurado no ambiente."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--to",
            type=str,
            default=None,
            help="E-mail de destino para teste de envio.",
        )
        parser.add_argument(
            "--check-only",
            action="store_true",
            default=False,
            help="Apenas abre e fecha a conexão SMTP sem enviar e-mail.",
        )
        parser.add_argument(
            "--allow-unauthenticated",
            action="store_true",
            default=False,
            help="Permite testar conexão SMTP sem EMAIL_HOST_USER/EMAIL_HOST_PASSWORD.",
        )

    def handle(self, *args, **options) -> None:
        recipient = (options.get("to") or "").strip()
        check_only = bool(options.get("check_only"))
        allow_unauthenticated = bool(options.get("allow_unauthenticated"))

        if not check_only and not recipient:
            raise CommandError("Informe --check-only ou --to <email>.")

        email_backend = getattr(settings, "EMAIL_BACKEND", "")
        is_smtp_backend = email_backend.endswith("smtp.EmailBackend")
        host = getattr(settings, "EMAIL_HOST", "")
        port = getattr(settings, "EMAIL_PORT", "")
        use_tls = bool(getattr(settings, "EMAIL_USE_TLS", False))
        use_ssl = bool(getattr(settings, "EMAIL_USE_SSL", False))
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "")
        host_user = getattr(settings, "EMAIL_HOST_USER", "") or ""
        host_password = getattr(settings, "EMAIL_HOST_PASSWORD", "") or ""
        auth_configured = bool(host_user and host_password)

        self.stdout.write(
            f"Configuração SMTP: host={host}, port={port}, tls={use_tls}, "
            f"ssl={use_ssl}, from={from_email}, auth_configured={auth_configured}"
        )

        if is_smtp_backend and not auth_configured and not allow_unauthenticated:
            raise CommandError(
                "Credenciais SMTP ausentes (EMAIL_HOST_USER / EMAIL_HOST_PASSWORD). "
                "Preencha o .env e recrie os containers "
                "(docker compose up -d backend celery_worker) "
                "ou passe --allow-unauthenticated."
            )

        connection = get_connection()
        if check_only:
            try:
                connection.open()
            except smtplib.SMTPAuthenticationError as exc:
                raise CommandError(
                    "Falha de autenticação SMTP. Verifique EMAIL_HOST_USER e "
                    "EMAIL_HOST_PASSWORD no .env e recrie os containers."
                ) from exc
            except (smtplib.SMTPException, OSError) as exc:
                raise CommandError(
                    f"Falha ao conectar no servidor SMTP ({host}:{port}): "
                    f"{exc.__class__.__name__}."
                ) from exc
            finally:
                try:
                    connection.close()
                except Exception:
                    pass

            if is_smtp_backend and not auth_configured:
                self.stdout.write(
                    self.style.WARNING(
                        f"Conexão SMTP validada em {host}:{port} SEM autenticação "
                        "(auth_configured=False)."
                    )
                )
            else:
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Conexão SMTP validada em {host}:{port} "
                        f"(auth_configured={auth_configured})."
                    )
                )
            return

        try:
            sent_count = send_mail(
                subject="Teste de conectividade SMTP — WhatsApp Inbox",
                message="Este é um e-mail de validação manual de SMTP do sistema WhatsApp Inbox.",
                from_email=from_email,
                recipient_list=[recipient],
                connection=connection,
                fail_silently=False,
            )
        except smtplib.SMTPAuthenticationError as exc:
            raise CommandError(
                "Falha de autenticação SMTP ao enviar e-mail. "
                "Verifique EMAIL_HOST_USER e EMAIL_HOST_PASSWORD no .env."
            ) from exc
        except smtplib.SMTPSenderRefused as exc:
            raise CommandError(
                f"Remetente recusado pelo servidor SMTP ({from_email}). "
                "Verifique DEFAULT_FROM_EMAIL e permissões da conta."
            ) from exc
        except smtplib.SMTPRecipientsRefused as exc:
            raise CommandError(
                f"Destinatário recusado pelo servidor SMTP ({recipient}). "
                "Verifique o endereço de destino e políticas de relay."
            ) from exc
        except (smtplib.SMTPException, OSError) as exc:
            raise CommandError(
                f"Erro SMTP ao enviar e-mail de teste ({host}:{port}): "
                f"{exc.__class__.__name__}."
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"E-mail de teste enviado para {recipient} "
                f"(sent={sent_count}, auth_configured={auth_configured})."
            )
        )
