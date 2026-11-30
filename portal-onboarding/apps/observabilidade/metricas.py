"""Métricas de negócio expostas em ``/metrics`` para o Prometheus.

As métricas são calculadas no momento da coleta (scrape) a partir do banco,
o que mantém os valores consistentes entre várias réplicas do serviço web.
"""

import logging

from django.db import DatabaseError
from prometheus_client.core import REGISTRY, GaugeMetricFamily

logger = logging.getLogger(__name__)
_registrado = False


class ColetorNegocio:
    """Coletor customizado com indicadores do domínio de onboarding."""

    def describe(self):
        """Não descreve métricas antecipadamente (evita consulta no registro)."""
        return []

    def collect(self):
        """Consulta o banco e produz as métricas de negócio."""
        from apps.lembretes.models import LembreteEnviado
        from apps.onboarding.models import Onboarding, StatusOnboarding, Tarefa

        try:
            onboardings = GaugeMetricFamily(
                "portal_onboardings",
                "Quantidade de onboardings por status.",
                labels=["status"],
            )
            for status in StatusOnboarding:
                total = Onboarding.objects.filter(status=status).count()
                onboardings.add_metric([status.value], total)
            yield onboardings

            yield GaugeMetricFamily(
                "portal_tarefas_atrasadas",
                "Tarefas pendentes com prazo vencido em onboardings ativos.",
                value=Tarefa.objects.atrasadas().count(),
            )
            yield GaugeMetricFamily(
                "portal_lembretes_enviados",
                "Total de lembretes enviados desde o início.",
                value=LembreteEnviado.objects.count(),
            )
        except DatabaseError:
            logger.warning("Falha ao coletar métricas de negócio", exc_info=True)


def registrar_coletor() -> None:
    """Registra o coletor uma única vez por processo."""
    global _registrado
    if not _registrado:
        REGISTRY.register(ColetorNegocio())
        _registrado = True
