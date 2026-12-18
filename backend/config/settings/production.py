import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401, F403
from .base import ALLOWED_HOSTS, SECRET_KEY

DEBUG = False
ENABLE_API_DOCS = os.environ.get("ENABLE_API_DOCS", "false").lower() == "true"

if not SECRET_KEY or SECRET_KEY == "change-me-in-local-env":
    raise ImproperlyConfigured("SECRET_KEY must be set to a secure value in production.")

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS must not be empty in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
