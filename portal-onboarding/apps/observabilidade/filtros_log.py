"""Filtros de logging da aplicação."""

import logging

from .contexto import request_id_atual


class RequestIdFilter(logging.Filter):
    """Adiciona o atributo ``request_id`` a todos os registros de log."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Anexa o request-id atual ao registro (``-`` fora de requisições)."""
        record.request_id = request_id_atual.get()
        return True
