import os

from .base import *  # noqa: F401, F403
from .base import _split_csv_env

DEBUG = True
ENABLE_API_DOCS = os.environ.get("ENABLE_API_DOCS", "true").lower() == "true"
ALLOWED_HOSTS = _split_csv_env("ALLOWED_HOSTS", "localhost,127.0.0.1,backend")
