"""Regras de negócio de clientes: convites e criação do acesso ao portal."""

import logging

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.contas.models import TipoUsuario, Usuario

from .models import Cliente, Convite

logger = logging.getLogger(__name__)


def convidar_cliente(cliente: Cliente) -> Convite:
    """Cria um convite e agenda o envio do e-mail com o link de acesso.

    O e-mail é enviado por uma task Celery somente após o commit da
    transação, para que o worker encontre o convite no banco.

    Raises:
        ValidationError: Se o cliente já tiver acesso ao portal.
    """
    from .tasks import enviar_email_convite

    if cliente.tem_acesso():
        raise ValidationError("Este cliente já tem acesso ao portal.")
    convite = Convite.objects.create(cliente=cliente)
    transaction.on_commit(lambda: enviar_email_convite.delay(convite.pk))
    logger.info("Convite criado", extra={"cliente": cliente.pk, "convite": convite.pk})
    return convite


@transaction.atomic
def aceitar_convite(convite: Convite, *, nome_completo: str, senha: str) -> Usuario:
    """Cria o usuário do cliente a partir de um convite válido.

    Args:
        convite: Convite recebido pelo link.
        nome_completo: Nome informado pelo cliente.
        senha: Senha escolhida (já validada pelo formulário).

    Returns:
        O ``Usuario`` do cliente.

    Raises:
        ValidationError: Se o convite for inválido ou o e-mail já tiver conta.
    """
    convite = Convite.objects.select_for_update().select_related("cliente").get(pk=convite.pk)
    if not convite.esta_valido():
        raise ValidationError("Este convite expirou ou já foi utilizado.")
    cliente = convite.cliente
    if cliente.tem_acesso():
        raise ValidationError("Este cliente já tem acesso ao portal.")
    if Usuario.objects.filter(email__iexact=cliente.email).exists():
        raise ValidationError(
            "Já existe uma conta com este e-mail. Entre em contato com o prestador."
        )

    usuario = Usuario.objects.create_user(
        email=cliente.email,
        password=senha,
        nome_completo=nome_completo,
        tipo=TipoUsuario.CLIENTE,
    )
    cliente.usuario = usuario
    cliente.save(update_fields=["usuario"])
    convite.marcar_como_usado()
    for onboarding in cliente.onboardings.all():
        onboarding.registrar_atividade(usuario, "cliente acessou o portal pela primeira vez")
    return usuario
