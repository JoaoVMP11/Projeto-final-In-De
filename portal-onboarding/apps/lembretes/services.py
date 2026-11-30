"""Regras de negócio dos lembretes automáticos.

Fluxo (executado de hora em hora pelo Celery beat):

1. ``marcar_tarefas_atrasadas`` atualiza o status das tarefas vencidas;
2. ``verificar_pendencias`` avalia cada ``RegraLembrete`` ativa e agrupa as
   tarefas-alvo por cliente;
3. para cada grupo, a task ``enviar_lembrete`` manda **um** e-mail listando as
   tarefas, registrando um ``LembreteEnviado`` por tarefa.

A restrição única de ``LembreteEnviado`` torna o envio idempotente: se duas
réplicas do worker processarem o mesmo grupo, só uma consegue registrar o envio.
"""

import logging
from collections import defaultdict

from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.contas.emails import enviar_email_marca, url_absoluta
from apps.onboarding.models import StatusTarefa, Tarefa

from .models import GatilhoLembrete, LembreteEnviado, RegraLembrete

logger = logging.getLogger(__name__)

ASSUNTOS = {
    GatilhoLembrete.PRAZO_PROXIMO: "Lembrete: tarefas com prazo próximo",
    GatilhoLembrete.PRAZO_VENCIDO: "Tarefas atrasadas no seu onboarding",
    GatilhoLembrete.INATIVIDADE: "Seu onboarding está esperando por você",
}


def marcar_tarefas_atrasadas() -> int:
    """Marca como ATRASADA as tarefas pendentes com prazo vencido.

    Returns:
        Quantidade de tarefas atualizadas.
    """
    return (
        Tarefa.objects.atrasadas()
        .filter(status__in=[StatusTarefa.PENDENTE, StatusTarefa.EM_ANDAMENTO])
        .update(status=StatusTarefa.ATRASADA)
    )


def verificar_pendencias() -> int:
    """Avalia todas as regras ativas e agenda os e-mails de lembrete.

    Returns:
        Quantidade de e-mails agendados (um por regra e cliente).
    """
    from .tasks import enviar_lembrete

    atrasadas = marcar_tarefas_atrasadas()
    agendados = 0
    regras = RegraLembrete.objects.filter(ativo=True).select_related("organizacao")
    for regra in regras:
        por_cliente: dict[int, list[int]] = defaultdict(list)
        for tarefa in regra.tarefas_alvo().select_related("onboarding"):
            por_cliente[tarefa.onboarding.cliente_id].append(tarefa.pk)
        for tarefa_ids in por_cliente.values():
            enviar_lembrete.delay(regra.pk, tarefa_ids)
            agendados += 1
    logger.info(
        "Verificação de pendências concluída",
        extra={"tarefas_atrasadas": atrasadas, "emails_agendados": agendados},
    )
    return agendados


def _reservar_envio(regra: RegraLembrete, tarefa: Tarefa, destinatario: str):
    """Registra o próximo envio da tarefa; retorna ``None`` se já reservado."""
    numero = tarefa.lembretes.filter(regra=regra).count() + 1
    if numero > regra.max_envios:
        return None
    try:
        with transaction.atomic():
            return LembreteEnviado.objects.create(
                regra=regra, tarefa=tarefa, destinatario=destinatario, numero_envio=numero
            )
    except IntegrityError:
        logger.info("Lembrete já enviado por outro worker", extra={"tarefa": tarefa.pk})
        return None


@transaction.atomic
def enviar_lembrete(regra: RegraLembrete, tarefas: list[Tarefa]) -> list[LembreteEnviado]:
    """Envia um único e-mail ao cliente listando as tarefas pendentes.

    Os registros de ``LembreteEnviado`` e o envio acontecem na mesma
    transação: se o e-mail falhar, os registros são desfeitos e a task pode
    ser reexecutada.

    Args:
        regra: Regra que disparou o lembrete.
        tarefas: Tarefas pendentes de um mesmo cliente.

    Returns:
        Lista de ``LembreteEnviado`` registrados (vazia se nada foi enviado).
    """
    tarefas = [t for t in tarefas if not t.concluida and t.onboarding.ativo]
    if not tarefas:
        return []
    cliente = tarefas[0].onboarding.cliente
    if not cliente.tem_acesso():
        return []

    registros = []
    enviadas = []
    for tarefa in tarefas:
        registro = _reservar_envio(regra, tarefa, cliente.email)
        if registro:
            registros.append(registro)
            enviadas.append(tarefa)
    if not registros:
        return []

    organizacao = regra.organizacao
    enviar_email_marca(
        organizacao,
        assunto=f"{ASSUNTOS[regra.gatilho]} — {organizacao.nome}",
        template="lembrete",
        contexto={
            "cliente": cliente,
            "regra": regra,
            "tarefas": enviadas,
            "hoje": timezone.localdate(),
            "link": url_absoluta(reverse("portal:inicio", kwargs={"slug": organizacao.slug})),
        },
        destinatarios=[cliente.email],
    )
    for onboarding in {t.onboarding for t in enviadas}:
        onboarding.registrar_atividade(None, "lembrete enviado", {"regra": regra.nome})
    return registros
