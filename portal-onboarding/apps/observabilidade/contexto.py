"""Contexto da requisição atual, compartilhado entre middleware e logging."""

from contextvars import ContextVar

request_id_atual: ContextVar[str] = ContextVar("request_id", default="-")
