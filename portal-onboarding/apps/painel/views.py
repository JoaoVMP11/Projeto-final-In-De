"""Views do painel do prestador de serviço.

As telas de cadastro usam um template genérico (``painel/form.html``); as
ações rápidas (concluir tarefa, ativar regra) respondem com fragmentos HTML
quando chamadas via HTMX.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DetailView,
    FormView,
    ListView,
    TemplateView,
    UpdateView,
)

from apps.clientes.models import Cliente
from apps.clientes.services import convidar_cliente
from apps.contas.forms import OrganizacaoForm
from apps.contratos.models import ModeloContrato
from apps.formularios.models import CampoFormulario, Formulario
from apps.lembretes.models import LembreteEnviado, RegraLembrete
from apps.onboarding import services as onboarding_services
from apps.onboarding.models import (
    ItemModeloChecklist,
    ModeloChecklist,
    Onboarding,
    RegistroAtividade,
    StatusOnboarding,
    Tarefa,
    TipoServico,
)

from . import forms
from .mixins import OrganizacaoFormViewMixin, OrganizacaoQuerysetMixin, PrestadorMixin


class FormGenericoMixin:
    """Configura o template genérico de formulário do painel.

    Attributes:
        titulo: Título exibido acima do formulário.
        url_voltar: Nome da rota do botão "Voltar" (ou ``None``).
    """

    template_name = "painel/form.html"
    titulo = ""
    url_voltar = None

    def get_url_voltar(self):
        """URL do botão "Voltar"."""
        return reverse(self.url_voltar) if self.url_voltar else None

    def get_context_data(self, **kwargs):
        """Inclui título e URL de retorno no contexto."""
        contexto = super().get_context_data(**kwargs)
        contexto["titulo"] = self.titulo
        contexto["url_voltar"] = self.get_url_voltar()
        return contexto


# ---------------------------------------------------------------------------
# Início e onboardings
# ---------------------------------------------------------------------------
class InicioView(PrestadorMixin, TemplateView):
    """Dashboard: onboardings em andamento, tarefas atrasadas e atividades."""

    template_name = "painel/inicio.html"

    def get_context_data(self, **kwargs):
        """Monta os indicadores do dashboard."""
        contexto = super().get_context_data(**kwargs)
        org = self.organizacao
        ativos = (
            Onboarding.objects.filter(organizacao=org, status=StatusOnboarding.EM_ANDAMENTO)
            .select_related("cliente", "tipo_servico")
            .prefetch_related("tarefas")
        )
        atrasadas = (
            Tarefa.objects.atrasadas()
            .filter(onboarding__organizacao=org)
            .select_related("onboarding__cliente")
            .order_by("prazo")
        )
        contexto.update(
            {
                "onboardings_ativos": ativos,
                "tarefas_atrasadas": atrasadas[:10],
                "total_atrasadas": atrasadas.count(),
                "total_clientes": Cliente.objects.filter(organizacao=org).count(),
                "total_concluidos": Onboarding.objects.filter(
                    organizacao=org, status=StatusOnboarding.CONCLUIDO
                ).count(),
                "lembretes_enviados": LembreteEnviado.objects.filter(
                    regra__organizacao=org
                ).count(),
                "atividades": RegistroAtividade.objects.filter(
                    onboarding__organizacao=org
                ).select_related("ator", "onboarding__cliente")[:12],
            }
        )
        return contexto


class OnboardingListView(OrganizacaoQuerysetMixin, ListView):
    """Lista de onboardings, com filtro por status."""

    model = Onboarding
    template_name = "painel/onboardings.html"
    paginate_by = 20

    def get_queryset(self):
        """Aplica o filtro de status (``?status=``)."""
        qs = super().get_queryset().select_related("cliente", "tipo_servico")
        status = self.request.GET.get("status")
        if status in StatusOnboarding.values:
            qs = qs.filter(status=status)
        return qs.prefetch_related("tarefas")

    def get_context_data(self, **kwargs):
        """Inclui as opções de filtro."""
        contexto = super().get_context_data(**kwargs)
        contexto["status_opcoes"] = StatusOnboarding.choices
        contexto["status_atual"] = self.request.GET.get("status", "")
        return contexto


class NovoOnboardingView(PrestadorMixin, FormGenericoMixin, FormView):
    """Cria um onboarding a partir de um modelo de checklist."""

    form_class = forms.NovoOnboardingForm
    titulo = "Novo onboarding"
    url_voltar = "painel:onboardings"

    def get_form_kwargs(self):
        """Repassa a organização e pré-seleciona o cliente (``?cliente=``)."""
        kwargs = super().get_form_kwargs()
        kwargs["organizacao"] = self.organizacao
        kwargs.setdefault("initial", {})["cliente"] = self.request.GET.get("cliente")
        return kwargs

    def form_valid(self, form):
        """Cria o onboarding e, se pedido, convida o cliente."""
        dados = form.cleaned_data
        try:
            onboarding = onboarding_services.criar_onboarding(
                cliente=dados["cliente"],
                modelo=dados["modelo"],
                criado_por=self.request.user,
                prazo_final=dados["prazo_final"],
            )
        except ValidationError as erro:
            form.add_error(None, erro)
            return self.form_invalid(form)
        cliente = dados["cliente"]
        if dados["enviar_convite"] and not cliente.tem_acesso() and not cliente.convite_pendente():
            convidar_cliente(cliente)
            messages.info(self.request, f"Convite enviado para {cliente.email}.")
        messages.success(self.request, "Onboarding criado com sucesso.")
        return redirect(onboarding)


class OnboardingDetailView(OrganizacaoQuerysetMixin, DetailView):
    """Detalhe do onboarding: checklist, arquivos, respostas, contrato e linha do tempo."""

    model = Onboarding
    template_name = "painel/onboarding_detalhe.html"

    def get_queryset(self):
        """Carrega as relações exibidas na página."""
        return (
            super()
            .get_queryset()
            .select_related("cliente", "tipo_servico")
            .prefetch_related(
                "tarefas__arquivos",
                "tarefas__resposta_formulario",
                "tarefas__contrato__assinatura",
                "atividades__ator",
            )
        )


@method_decorator(require_POST, name="dispatch")
class CancelarOnboardingView(OrganizacaoQuerysetMixin, View):
    """Cancela um onboarding em andamento."""

    def get_queryset(self):
        """Onboardings da organização."""
        return Onboarding.objects.filter(organizacao=self.organizacao)

    def post(self, request, pk):
        """Executa o cancelamento."""
        onboarding = get_object_or_404(self.get_queryset(), pk=pk)
        try:
            onboarding_services.cancelar_onboarding(onboarding, request.user)
            messages.success(request, "Onboarding cancelado.")
        except ValidationError as erro:
            messages.error(request, erro.messages[0])
        return redirect(onboarding)


@method_decorator(require_POST, name="dispatch")
class TarefaAcaoView(PrestadorMixin, View):
    """Conclui ou reabre uma tarefa (responde fragmento quando via HTMX).

    Attributes:
        acao: ``"concluir"`` ou ``"reabrir"``.
    """

    acao = "concluir"

    def post(self, request, pk):
        """Executa a ação na tarefa."""
        tarefa = get_object_or_404(
            Tarefa.objects.select_related("onboarding"),
            pk=pk,
            onboarding__organizacao=self.organizacao,
        )
        try:
            if self.acao == "concluir":
                onboarding_services.concluir_tarefa_manual(tarefa, request.user)
            else:
                tarefa.reabrir(request.user)
        except ValidationError as erro:
            messages.error(request, erro.messages[0])
        if request.htmx:
            tarefa.refresh_from_db()
            return render(request, "painel/_tarefa.html", {"tarefa": tarefa})
        return redirect(tarefa.onboarding)


# ---------------------------------------------------------------------------
# Clientes
# ---------------------------------------------------------------------------
class ClienteListView(OrganizacaoQuerysetMixin, ListView):
    """Lista de clientes com busca."""

    model = Cliente
    template_name = "painel/clientes.html"
    paginate_by = 25

    def get_queryset(self):
        """Aplica a busca (``?q=``) por nome, empresa ou e-mail."""
        qs = (
            super()
            .get_queryset()
            .annotate(qtd_onboardings=Count("onboardings"))
            .prefetch_related("convites")
            .order_by("nome")  # GROUP BY ignora o Meta.ordering
        )
        termo = self.request.GET.get("q", "").strip()
        if termo:
            qs = qs.filter(
                Q(nome__icontains=termo) | Q(empresa__icontains=termo) | Q(email__icontains=termo)
            )
        return qs


class ClienteCreateView(FormGenericoMixin, OrganizacaoFormViewMixin, CreateView):
    """Cadastro de cliente (com convite opcional)."""

    model = Cliente
    form_class = forms.ClienteForm
    titulo = "Novo cliente"
    url_voltar = "painel:clientes"

    def form_valid(self, form):
        """Salva o cliente e envia o convite se solicitado."""
        resposta = super().form_valid(form)
        if form.cleaned_data.get("enviar_convite"):
            convidar_cliente(self.object)
            messages.success(
                self.request, f"Cliente cadastrado e convite enviado para {self.object.email}."
            )
        else:
            messages.success(self.request, "Cliente cadastrado.")
        return resposta

    def get_success_url(self):
        """Vai para o detalhe do cliente."""
        return reverse("painel:cliente_detalhe", kwargs={"pk": self.object.pk})


class ClienteUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de cliente."""

    model = Cliente
    form_class = forms.ClienteForm
    titulo = "Editar cliente"

    def get_url_voltar(self):
        """Volta para o detalhe do cliente."""
        return reverse("painel:cliente_detalhe", kwargs={"pk": self.object.pk})

    def get_success_url(self):
        """Volta para o detalhe do cliente."""
        messages.success(self.request, "Cliente atualizado.")
        return self.get_url_voltar()


class ClienteDetailView(OrganizacaoQuerysetMixin, DetailView):
    """Detalhe do cliente com seus onboardings e convites."""

    model = Cliente
    template_name = "painel/cliente_detalhe.html"

    def get_queryset(self):
        """Carrega onboardings e convites."""
        return (
            super()
            .get_queryset()
            .prefetch_related("onboardings__tipo_servico", "onboardings__tarefas", "convites")
        )


@method_decorator(require_POST, name="dispatch")
class ConvidarClienteView(PrestadorMixin, View):
    """Envia (ou reenvia) o convite de acesso ao portal."""

    def post(self, request, pk):
        """Cria um novo convite para o cliente."""
        cliente = get_object_or_404(Cliente, pk=pk, organizacao=self.organizacao)
        try:
            convidar_cliente(cliente)
            messages.success(request, f"Convite enviado para {cliente.email}.")
        except ValidationError as erro:
            messages.error(request, erro.messages[0])
        return redirect("painel:cliente_detalhe", pk=cliente.pk)


# ---------------------------------------------------------------------------
# Serviços e checklists
# ---------------------------------------------------------------------------
class TipoServicoListView(OrganizacaoQuerysetMixin, ListView):
    """Tipos de serviço com seus modelos de checklist."""

    model = TipoServico
    template_name = "painel/servicos.html"

    def get_queryset(self):
        """Carrega os modelos e a contagem de itens."""
        return super().get_queryset().prefetch_related("modelos_checklist__itens")


class TipoServicoCreateView(FormGenericoMixin, OrganizacaoFormViewMixin, CreateView):
    """Cadastro de tipo de serviço."""

    model = TipoServico
    form_class = forms.TipoServicoForm
    titulo = "Novo tipo de serviço"
    url_voltar = "painel:servicos"
    success_url = reverse_lazy("painel:servicos")


class TipoServicoUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de tipo de serviço."""

    model = TipoServico
    form_class = forms.TipoServicoForm
    titulo = "Editar tipo de serviço"
    url_voltar = "painel:servicos"
    success_url = reverse_lazy("painel:servicos")


class ModeloChecklistCreateView(PrestadorMixin, FormGenericoMixin, CreateView):
    """Cadastro de modelo de checklist dentro de um tipo de serviço."""

    model = ModeloChecklist
    form_class = forms.ModeloChecklistForm
    url_voltar = "painel:servicos"

    @cached_property
    def tipo_servico(self):
        """Tipo de serviço da URL, restrito à organização atual."""
        return get_object_or_404(
            TipoServico, pk=self.kwargs["tipo_pk"], organizacao=self.organizacao
        )

    def get(self, request, *args, **kwargs):
        """Valida o tipo de serviço antes de exibir o formulário."""
        self.tipo_servico  # noqa: B018 - dispara 404 se não pertencer à organização
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Título com o nome do serviço."""
        contexto = super().get_context_data(**kwargs)
        contexto["titulo"] = f"Novo modelo de checklist — {self.tipo_servico.nome}"
        return contexto

    def form_valid(self, form):
        """Vincula o modelo ao tipo de serviço."""
        form.instance.tipo_servico = self.tipo_servico
        return super().form_valid(form)

    def get_success_url(self):
        """Vai para a edição dos itens."""
        return reverse("painel:modelo_detalhe", kwargs={"pk": self.object.pk})


class ModeloChecklistDetailView(OrganizacaoQuerysetMixin, DetailView):
    """Itens do modelo de checklist, com formulário para adicionar novos."""

    model = ModeloChecklist
    template_name = "painel/modelo_detalhe.html"
    campo_organizacao = "tipo_servico__organizacao"

    def get_context_data(self, **kwargs):
        """Inclui o formulário de novo item."""
        contexto = super().get_context_data(**kwargs)
        proxima_ordem = (self.object.itens.count() + 1) * 10
        contexto["form"] = kwargs.get("form") or forms.ItemModeloChecklistForm(
            organizacao=self.organizacao, initial={"ordem": proxima_ordem}
        )
        contexto["itens"] = self.object.itens.select_related("formulario", "modelo_contrato")
        return contexto

    def post(self, request, pk):
        """Adiciona um item ao modelo."""
        self.object = self.get_object()
        form = forms.ItemModeloChecklistForm(request.POST, organizacao=self.organizacao)
        form.instance.modelo = self.object
        if form.is_valid():
            form.save()
            messages.success(request, "Item adicionado.")
            return redirect("painel:modelo_detalhe", pk=self.object.pk)
        return self.render_to_response(self.get_context_data(form=form))


class ModeloChecklistUpdateView(FormGenericoMixin, OrganizacaoQuerysetMixin, UpdateView):
    """Edição do nome e descrição do modelo de checklist."""

    model = ModeloChecklist
    form_class = forms.ModeloChecklistForm
    campo_organizacao = "tipo_servico__organizacao"
    titulo = "Editar modelo de checklist"

    def get_url_voltar(self):
        """Volta para os itens do modelo."""
        return reverse("painel:modelo_detalhe", kwargs={"pk": self.object.pk})

    def get_success_url(self):
        """Volta para os itens do modelo."""
        return self.get_url_voltar()


class ItemUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de um item do checklist."""

    model = ItemModeloChecklist
    form_class = forms.ItemModeloChecklistForm
    campo_organizacao = "modelo__tipo_servico__organizacao"
    titulo = "Editar item do checklist"

    def get_url_voltar(self):
        """Volta para os itens do modelo."""
        return reverse("painel:modelo_detalhe", kwargs={"pk": self.object.modelo_id})

    def get_success_url(self):
        """Volta para os itens do modelo."""
        return self.get_url_voltar()


@method_decorator(require_POST, name="dispatch")
class ItemExcluirView(PrestadorMixin, View):
    """Remove um item do checklist (se não estiver em uso)."""

    def post(self, request, pk):
        """Exclui o item."""
        item = get_object_or_404(
            ItemModeloChecklist, pk=pk, modelo__tipo_servico__organizacao=self.organizacao
        )
        modelo_pk = item.modelo_id
        try:
            item.delete()
            messages.success(request, "Item removido.")
        except ProtectedError:
            messages.error(
                request, "Este item já foi usado em onboardings e não pode ser removido."
            )
        return redirect("painel:modelo_detalhe", pk=modelo_pk)


# ---------------------------------------------------------------------------
# Formulários
# ---------------------------------------------------------------------------
class FormularioListView(OrganizacaoQuerysetMixin, ListView):
    """Lista de formulários."""

    model = Formulario
    template_name = "painel/formularios.html"

    def get_queryset(self):
        """Inclui a contagem de campos e respostas."""
        return (
            super()
            .get_queryset()
            .annotate(
                qtd_campos=Count("campos", distinct=True),
                qtd_respostas=Count("respostas", distinct=True),
            )
        )


class FormularioCreateView(FormGenericoMixin, OrganizacaoFormViewMixin, CreateView):
    """Cadastro de formulário."""

    model = Formulario
    form_class = forms.FormularioForm
    titulo = "Novo formulário"
    url_voltar = "painel:formularios"

    def get_success_url(self):
        """Vai para a edição dos campos."""
        return reverse("painel:formulario_detalhe", kwargs={"pk": self.object.pk})


class FormularioUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de título e descrição do formulário."""

    model = Formulario
    form_class = forms.FormularioForm
    titulo = "Editar formulário"

    def get_url_voltar(self):
        """Volta para os campos do formulário."""
        return reverse("painel:formulario_detalhe", kwargs={"pk": self.object.pk})

    def get_success_url(self):
        """Volta para os campos do formulário."""
        return self.get_url_voltar()


class FormularioDetailView(OrganizacaoQuerysetMixin, DetailView):
    """Campos do formulário, pré-visualização e formulário para novos campos."""

    model = Formulario
    template_name = "painel/formulario_detalhe.html"

    def get_context_data(self, **kwargs):
        """Inclui o formulário de novo campo e a pré-visualização."""
        contexto = super().get_context_data(**kwargs)
        proxima_ordem = (self.object.campos.count() + 1) * 10
        contexto["form"] = kwargs.get("form") or forms.CampoFormularioForm(
            initial={"ordem": proxima_ordem}
        )
        contexto["previa"] = self.object.gerar_form_django()
        return contexto

    def post(self, request, pk):
        """Adiciona um campo ao formulário."""
        self.object = self.get_object()
        form = forms.CampoFormularioForm(request.POST)
        form.instance.formulario = self.object
        if form.is_valid():
            form.save()
            messages.success(request, "Campo adicionado.")
            return redirect("painel:formulario_detalhe", pk=self.object.pk)
        return self.render_to_response(self.get_context_data(form=form))


class CampoUpdateView(FormGenericoMixin, OrganizacaoQuerysetMixin, UpdateView):
    """Edição de um campo de formulário."""

    model = CampoFormulario
    form_class = forms.CampoFormularioForm
    campo_organizacao = "formulario__organizacao"
    titulo = "Editar campo"

    def get_url_voltar(self):
        """Volta para o formulário."""
        return reverse("painel:formulario_detalhe", kwargs={"pk": self.object.formulario_id})

    def get_success_url(self):
        """Volta para o formulário."""
        return self.get_url_voltar()


@method_decorator(require_POST, name="dispatch")
class CampoExcluirView(PrestadorMixin, View):
    """Remove um campo do formulário."""

    def post(self, request, pk):
        """Exclui o campo."""
        campo = get_object_or_404(CampoFormulario, pk=pk, formulario__organizacao=self.organizacao)
        formulario_pk = campo.formulario_id
        campo.delete()
        messages.success(request, "Campo removido.")
        return redirect("painel:formulario_detalhe", pk=formulario_pk)


# ---------------------------------------------------------------------------
# Modelos de contrato
# ---------------------------------------------------------------------------
class ModeloContratoListView(OrganizacaoQuerysetMixin, ListView):
    """Lista de modelos de contrato."""

    model = ModeloContrato
    template_name = "painel/contratos.html"

    def get_queryset(self):
        """Inclui a contagem de contratos gerados."""
        return super().get_queryset().annotate(qtd_contratos=Count("contratos"))


class ModeloContratoCreateView(FormGenericoMixin, OrganizacaoFormViewMixin, CreateView):
    """Cadastro de modelo de contrato."""

    model = ModeloContrato
    form_class = forms.ModeloContratoForm
    titulo = "Novo modelo de contrato"
    url_voltar = "painel:contratos"
    success_url = reverse_lazy("painel:contratos")


class ModeloContratoUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de modelo de contrato (não altera contratos já gerados)."""

    model = ModeloContrato
    form_class = forms.ModeloContratoForm
    titulo = "Editar modelo de contrato"
    url_voltar = "painel:contratos"
    success_url = reverse_lazy("painel:contratos")


# ---------------------------------------------------------------------------
# Regras de lembrete
# ---------------------------------------------------------------------------
class RegraLembreteListView(OrganizacaoQuerysetMixin, ListView):
    """Lista de regras de lembrete e histórico recente de envios."""

    model = RegraLembrete
    template_name = "painel/lembretes.html"

    def get_queryset(self):
        """Inclui a contagem de envios por regra."""
        return super().get_queryset().annotate(qtd_envios=Count("historico"))

    def get_context_data(self, **kwargs):
        """Inclui os últimos lembretes enviados."""
        contexto = super().get_context_data(**kwargs)
        contexto["historico"] = LembreteEnviado.objects.filter(
            regra__organizacao=self.organizacao
        ).select_related("regra", "tarefa__onboarding__cliente")[:15]
        return contexto


class RegraLembreteCreateView(FormGenericoMixin, OrganizacaoFormViewMixin, CreateView):
    """Cadastro de regra de lembrete."""

    model = RegraLembrete
    form_class = forms.RegraLembreteForm
    titulo = "Nova regra de lembrete"
    url_voltar = "painel:lembretes"
    success_url = reverse_lazy("painel:lembretes")


class RegraLembreteUpdateView(FormGenericoMixin, OrganizacaoFormViewMixin, UpdateView):
    """Edição de regra de lembrete."""

    model = RegraLembrete
    form_class = forms.RegraLembreteForm
    titulo = "Editar regra de lembrete"
    url_voltar = "painel:lembretes"
    success_url = reverse_lazy("painel:lembretes")


@method_decorator(require_POST, name="dispatch")
class RegraAlternarView(PrestadorMixin, View):
    """Ativa/desativa uma regra (fragmento via HTMX)."""

    def post(self, request, pk):
        """Inverte o campo ``ativo``."""
        regra = get_object_or_404(RegraLembrete, pk=pk, organizacao=self.organizacao)
        regra.ativo = not regra.ativo
        regra.save(update_fields=["ativo"])
        if request.htmx:
            return render(request, "painel/_regra_status.html", {"regra": regra})
        return redirect("painel:lembretes")


# ---------------------------------------------------------------------------
# Marca da organização
# ---------------------------------------------------------------------------
class OrganizacaoUpdateView(PrestadorMixin, UpdateView):
    """Personalização do hub da marca (logo e cores)."""

    form_class = OrganizacaoForm
    template_name = "painel/organizacao.html"
    success_url = reverse_lazy("painel:organizacao")

    def get_object(self, queryset=None):
        """A organização atual do usuário."""
        return self.organizacao

    def form_valid(self, form):
        """Confirma a alteração."""
        messages.success(self.request, "Identidade visual atualizada.")
        return super().form_valid(form)
