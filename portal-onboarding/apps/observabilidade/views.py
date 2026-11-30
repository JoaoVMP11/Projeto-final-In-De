"""Endpoints de health check usados pelas probes do Kubernetes."""

import logging

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def liveness(request):
    """Indica que o processo está vivo (liveness probe).

    Não consulta dependências externas: se o banco cair, o pod não deve ser
    reiniciado, apenas retirado do balanceamento (ver ``readiness``).
    """
    return JsonResponse({"status": "ok"})


def _verificar_banco() -> bool:
    """Executa uma consulta trivial no banco de dados."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:
        logger.exception("Health check: banco de dados indisponível")
        return False


def _verificar_broker() -> bool | None:
    """Testa a conexão com o broker do Celery.

    Returns:
        ``None`` quando o Celery roda em modo eager (não há broker), senão
        ``True``/``False`` conforme a conexão.
    """
    if settings.CELERY_TASK_ALWAYS_EAGER:
        return None
    from config.celery import app

    try:
        with app.connection_for_write() as conexao:
            conexao.ensure_connection(max_retries=1, timeout=2)
        return True
    except Exception:
        logger.exception("Health check: broker indisponível")
        return False


@never_cache
@require_GET
def readiness(request):
    """Indica se a aplicação pode receber tráfego (readiness probe)."""
    verificacoes = {"banco": _verificar_banco(), "broker": _verificar_broker()}
    pronto = all(v is not False for v in verificacoes.values())
    return JsonResponse(
        {"status": "ok" if pronto else "indisponivel", "verificacoes": verificacoes},
        status=200 if pronto else 503,
    )
