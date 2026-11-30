"""Admin de lembretes."""

from django.contrib import admin

from .models import LembreteEnviado, RegraLembrete


@admin.register(RegraLembrete)
class RegraLembreteAdmin(admin.ModelAdmin):
    """Admin de regras de lembrete."""

    list_display = ["nome", "organizacao", "gatilho", "dias", "max_envios", "ativo"]
    list_filter = ["organizacao", "gatilho", "ativo"]


@admin.register(LembreteEnviado)
class LembreteEnviadoAdmin(admin.ModelAdmin):
    """Histórico (somente leitura) de lembretes."""

    list_display = ["regra", "tarefa", "destinatario", "numero_envio", "enviado_em"]
    list_filter = ["regra"]
    readonly_fields = ["regra", "tarefa", "destinatario", "numero_envio", "enviado_em"]
