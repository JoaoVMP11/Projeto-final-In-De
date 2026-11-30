"""Configuração do app de observabilidade."""

from django.apps import AppConfig


class ObservabilidadeConfig(AppConfig):
    """Registra o coletor de métricas de negócio ao iniciar o Django."""

    name = "apps.observabilidade"
    verbose_name = "Observabilidade"

    def ready(self) -> None:
        """Registra o coletor de métricas de negócio no registry do Prometheus."""
        from .metricas import registrar_coletor

        registrar_coletor()
