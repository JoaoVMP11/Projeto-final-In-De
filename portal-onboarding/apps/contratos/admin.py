"""Admin de contratos."""

from django.contrib import admin

from .models import AssinaturaContrato, Contrato, ModeloContrato


@admin.register(ModeloContrato)
class ModeloContratoAdmin(admin.ModelAdmin):
    """Admin de modelos de contrato."""

    list_display = ["titulo", "organizacao", "ativo"]
    list_filter = ["organizacao", "ativo"]


class AssinaturaInline(admin.StackedInline):
    """Assinatura (somente leitura) dentro do contrato."""

    model = AssinaturaContrato
    extra = 0
    can_delete = False
    readonly_fields = [
        "signatario",
        "nome_digitado",
        "ip",
        "user_agent",
        "hash_documento",
        "assinado_em",
    ]


@admin.register(Contrato)
class ContratoAdmin(admin.ModelAdmin):
    """Admin de contratos gerados."""

    list_display = ["__str__", "status", "criado_em"]
    list_filter = ["status"]
    readonly_fields = ["hash_sha256", "criado_em"]
    inlines = [AssinaturaInline]
