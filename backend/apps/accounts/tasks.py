import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@shared_task(name="accounts.send_password_reset_code_email")
def send_password_reset_code_email_task(
    *,
    user_id: int,
    recipient_email: str,
    username: str,
    code: str,
    ttl_minutes: int,
) -> None:
    """Send password reset verification code via configured SMTP backend without logging OTP."""
    subject = "Código de recuperação de senha — WhatsApp Inbox"
    message = (
        f"Olá, {username}.\n\n"
        f"Use o código de verificação abaixo para redefinir sua senha:\n\n"
        f"{code}\n\n"
        f"Este código expira em {ttl_minutes} minutos.\n"
        f"Se você não solicitou esta alteração, ignore este e-mail."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[recipient_email],
        fail_silently=False,
    )
    logger.info("Password reset verification email dispatched for user_id=%s", user_id)
