"""Admin de contas."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import MembroOrganizacao, Organizacao, Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    """Admin do usuário autenticado por e-mail."""

    ordering = ["email"]
    list_display = ["email", "nome_completo", "tipo", "is_active", "is_staff"]
    list_filter = ["tipo", "is_active", "is_staff"]
    search_fields = ["email", "nome_completo"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Dados pessoais", {"fields": ["nome_completo", "tipo"]}),
        ("Permissões", {"fields": ["is_active", "is_staff", "is_superuser", "groups"]}),
        ("Datas", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"fields": ["email", "nome_completo", "tipo", "password1", "password2"]}),
    ]


class MembroInline(admin.TabularInline):
    """Membros dentro da organização."""

    model = MembroOrganizacao
    extra = 0
    autocomplete_fields = ["usuario"]


@admin.register(Organizacao)
class OrganizacaoAdmin(admin.ModelAdmin):
    """Admin de organizações."""

    list_display = ["nome", "slug", "cor_primaria", "criada_em"]
    search_fields = ["nome", "slug"]
    prepopulated_fields = {"slug": ["nome"]}
    inlines = [MembroInline]
