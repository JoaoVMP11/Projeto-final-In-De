"""Settings de desenvolvimento local (sem Docker).

Usa SQLite, Celery em modo eager (tasks síncronas, sem broker) e e-mail
impresso no console. Valores podem ser sobrescritos pelo arquivo ``.env``.
"""

import os

os.environ.setdefault("SECRET_KEY", "dev-inseguro-nao-usar-em-producao")
os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "True")

from .base import *  # noqa: E402,F403

# Em dev o manifest do WhiteNoise exigiria rodar collectstatic.
STORAGES["staticfiles"] = {  # noqa: F405
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
}
