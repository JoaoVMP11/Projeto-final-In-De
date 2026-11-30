"""Configuração do app de contas."""

from django.apps import AppConfig


class ContasConfig(AppConfig):
    """App de usuários, organizações e membros."""

    name = "apps.contas"
    verbose_name = "Contas"
