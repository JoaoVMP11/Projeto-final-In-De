"""Regras de negócio de formulários: registro das respostas do cliente."""

from datetime import date
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.onboarding.models import Tarefa, TipoItem

from .models import RespostaFormulario


def _serializar(valor):
    """Converte valores do formulário em tipos compatíveis com JSON."""
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return str(valor)
    return valor


@transaction.atomic
def responder_formulario(tarefa: Tarefa, usuario, form: forms.Form) -> RespostaFormulario:
    """Salva as respostas de um formulário válido e conclui a tarefa.

    As respostas são gravadas como ``{rótulo do campo: valor}``, para que
    continuem legíveis mesmo se o formulário for editado depois.

    Args:
        tarefa: Tarefa do tipo FORMULARIO.
        usuario: Cliente que respondeu.
        form: Form dinâmico já validado (``form.is_valid()``).

    Returns:
        A ``RespostaFormulario`` criada.

    Raises:
        ValidationError: Se a tarefa não for de formulário ou já tiver resposta.
    """
    formulario = tarefa.formulario
    if tarefa.tipo != TipoItem.FORMULARIO or formulario is None:
        raise ValidationError("Esta tarefa não é um formulário.")
    if not tarefa.onboarding.ativo:
        raise ValidationError("Este onboarding não está em andamento.")
    if hasattr(tarefa, "resposta_formulario"):
        raise ValidationError("Este formulário já foi respondido.")

    dados = {
        campo.rotulo: _serializar(form.cleaned_data.get(f"campo_{campo.pk}"))
        for campo in formulario.campos.all()
    }
    resposta = RespostaFormulario.objects.create(
        tarefa=tarefa, formulario=formulario, respondido_por=usuario, dados=dados
    )
    tarefa.concluir(usuario, acao="formulário respondido")
    return resposta
