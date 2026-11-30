"""Configuração da aplicação Celery.

Em desenvolvimento, ``CELERY_TASK_ALWAYS_EAGER=True`` faz as tasks rodarem de
forma síncrona, no mesmo processo, sem precisar de broker. Nos contêineres, o
broker é o Redis e as tasks rodam em workers separados.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("portal_onboarding")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
