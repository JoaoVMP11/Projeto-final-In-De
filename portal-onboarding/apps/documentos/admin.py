"""Admin de documentos."""

from django.contrib import admin

from .models import Arquivo


@admin.register(Arquivo)
class ArquivoAdmin(admin.ModelAdmin):
    """Admin de arquivos enviados."""

    list_display = ["nome_original", "tarefa", "enviado_por", "tamanho", "enviado_em"]
    readonly_fields = ["nome_original", "tamanho", "content_type", "enviado_em"]
