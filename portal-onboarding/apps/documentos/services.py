"""Regras de negócio de documentos: validação e registro de uploads."""

import logging
from pathlib import PurePath

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction

from apps.onboarding.models import StatusTarefa, Tarefa, TipoItem

from .models import Arquivo

logger = logging.getLogger(__name__)


def validar_arquivo(arquivo: UploadedFile) -> None:
    """Valida tamanho e extensão de um arquivo enviado.

    Raises:
        ValidationError: Se o arquivo for grande demais ou de tipo não permitido.
    """
    limite = settings.UPLOAD_TAMANHO_MAXIMO_MB * 1024 * 1024
    if arquivo.size > limite:
        raise ValidationError(
            f"O arquivo excede o limite de {settings.UPLOAD_TAMANHO_MAXIMO_MB} MB."
        )
    extensao = PurePath(arquivo.name).suffix.lower().lstrip(".")
    if extensao not in settings.UPLOAD_EXTENSOES_PERMITIDAS:
        permitidas = ", ".join(settings.UPLOAD_EXTENSOES_PERMITIDAS)
        raise ValidationError(f"Tipo de arquivo não permitido. Use: {permitidas}.")


@transaction.atomic
def enviar_arquivo(tarefa: Tarefa, usuario, arquivo: UploadedFile) -> Arquivo:
    """Anexa um arquivo a uma tarefa de upload e registra a atividade.

    Args:
        tarefa: Tarefa do tipo UPLOAD.
        usuario: Quem está enviando (normalmente o cliente).
        arquivo: Arquivo recebido na requisição.

    Returns:
        O ``Arquivo`` criado.

    Raises:
        ValidationError: Se a tarefa não aceitar uploads ou o arquivo for inválido.
    """
    if tarefa.tipo != TipoItem.UPLOAD:
        raise ValidationError("Esta tarefa não aceita arquivos.")
    if not tarefa.onboarding.ativo:
        raise ValidationError("Este onboarding não está em andamento.")
    validar_arquivo(arquivo)

    registro = Arquivo.objects.create(
        tarefa=tarefa,
        enviado_por=usuario,
        arquivo=arquivo,
        nome_original=PurePath(arquivo.name).name[:255],
        tamanho=arquivo.size,
        content_type=(arquivo.content_type or "")[:120],
    )
    if tarefa.status in (StatusTarefa.PENDENTE, StatusTarefa.ATRASADA):
        tarefa.status = StatusTarefa.EM_ANDAMENTO
        tarefa.save(update_fields=["status"])
    tarefa.onboarding.registrar_atividade(
        usuario, "arquivo enviado", {"tarefa": tarefa.titulo, "arquivo": registro.nome_original}
    )
    logger.info("Arquivo enviado", extra={"tarefa": tarefa.pk, "tamanho": registro.tamanho})
    return registro


@transaction.atomic
def remover_arquivo(arquivo: Arquivo, usuario) -> None:
    """Remove um arquivo de uma tarefa ainda não concluída.

    Raises:
        ValidationError: Se a tarefa já estiver concluída.
    """
    tarefa = arquivo.tarefa
    if tarefa.concluida:
        raise ValidationError("Reabra a tarefa para remover arquivos.")
    nome = arquivo.nome_original
    arquivo.arquivo.delete(save=False)
    arquivo.delete()
    tarefa.onboarding.registrar_atividade(
        usuario, "arquivo removido", {"tarefa": tarefa.titulo, "arquivo": nome}
    )
