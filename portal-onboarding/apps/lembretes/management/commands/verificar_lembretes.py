"""Comando ``verificar_lembretes``: executa a verificação de pendências na hora.

No desenvolvimento (sem Celery beat) substitui o agendamento periódico.
Exemplo::

    python manage.py verificar_lembretes
"""

from django.core.management.base import BaseCommand

from apps.lembretes import services


class Command(BaseCommand):
    """Avalia as regras de lembrete e envia os e-mails pendentes."""

    help = "Avalia as regras de lembrete e envia os e-mails pendentes."

    def handle(self, *args, **options):
        """Executa a verificação e informa quantos e-mails foram agendados."""
        agendados = services.verificar_pendencias()
        self.stdout.write(self.style.SUCCESS(f"{agendados} e-mail(s) de lembrete agendado(s)."))
