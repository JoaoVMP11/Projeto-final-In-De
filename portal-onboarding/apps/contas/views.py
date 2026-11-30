"""Views de autenticação, cadastro de prestador e aceite de convite."""

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from apps.clientes.models import Convite
from apps.clientes.services import aceitar_convite

from .forms import AceiteConviteForm, CadastroPrestadorForm, LoginForm
from .services import cadastrar_prestador


class LoginView(auth_views.LoginView):
    """Tela de login única para prestadores e clientes."""

    template_name = "contas/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def redirecionar(request):
    """Envia o usuário para a área certa: painel (prestador) ou portal (cliente)."""
    usuario = request.user
    if not usuario.is_authenticated:
        return redirect("contas:login")
    if usuario.eh_cliente() and hasattr(usuario, "cliente"):
        return redirect("portal:inicio", slug=usuario.cliente.organizacao.slug)
    if usuario.eh_prestador() and usuario.organizacao_atual:
        return redirect("painel:inicio")
    if usuario.is_staff:
        return redirect("admin:index")
    messages.error(request, "Sua conta não está vinculada a nenhuma organização.")
    return redirect("contas:login")


@require_http_methods(["GET", "POST"])
def cadastro(request):
    """Cadastro de um novo prestador com a sua organização."""
    if request.user.is_authenticated:
        return redirect("contas:redirecionar")
    form = CadastroPrestadorForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        usuario = cadastrar_prestador(
            nome_completo=dados["nome_completo"],
            email=dados["email"],
            senha=dados["senha"],
            nome_organizacao=dados["nome_organizacao"],
            slug=dados["slug"],
        )
        login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Conta criada! Personalize a sua marca para começar.")
        return redirect("painel:organizacao")
    return render(request, "contas/cadastro.html", {"form": form})


@require_http_methods(["GET", "POST"])
def aceitar_convite_view(request, token):
    """Página do link do convite: o cliente define nome e senha."""
    convite = get_object_or_404(Convite.objects.select_related("cliente__organizacao"), token=token)
    organizacao = convite.cliente.organizacao
    contexto = {"convite": convite, "organizacao": organizacao}
    if not convite.esta_valido():
        return render(request, "contas/convite_invalido.html", contexto, status=410)

    form = AceiteConviteForm(request.POST or None, initial={"nome_completo": convite.cliente.nome})
    if request.method == "POST" and form.is_valid():
        try:
            usuario = aceitar_convite(
                convite,
                nome_completo=form.cleaned_data["nome_completo"],
                senha=form.cleaned_data["senha"],
            )
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            login(request, usuario, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, f"Bem-vindo(a) ao portal da {organizacao.nome}!")
            return redirect("portal:inicio", slug=organizacao.slug)
    contexto["form"] = form
    return render(request, "contas/aceitar_convite.html", contexto)
