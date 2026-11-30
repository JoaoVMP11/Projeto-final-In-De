"""Formulários do portal do cliente."""

from django import forms


class UploadForm(forms.Form):
    """Envio de um arquivo para uma tarefa."""

    arquivo = forms.FileField(label="Selecione o arquivo")


class AssinaturaForm(forms.Form):
    """Assinatura eletrônica simples: nome digitado + aceite."""

    nome_digitado = forms.CharField(
        label="Digite seu nome completo para assinar",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    aceite = forms.BooleanField(
        label="Li e concordo com os termos deste contrato e reconheço esta assinatura "
        "eletrônica como válida.",
    )
