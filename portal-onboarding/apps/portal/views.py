"""Views do portal do cliente (com a identidade visual da organização).

O cliente só enxerga os próprios onboardings. Todas as consultas partem de
``self.cliente``, e o ``slug`` da URL precisa ser o da organização do cliente.
"""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, TemplateView

from apps.contratos.models import StatusContrato
from apps.documentos import services as documentos_services
from apps.documentos.models import Arquivo
from apps.formularios.services import responder_formulario
from apps.onboarding.models import Onboarding, StatusOnboarding, Tarefa, TipoItem
from apps.onboarding.services import concluir_tarefa_manual

from .forms import AssinaturaForm, UploadForm


def ip_do_cliente(request) -> str | None:
    """IP de origem da requisição.

    Atrás de um proxy reverso, o IP real vem no primeiro item de
    ``X-Forwarded-For``; localmente, de ``REMOTE_ADDR``.
    """
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class ClienteMixin(LoginRequiredMixin):
    """Exige um cliente logado e acessando o portal da sua organização."""

    def dispatch(self, request, *args, **kwargs):
        """Valida o perfil e o ``slug`` antes de processar a view."""
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        cliente = getattr(request.user, "cliente", None)
        if cliente is None or cliente.organizacao.slug != kwargs["slug"]:
            raise Http404("Portal não encontrado.")
        self.cliente = cliente
        self.organizacao = cliente.organizacao
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Inclui cliente e organização (para aplicar a marca) no contexto."""
        contexto = super().get_context_data(**kwargs)
        contexto.update({"cliente": self.cliente, "organizacao": self.organizacao})
        return contexto

    def contexto_base(self) -> dict:
        """Contexto mínimo para respostas renderizadas fora de ``get_context_data``."""
        return {"cliente": self.cliente, "organizacao": self.organizacao}

    def obter_tarefa(self, pk) -> Tarefa:
        """Busca uma tarefa de um onboarding do cliente logado."""
        return get_object_or_404(
            Tarefa.objects.select_related("onboarding", "item_origem__formulario"),
            pk=pk,
            onboarding__cliente=self.cliente,
        )


class InicioView(ClienteMixin, TemplateView):
    """Lista os onboardings do cliente (abre direto quando há só um ativo)."""

    template_name = "portal/inicio.html"

    def get(self, request, *args, **kwargs):
        """Redireciona para o onboarding quando há exatamente um ativo."""
        onboardings = self.onboardings()
        ativos = [o for o in onboardings if o.status == StatusOnboarding.EM_ANDAMENTO]
        if len(ativos) == 1 and len(onboardings) == 1:
            return redirect("portal:onboarding", slug=self.organizacao.slug, pk=ativos[0].pk)
        return super().get(request, *args, **kwargs)

    def onboardings(self):
        """Onboardings visíveis ao cliente (exceto cancelados)."""
        return list(
            self.cliente.onboardings.exclude(status=StatusOnboarding.CANCELADO)
            .select_related("tipo_servico")
            .prefetch_related("tarefas")
        )

    def get_context_data(self, **kwargs):
        """Inclui os onboardings."""
        contexto = super().get_context_data(**kwargs)
        contexto["onboardings"] = self.onboardings()
        return contexto


class OnboardingView(ClienteMixin, DetailView):
    """Checklist passo a passo de um onboarding."""

    template_name = "portal/onboarding.html"
    context_object_name = "onboarding"

    def get_queryset(self):
        """Apenas onboardings do cliente logado."""
        return (
            Onboarding.objects.filter(cliente=self.cliente)
            .exclude(status=StatusOnboarding.CANCELADO)
            .select_related("tipo_servico")
            .prefetch_related("tarefas")
        )


class TarefaView(ClienteMixin, TemplateView):
    """Página da tarefa: upload, formulário, contrato ou tarefa simples."""

    template_name = "portal/tarefa.html"

    def get_context_data(self, **kwargs):
        """Monta o contexto conforme o tipo da tarefa."""
        contexto = super().get_context_data(**kwargs)
        tarefa = kwargs.get("tarefa") or self.obter_tarefa(kwargs["pk"])
        contexto["tarefa"] = tarefa
        contexto["onboarding"] = tarefa.onboarding
        if tarefa.tipo == TipoItem.UPLOAD:
            contexto["upload_form"] = UploadForm()
            contexto["arquivos"] = tarefa.arquivos.all()
        elif tarefa.tipo == TipoItem.FORMULARIO and tarefa.formulario:
            resposta = getattr(tarefa, "resposta_formulario", None)
            contexto["resposta"] = resposta
            if resposta is None:
                contexto["form"] = kwargs.get("form") or tarefa.formulario.gerar_form_django()
        elif tarefa.tipo == TipoItem.CONTRATO:
            contrato = getattr(tarefa, "contrato", None)
            contexto["contrato"] = contrato
            if contrato and contrato.status == StatusContrato.PENDENTE:
                contexto["assinatura_form"] = kwargs.get("assinatura_form") or AssinaturaForm(
                    initial={"nome_digitado": self.request.user.nome_completo}
                )
        return contexto


@method_decorator(require_POST, name="dispatch")
class UploadView(ClienteMixin, View):
    """Recebe um arquivo (via HTMX devolve só a lista de arquivos)."""

    def post(self, request, slug, pk):
        """Valida e salva o arquivo enviado."""
        tarefa = self.obter_tarefa(pk)
        form = UploadForm(request.POST, request.FILES)
        erro = None
        if form.is_valid():
            try:
                arquivo = form.cleaned_data["arquivo"]
                documentos_services.enviar_arquivo(tarefa, request.user, arquivo)
            except ValidationError as exc:
                erro = exc.messages[0]
        else:
            erro = "Selecione um arquivo para enviar."
        if request.htmx:
            tarefa.refresh_from_db()
            contexto = {
                **self.contexto_base(),
                "tarefa": tarefa,
                "arquivos": tarefa.arquivos.all(),
                "erro": erro,
            }
            return render(request, "portal/_arquivos.html", contexto)
        if erro:
            messages.error(request, erro)
        else:
            messages.success(request, "Arquivo enviado.")
        return redirect("portal:tarefa", slug=slug, pk=pk)


@method_decorator(require_POST, name="dispatch")
class RemoverArquivoView(ClienteMixin, View):
    """Remove um arquivo enviado pelo cliente (enquanto a tarefa está aberta)."""

    def post(self, request, slug, pk):
        """Exclui o arquivo."""
        arquivo = get_object_or_404(
            Arquivo.objects.select_related("tarefa"),
            pk=pk,
            tarefa__onboarding__cliente=self.cliente,
        )
        tarefa = arquivo.tarefa
        erro = None
        try:
            documentos_services.remover_arquivo(arquivo, request.user)
        except ValidationError as exc:
            erro = exc.messages[0]
        if request.htmx:
            contexto = {
                **self.contexto_base(),
                "tarefa": tarefa,
                "arquivos": tarefa.arquivos.all(),
                "erro": erro,
            }
            return render(request, "portal/_arquivos.html", contexto)
        if erro:
            messages.error(request, erro)
        return redirect("portal:tarefa", slug=slug, pk=tarefa.pk)


@method_decorator(require_POST, name="dispatch")
class ConcluirTarefaView(ClienteMixin, View):
    """Marca uma tarefa simples ou de upload como concluída."""

    def post(self, request, slug, pk):
        """Conclui a tarefa e volta ao checklist."""
        tarefa = self.obter_tarefa(pk)
        try:
            concluir_tarefa_manual(tarefa, request.user)
            messages.success(request, f'Tarefa "{tarefa.titulo}" concluída!')
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("portal:tarefa", slug=slug, pk=pk)
        return redirect("portal:onboarding", slug=slug, pk=tarefa.onboarding_id)


class ResponderFormularioView(TarefaView):
    """Recebe as respostas do formulário dinâmico."""

    http_method_names = ["post"]

    def post(self, request, slug, pk):
        """Valida e grava as respostas."""
        tarefa = self.obter_tarefa(pk)
        if tarefa.formulario is None:
            raise Http404
        form = tarefa.formulario.gerar_form_django(request.POST)
        if form.is_valid():
            try:
                responder_formulario(tarefa, request.user, form)
                messages.success(request, "Respostas enviadas. Obrigado!")
                return redirect("portal:onboarding", slug=slug, pk=tarefa.onboarding_id)
            except ValidationError as exc:
                form.add_error(None, exc)
        return self.render_to_response(self.get_context_data(pk=pk, tarefa=tarefa, form=form))


class AssinarContratoView(TarefaView):
    """Registra a assinatura eletrônica do contrato."""

    http_method_names = ["post"]

    def post(self, request, slug, pk):
        """Valida o aceite e assina o contrato."""
        tarefa = self.obter_tarefa(pk)
        contrato = getattr(tarefa, "contrato", None)
        if contrato is None:
            raise Http404
        form = AssinaturaForm(request.POST)
        if form.is_valid():
            try:
                contrato.assinar(
                    request.user,
                    form.cleaned_data["nome_digitado"],
                    ip_do_cliente(request),
                    request.META.get("HTTP_USER_AGENT", ""),
                )
                messages.success(request, "Contrato assinado com sucesso!")
                return redirect("portal:onboarding", slug=slug, pk=tarefa.onboarding_id)
            except ValidationError as exc:
                form.add_error(None, exc)
        return self.render_to_response(
            self.get_context_data(pk=pk, tarefa=tarefa, assinatura_form=form)
        )
