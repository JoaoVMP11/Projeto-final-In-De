"""Formulários de contas: login, cadastro de prestador, convite e marca."""

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.utils.text import slugify

from .models import Organizacao, Usuario


class LoginForm(AuthenticationForm):
    """Login por e-mail e senha."""

    username = forms.EmailField(
        label="E-mail", widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"})
    )


class SenhaMixin(forms.Form):
    """Campos de senha com confirmação e validadores do Django."""

    senha = forms.CharField(
        label="Senha", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    senha_confirmacao = forms.CharField(
        label="Confirme a senha", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )

    def clean(self):
        """Confere se as senhas coincidem e se atendem aos validadores."""
        dados = super().clean()
        senha, confirmacao = dados.get("senha"), dados.get("senha_confirmacao")
        if senha and confirmacao and senha != confirmacao:
            self.add_error("senha_confirmacao", "As senhas não coincidem.")
        elif senha:
            try:
                password_validation.validate_password(senha)
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        return dados


class CadastroPrestadorForm(SenhaMixin):
    """Cadastro de um novo prestador e da sua organização."""

    nome_completo = forms.CharField(label="Seu nome", max_length=150)
    email = forms.EmailField(label="E-mail")
    nome_organizacao = forms.CharField(label="Nome da empresa ou marca", max_length=120)
    slug = forms.SlugField(
        label="Endereço do portal",
        max_length=60,
        required=False,
        help_text="Usado no link do portal do cliente: /portal/<endereço>/. "
        "Deixe vazio para gerar a partir do nome.",
    )

    field_order = [
        "nome_completo",
        "email",
        "nome_organizacao",
        "slug",
        "senha",
        "senha_confirmacao",
    ]

    def clean_email(self):
        """Impede e-mails já cadastrados."""
        email = self.cleaned_data["email"].lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Já existe uma conta com este e-mail.")
        return email

    def clean(self):
        """Gera o slug a partir do nome quando vazio e garante que é único."""
        dados = super().clean()
        slug = dados.get("slug") or slugify(dados.get("nome_organizacao", ""))
        if not slug:
            self.add_error("slug", "Informe um endereço válido.")
        elif Organizacao.objects.filter(slug=slug).exists():
            self.add_error("slug", "Este endereço já está em uso. Escolha outro.")
        dados["slug"] = slug
        return dados


class AceiteConviteForm(SenhaMixin):
    """Criação do acesso do cliente a partir do convite."""

    nome_completo = forms.CharField(label="Seu nome completo", max_length=150)

    field_order = ["nome_completo", "senha", "senha_confirmacao"]


class OrganizacaoForm(forms.ModelForm):
    """Edição da identidade visual (hub da marca)."""

    class Meta:
        model = Organizacao
        fields = ["nome", "logo", "cor_primaria", "cor_secundaria", "nome_remetente_email"]
        widgets = {
            "cor_primaria": forms.TextInput(attrs={"type": "color"}),
            "cor_secundaria": forms.TextInput(attrs={"type": "color"}),
        }
