"""Tasks Celery de clientes."""

from celery import shared_task
from django.urls import reverse

from apps.contas.emails import enviar_email_marca, url_absoluta

from .models import Convite


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5)
def enviar_email_convite(convite_id: int) -> None:
    """Envia ao cliente o e-mail com o link do convite.

    Args:
        convite_id: Chave primária do ``Convite``.
    """
    convite = Convite.objects.select_related("cliente__organizacao").get(pk=convite_id)
    cliente = convite.cliente
    organizacao = cliente.organizacao
    enviar_email_marca(
        organizacao,
        assunto=f"{organizacao.nome} convidou você para o portal de onboarding",
        template="convite",
        contexto={
            "cliente": cliente,
            "convite": convite,
            "link": url_absoluta(reverse("contas:aceitar_convite", args=[convite.token])),
        },
        destinatarios=[cliente.email],
    )
