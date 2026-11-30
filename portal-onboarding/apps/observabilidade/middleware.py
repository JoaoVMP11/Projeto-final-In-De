"""Middleware que atribui um identificador único a cada requisição."""

import uuid

from .contexto import request_id_atual

CABECALHO = "X-Request-ID"


class RequestIdMiddleware:
    """Propaga o cabeçalho ``X-Request-ID`` (ou gera um) para os logs.

    O identificador fica disponível em ``request.request_id``, é incluído em
    todas as linhas de log da requisição e devolvido na resposta, permitindo
    correlacionar logs do Ingress, da aplicação e do Loki.
    """

    def __init__(self, get_response):
        """Guarda o próximo handler da cadeia de middlewares."""
        self.get_response = get_response

    def __call__(self, request):
        """Define o request-id durante o processamento da requisição."""
        request_id = request.headers.get(CABECALHO) or uuid.uuid4().hex
        request.request_id = request_id
        token = request_id_atual.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_atual.reset(token)
        response[CABECALHO] = request_id
        return response
