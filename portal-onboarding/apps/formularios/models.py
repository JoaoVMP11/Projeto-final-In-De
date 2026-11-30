"""Models de formulários dinâmicos e das respostas dos clientes."""

from django import forms
from django.conf import settings
from django.db import models


class TipoCampo(models.TextChoices):
    """Tipos de campo suportados pelos formulários dinâmicos."""

    TEXTO = "TEXTO", "Texto curto"
    TEXTO_LONGO = "TEXTO_LONGO", "Texto longo"
    NUMERO = "NUMERO", "Número"
    DATA = "DATA", "Data"
    EMAIL = "EMAIL", "E-mail"
    ESCOLHA = "ESCOLHA", "Escolha única"
    MULTIPLA_ESCOLHA = "MULTIPLA_ESCOLHA", "Múltipla escolha"


class Formulario(models.Model):
    """Formulário montado pelo prestador (ex.: briefing do projeto)."""

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="formularios",
        verbose_name="organização",
    )
    titulo = models.CharField("título", max_length=150)
    descricao = models.TextField("descrição", blank=True)

    class Meta:
        verbose_name = "formulário"
        verbose_name_plural = "formulários"
        ordering = ["titulo"]

    def __str__(self) -> str:
        return self.titulo

    def gerar_form_django(self, *args, **kwargs) -> forms.Form:
        """Cria uma instância de ``django.forms.Form`` com os campos deste formulário.

        Args:
            *args: Repassados ao construtor do form (ex.: ``request.POST``).
            **kwargs: Repassados ao construtor do form (ex.: ``initial``).

        Returns:
            Form cujos nomes de campo são ``campo_<id>``.
        """
        campos = {f"campo_{c.pk}": c.gerar_campo_django() for c in self.campos.all()}
        classe = type("FormularioDinamico", (forms.Form,), campos)
        return classe(*args, **kwargs)


class CampoFormulario(models.Model):
    """Campo de um formulário dinâmico."""

    formulario = models.ForeignKey(
        Formulario, on_delete=models.CASCADE, related_name="campos", verbose_name="formulário"
    )
    rotulo = models.CharField("rótulo", max_length=150)
    tipo = models.CharField(
        "tipo", max_length=20, choices=TipoCampo.choices, default=TipoCampo.TEXTO
    )
    obrigatorio = models.BooleanField("obrigatório", default=True)
    opcoes = models.JSONField(
        "opções",
        default=list,
        blank=True,
        help_text="Lista de opções (apenas para campos de escolha).",
    )
    ordem = models.PositiveIntegerField("ordem", default=0)
    ajuda = models.CharField("texto de ajuda", max_length=255, blank=True)

    class Meta:
        verbose_name = "campo do formulário"
        verbose_name_plural = "campos do formulário"
        ordering = ["ordem", "pk"]

    def __str__(self) -> str:
        return self.rotulo

    def gerar_campo_django(self) -> forms.Field:
        """Converte este campo em um ``django.forms.Field`` equivalente."""
        comum = {"label": self.rotulo, "required": self.obrigatorio, "help_text": self.ajuda}
        escolhas = [(o, o) for o in (self.opcoes or [])]
        match self.tipo:
            case TipoCampo.TEXTO_LONGO:
                return forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), **comum)
            case TipoCampo.NUMERO:
                return forms.DecimalField(**comum)
            case TipoCampo.DATA:
                return forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), **comum)
            case TipoCampo.EMAIL:
                return forms.EmailField(**comum)
            case TipoCampo.ESCOLHA:
                return forms.ChoiceField(choices=[("", "Selecione...")] + escolhas, **comum)
            case TipoCampo.MULTIPLA_ESCOLHA:
                return forms.MultipleChoiceField(
                    choices=escolhas, widget=forms.CheckboxSelectMultiple, **comum
                )
            case _:
                return forms.CharField(max_length=500, **comum)


class RespostaFormulario(models.Model):
    """Respostas de um cliente a um formulário, vinculadas a uma tarefa.

    ``dados`` guarda um dicionário ``{rótulo do campo: valor}``, preservando
    a resposta mesmo que o formulário seja alterado depois.
    """

    tarefa = models.OneToOneField(
        "onboarding.Tarefa",
        on_delete=models.CASCADE,
        related_name="resposta_formulario",
        verbose_name="tarefa",
    )
    formulario = models.ForeignKey(
        Formulario, on_delete=models.PROTECT, related_name="respostas", verbose_name="formulário"
    )
    respondido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="respostas_formulario",
        verbose_name="respondido por",
    )
    dados = models.JSONField("dados", default=dict)
    enviado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        verbose_name = "resposta de formulário"
        verbose_name_plural = "respostas de formulário"

    def __str__(self) -> str:
        return f"Resposta de {self.formulario} ({self.tarefa})"
