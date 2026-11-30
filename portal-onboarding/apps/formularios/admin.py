"""Admin de formulários."""

from django.contrib import admin

from .models import CampoFormulario, Formulario, RespostaFormulario


class CampoInline(admin.TabularInline):
    """Campos dentro do formulário."""

    model = CampoFormulario
    extra = 0


@admin.register(Formulario)
class FormularioAdmin(admin.ModelAdmin):
    """Admin de formulários."""

    list_display = ["titulo", "organizacao"]
    list_filter = ["organizacao"]
    inlines = [CampoInline]


@admin.register(RespostaFormulario)
class RespostaAdmin(admin.ModelAdmin):
    """Admin (somente leitura) das respostas."""

    list_display = ["formulario", "tarefa", "respondido_por", "enviado_em"]
    readonly_fields = ["tarefa", "formulario", "respondido_por", "dados", "enviado_em"]
