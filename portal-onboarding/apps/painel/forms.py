"""Formulários do painel do prestador.

Todos recebem a ``organizacao`` atual e limitam as opções de chaves
estrangeiras a ela, impedindo acesso a dados de outras organizações.
"""

from django import forms

from apps.clientes.models import Cliente
from apps.contratos.models import PLACEHOLDERS, ModeloContrato
from apps.formularios.models import CampoFormulario, Formulario, TipoCampo
from apps.lembretes.models import RegraLembrete
from apps.onboarding.models import ItemModeloChecklist, ModeloChecklist, TipoItem, TipoServico


class OrganizacaoFormMixin:
    """Recebe ``organizacao`` como argumento nomeado do formulário."""

    def __init__(self, *args, organizacao, **kwargs):
        """Guarda a organização atual para filtrar opções e validar."""
        self.organizacao = organizacao
        super().__init__(*args, **kwargs)


class ClienteForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro e edição de clientes."""

    enviar_convite = forms.BooleanField(
        label="Enviar convite de acesso ao portal agora", required=False, initial=True
    )

    class Meta:
        model = Cliente
        fields = ["nome", "empresa", "email", "telefone"]

    def __init__(self, *args, **kwargs):
        """Mostra a opção de convite apenas na criação."""
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            del self.fields["enviar_convite"]
            if self.instance.tem_acesso():
                self.fields["email"].disabled = True
                self.fields["email"].help_text = "O e-mail não pode ser alterado após o acesso."

    def clean_email(self):
        """Garante e-mail único dentro da organização."""
        email = self.cleaned_data["email"].lower()
        existentes = Cliente.objects.filter(organizacao=self.organizacao, email__iexact=email)
        if existentes.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Já existe um cliente com este e-mail.")
        return email


class TipoServicoForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro de tipos de serviço."""

    class Meta:
        model = TipoServico
        fields = ["nome", "descricao", "ativo"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}


class ModeloChecklistForm(forms.ModelForm):
    """Cadastro de modelos de checklist."""

    class Meta:
        model = ModeloChecklist
        fields = ["nome", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}


class ItemModeloChecklistForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro de itens do checklist."""

    class Meta:
        model = ItemModeloChecklist
        fields = [
            "titulo",
            "descricao",
            "tipo_item",
            "ordem",
            "prazo_dias",
            "obrigatorio",
            "formulario",
            "modelo_contrato",
        ]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        """Limita formulários e modelos de contrato à organização."""
        super().__init__(*args, **kwargs)
        self.fields["formulario"].queryset = Formulario.objects.filter(organizacao=self.organizacao)
        self.fields["modelo_contrato"].queryset = ModeloContrato.objects.filter(
            organizacao=self.organizacao, ativo=True
        )
        self.fields["formulario"].help_text = "Somente para itens do tipo formulário."
        self.fields["modelo_contrato"].help_text = "Somente para itens do tipo contrato."

    def clean(self):
        """Limpa referências que não combinam com o tipo do item."""
        dados = super().clean()
        tipo = dados.get("tipo_item")
        if tipo != TipoItem.FORMULARIO:
            dados["formulario"] = None
            self.instance.formulario = None
        if tipo != TipoItem.CONTRATO:
            dados["modelo_contrato"] = None
            self.instance.modelo_contrato = None
        return dados


class FormularioForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro de formulários."""

    class Meta:
        model = Formulario
        fields = ["titulo", "descricao"]
        widgets = {"descricao": forms.Textarea(attrs={"rows": 3})}


class CampoFormularioForm(forms.ModelForm):
    """Cadastro de campos de formulário (opções digitadas uma por linha)."""

    opcoes_texto = forms.CharField(
        label="Opções",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Uma opção por linha (apenas para campos de escolha).",
    )

    class Meta:
        model = CampoFormulario
        fields = ["rotulo", "tipo", "obrigatorio", "ordem", "ajuda"]

    def __init__(self, *args, **kwargs):
        """Preenche o texto das opções a partir da lista salva."""
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["opcoes_texto"].initial = "\n".join(self.instance.opcoes or [])

    def clean(self):
        """Converte o texto em lista e exige opções em campos de escolha."""
        dados = super().clean()
        opcoes = [o.strip() for o in dados.get("opcoes_texto", "").splitlines() if o.strip()]
        escolha = dados.get("tipo") in (TipoCampo.ESCOLHA, TipoCampo.MULTIPLA_ESCOLHA)
        if escolha and len(opcoes) < 2:
            self.add_error("opcoes_texto", "Informe ao menos duas opções.")
        self.instance.opcoes = opcoes if escolha else []
        return dados


class ModeloContratoForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro de modelos de contrato."""

    class Meta:
        model = ModeloContrato
        fields = ["titulo", "corpo", "ativo"]
        widgets = {"corpo": forms.Textarea(attrs={"rows": 14})}

    def __init__(self, *args, **kwargs):
        """Lista os placeholders disponíveis na ajuda do campo."""
        super().__init__(*args, **kwargs)
        disponiveis = ", ".join(f"{{{{{chave}}}}}" for chave in PLACEHOLDERS)
        self.fields["corpo"].help_text = f"Placeholders disponíveis: {disponiveis}"


class RegraLembreteForm(OrganizacaoFormMixin, forms.ModelForm):
    """Cadastro de regras de lembrete."""

    class Meta:
        model = RegraLembrete
        fields = ["nome", "gatilho", "dias", "intervalo_reenvio_dias", "max_envios", "ativo"]
        help_texts = {
            "dias": "Prazo próximo: faltam até N dias. Prazo vencido: venceu há N dias. "
            "Inatividade: cliente sem interagir há N dias.",
        }

    def clean_max_envios(self):
        """Exige ao menos um envio."""
        valor = self.cleaned_data["max_envios"]
        if valor < 1:
            raise forms.ValidationError("Informe pelo menos 1.")
        return valor


class NovoOnboardingForm(OrganizacaoFormMixin, forms.Form):
    """Criação de um onboarding a partir de um modelo de checklist."""

    cliente = forms.ModelChoiceField(queryset=Cliente.objects.none(), label="Cliente")
    modelo = forms.ModelChoiceField(
        queryset=ModeloChecklist.objects.none(), label="Serviço e modelo de checklist"
    )
    prazo_final = forms.DateField(
        label="Prazo final", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    enviar_convite = forms.BooleanField(
        label="Enviar convite ao cliente, se ele ainda não tiver acesso",
        required=False,
        initial=True,
    )

    def __init__(self, *args, **kwargs):
        """Limita clientes e modelos à organização atual."""
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.filter(organizacao=self.organizacao)
        self.fields["modelo"].queryset = (
            ModeloChecklist.objects.filter(
                tipo_servico__organizacao=self.organizacao, tipo_servico__ativo=True
            )
            .select_related("tipo_servico")
            .order_by("tipo_servico__nome", "nome")
        )
