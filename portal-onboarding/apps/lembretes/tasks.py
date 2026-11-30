"""Tasks Celery dos lembretes automáticos."""

from celery import shared_task

from apps.onboarding.models import Tarefa

from . import services
from .models import RegraLembrete


@shared_task
def verificar_pendencias() -> int:
    """Task periódica (Celery beat): avalia regras e agenda os lembretes."""
    return services.verificar_pendencias()


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5)
def enviar_lembrete(regra_id: int, tarefa_ids: list[int]) -> int:
    """Envia o e-mail de lembrete de uma regra para as tarefas de um cliente.

    Args:
        regra_id: Chave primária da ``RegraLembrete``.
        tarefa_ids: Tarefas (de um mesmo cliente) a incluir no e-mail.

    Returns:
        Quantidade de tarefas efetivamente lembradas.
    """
    regra = RegraLembrete.objects.select_related("organizacao").get(pk=regra_id)
    tarefas = list(
        Tarefa.objects.filter(pk__in=tarefa_ids)
        .select_related("onboarding__cliente", "onboarding__organizacao")
        .order_by("ordem")
    )
    return len(services.enviar_lembrete(regra, tarefas))
