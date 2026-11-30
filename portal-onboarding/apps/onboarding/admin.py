"""Admin do onboarding."""

from django.contrib import admin

from .models import (
    ItemModeloChecklist,
    ModeloChecklist,
    Onboarding,
    RegistroAtividade,
    Tarefa,
    TipoServico,
)


@admin.register(TipoServico)
class TipoServicoAdmin(admin.ModelAdmin):
    """Admin de tipos de serviço."""

    list_display = ["nome", "organizacao", "ativo"]
    list_filter = ["organizacao", "ativo"]


class ItemInline(admin.TabularInline):
    """Itens dentro do modelo de checklist."""

    model = ItemModeloChecklist
    extra = 0


@admin.register(ModeloChecklist)
class ModeloChecklistAdmin(admin.ModelAdmin):
    """Admin de modelos de checklist."""

    list_display = ["nome", "tipo_servico"]
    inlines = [ItemInline]


class TarefaInline(admin.TabularInline):
    """Tarefas dentro do onboarding."""

    model = Tarefa
    extra = 0
    fields = ["ordem", "titulo", "tipo", "prazo", "status", "concluida_em"]
    readonly_fields = ["concluida_em"]


class AtividadeInline(admin.TabularInline):
    """Linha do tempo (somente leitura) dentro do onboarding."""

    model = RegistroAtividade
    extra = 0
    can_delete = False
    readonly_fields = ["criado_em", "ator", "acao", "detalhes"]


@admin.register(Onboarding)
class OnboardingAdmin(admin.ModelAdmin):
    """Admin de onboardings."""

    list_display = ["cliente", "tipo_servico", "status", "iniciado_em", "ultima_atividade_em"]
    list_filter = ["status", "organizacao"]
    search_fields = ["cliente__nome", "cliente__email"]
    inlines = [TarefaInline, AtividadeInline]
