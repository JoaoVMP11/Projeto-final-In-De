"""Pacote de configuração do projeto Django.

Importa a aplicação Celery para que ela seja carregada junto com o Django
e o decorador ``@shared_task`` use esta instância.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
