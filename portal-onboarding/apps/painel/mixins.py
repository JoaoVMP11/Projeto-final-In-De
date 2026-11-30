"""Mixins de acesso do painel do prestador.

Garantem o isolamento entre organizações (multi-tenant): toda consulta é
filtrada pela organização do usuário logado.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

from .forms import OrganizacaoFormMixin


class PrestadorMixin(LoginRequiredMixin):
    """Exige usuário prestador vinculado a uma organização.

    Disponibiliza ``self.organizacao`` e a coloca no contexto dos templates.
    """

    def dispatch(self, request, *args, **kwargs):
        """Verifica o perfil do usuário antes de processar a view."""
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not request.user.eh_prestador():
            raise PermissionDenied("Área exclusiva para prestadores de serviço.")
        self.organizacao = request.user.organizacao_atual
        if self.organizacao is None:
            raise PermissionDenied("Sua conta não está vinculada a uma organização.")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Inclui a organização atual no contexto."""
        contexto = super().get_context_data(**kwargs)
        contexto["organizacao"] = self.organizacao
        return contexto


class OrganizacaoQuerysetMixin(PrestadorMixin):
    """Filtra o queryset pela organização atual.

    Attributes:
        campo_organizacao: Caminho até a organização no model
            (ex.: ``"organizacao"`` ou ``"tipo_servico__organizacao"``).
    """

    campo_organizacao = "organizacao"

    def get_queryset(self):
        """Retorna apenas objetos da organização atual."""
        return super().get_queryset().filter(**{self.campo_organizacao: self.organizacao})


class OrganizacaoFormViewMixin(OrganizacaoQuerysetMixin):
    """Passa a organização para o form e a atribui a objetos novos."""

    def get_form_kwargs(self):
        """Repassa ``organizacao`` para formulários que a aceitam."""
        kwargs = super().get_form_kwargs()
        if issubclass(self.get_form_class(), OrganizacaoFormMixin):
            kwargs["organizacao"] = self.organizacao
        return kwargs

    def form_valid(self, form):
        """Atribui a organização ao objeto antes de salvar."""
        if self.campo_organizacao == "organizacao":
            form.instance.organizacao = self.organizacao
        return super().form_valid(form)
