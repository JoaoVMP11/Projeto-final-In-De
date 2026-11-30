"""Settings usados pela suíte de testes (pytest)."""

import os
import tempfile

os.environ.setdefault("SECRET_KEY", "testes")
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "True"
os.environ["EMAIL_URL"] = "memorymail://"
os.environ["DATABASE_URL"] = "sqlite://:memory:"
os.environ["USE_S3"] = "False"

from .base import *  # noqa: E402,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MEDIA_ROOT = tempfile.mkdtemp(prefix="portal-onboarding-testes-")
STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
}
