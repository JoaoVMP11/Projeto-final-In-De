"""Envio de e-mails com a identidade visual (hub da marca) da organização."""

import logging
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def url_absoluta(caminho: str) -> str:
    """Converte um caminho relativo (``/portal/...``) em URL absoluta.

    URLs já absolutas (ex.: arquivos no S3/MinIO) são devolvidas sem mudança.
    """
    if caminho.startswith(("http://", "https://")):
        return caminho
    return f"{settings.SITE_URL}{caminho}"


def enviar_email_marca(
    organizacao, assunto: str, template: str, contexto: dict, destinatarios: list[str]
) -> None:
    """Envia um e-mail em texto e HTML com o logo e as cores da organização.

    Args:
        organizacao: ``Organizacao`` remetente (define nome, logo e cores).
        assunto: Assunto do e-mail.
        template: Nome base em ``templates/emails/`` (sem extensão); são usados
            ``<template>.txt`` e ``<template>.html``.
        contexto: Variáveis extras para os templates.
        destinatarios: Lista de e-mails de destino.
    """
    contexto = {
        "organizacao": organizacao,
        "logo_url": url_absoluta(organizacao.logo.url) if organizacao.logo else None,
        "site_url": settings.SITE_URL,
        **contexto,
    }
    texto = render_to_string(f"emails/{template}.txt", contexto)
    html = render_to_string(f"emails/{template}.html", contexto)

    _, endereco = parseaddr(settings.DEFAULT_FROM_EMAIL)
    remetente = formataddr((organizacao.remetente, endereco))

    mensagem = EmailMultiAlternatives(assunto, texto, remetente, destinatarios)
    mensagem.attach_alternative(html, "text/html")
    mensagem.send()
    logger.info(
        "E-mail enviado",
        extra={"template": template, "organizacao": organizacao.pk, "qtd": len(destinatarios)},
    )
