"""Regras de negócio do onboarding: criação a partir de um modelo de checklist."""

import logging
from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.contratos.models import Contrato

from .models import ModeloChecklist, Onboarding, StatusOnboarding, Tarefa, TipoItem

logger = logging.getLogger(__name__)


@transaction.atomic
def criar_onboarding(
    *,
    cliente,
    modelo: ModeloChecklist,
    criado_por,
    prazo_final: date | None = None,
) -> Onboarding:
    """Cria um onboarding e gera as tarefas a partir do modelo de checklist.

    Cada item do modelo vira uma ``Tarefa`` com os dados copiados do item e
    prazo calculado a partir de hoje. Itens do tipo CONTRATO já geram o
    ``Contrato`` com o texto renderizado (e o hash calculado).

    Args:
        cliente: Cliente que passará pelo onboarding.
        modelo: Modelo de checklist que define as tarefas.
        criado_por: Usuário prestador que criou o onboarding.
        prazo_final: Prazo final opcional do onboarding como um todo.

    Returns:
        O ``Onboarding`` criado, com status EM_ANDAMENTO.

    Raises:
        ValidationError: Se o modelo não tiver itens ou pertencer a outra
            organização.
    """
    tipo_servico = modelo.tipo_servico
    if tipo_servico.organizacao_id != cliente.organizacao_id:
        raise ValidationError("O modelo de checklist pertence a outra organização.")
    itens = list(modelo.itens.select_related("modelo_contrato").all())
    if not itens:
        raise ValidationError("O modelo de checklist não tem itens.")

    onboarding = Onboarding.objects.create(
        organizacao=cliente.organizacao,
        cliente=cliente,
        tipo_servico=tipo_servico,
        status=StatusOnboarding.EM_ANDAMENTO,
        prazo_final=prazo_final,
    )
    hoje = timezone.localdate()
    for item in itens:
        tarefa = Tarefa.objects.create(
            onboarding=onboarding,
            item_origem=item,
            titulo=item.titulo,
            descricao=item.descricao,
            tipo=item.tipo_item,
            ordem=item.ordem,
            obrigatoria=item.obrigatorio,
            prazo=hoje + timedelta(days=item.prazo_dias) if item.prazo_dias is not None else None,
        )
        if item.tipo_item == TipoItem.CONTRATO and item.modelo_contrato:
            Contrato.objects.create(
                tarefa=tarefa,
                modelo=item.modelo_contrato,
                conteudo_renderizado=item.modelo_contrato.renderizar(onboarding),
            )
    onboarding.registrar_atividade(
        criado_por, "onboarding criado", {"modelo": modelo.nome, "tarefas": len(itens)}
    )
    logger.info("Onboarding criado", extra={"onboarding": onboarding.pk, "tarefas": len(itens)})
    return onboarding


def cancelar_onboarding(onboarding: Onboarding, usuario) -> None:
    """Cancela um onboarding em andamento (deixa de gerar lembretes)."""
    if onboarding.status != StatusOnboarding.EM_ANDAMENTO:
        raise ValidationError("Apenas onboardings em andamento podem ser cancelados.")
    onboarding.status = StatusOnboarding.CANCELADO
    onboarding.save(update_fields=["status"])
    onboarding.registrar_atividade(usuario, "onboarding cancelado")


def concluir_tarefa_manual(tarefa: Tarefa, usuario) -> None:
    """Conclui uma tarefa pelo botão "marcar como concluída".

    Tarefas de formulário e contrato só são concluídas pelo próprio fluxo
    (enviar respostas / assinar). Tarefas de upload exigem ao menos um arquivo.

    Raises:
        ValidationError: Se a tarefa não puder ser concluída manualmente.
    """
    if not tarefa.onboarding.ativo:
        raise ValidationError("Este onboarding não está em andamento.")
    if tarefa.tipo in (TipoItem.FORMULARIO, TipoItem.CONTRATO):
        raise ValidationError("Esta tarefa é concluída ao enviar o formulário ou assinar.")
    if tarefa.tipo == TipoItem.UPLOAD and not tarefa.arquivos.exists():
        raise ValidationError("Envie ao menos um arquivo antes de concluir.")
    tarefa.concluir(usuario)
