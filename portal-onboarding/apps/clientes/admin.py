"""Admin de clientes e convites."""

from django.contrib import admin

from .models import Cliente, Convite


class ConviteInline(admin.TabularInline):
    """Convites dentro do cliente."""

    model = Convite
    extra = 0
    readonly_fields = ["token", "criado_em", "expira_em", "usado_em"]


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    """Admin de clientes."""

    list_display = ["nome", "empresa", "email", "organizacao", "tem_acesso"]
    list_filter = ["organizacao"]
    search_fields = ["nome", "empresa", "email"]
    raw_id_fields = ["usuario"]
    inlines = [ConviteInline]

    @admin.display(boolean=True, description="tem acesso")
    def tem_acesso(self, obj):
        """Mostra se o cliente já aceitou o convite."""
        return obj.tem_acesso()
