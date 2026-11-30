"""Configuração do app de documentos."""

from django.apps import AppConfig


class DocumentosConfig(AppConfig):
    """App de arquivos enviados pelos clientes."""

    name = "apps.documentos"
    verbose_name = "Documentos"
