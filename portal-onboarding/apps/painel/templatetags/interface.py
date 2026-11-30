"""Filtros de template da interface (Bootstrap 5).

Uso::

    {% load interface %}
    {{ form.campo|bootstrap }}
    <span class="badge {{ tarefa.status|cor_status }}">...</span>
"""

from django import forms, template

register = template.Library()

_CORES_STATUS = {
    "PENDENTE": "text-bg-secondary",
    "EM_ANDAMENTO": "text-bg-info",
    "CONCLUIDA": "text-bg-success",
    "CONCLUIDO": "text-bg-success",
    "ATRASADA": "text-bg-danger",
    "RASCUNHO": "text-bg-light",
    "CANCELADO": "text-bg-dark",
    "ASSINADO": "text-bg-success",
}

_ICONES_TIPO = {
    "UPLOAD": "bi-cloud-arrow-up",
    "FORMULARIO": "bi-ui-checks",
    "CONTRATO": "bi-pen",
    "TAREFA": "bi-check2-square",
}


@register.filter
def bootstrap(campo):
    """Renderiza um campo de formulário com a classe CSS adequada do Bootstrap."""
    widget = campo.field.widget
    if isinstance(widget, forms.CheckboxInput | forms.CheckboxSelectMultiple | forms.RadioSelect):
        classe = "form-check-input"
    elif isinstance(widget, forms.Select | forms.SelectMultiple):
        classe = "form-select"
    elif getattr(widget, "input_type", "") == "color":
        classe = "form-control form-control-color"
    else:
        classe = "form-control"
    if campo.errors:
        classe += " is-invalid"
    existente = widget.attrs.get("class", "")
    return campo.as_widget(attrs={"class": f"{existente} {classe}".strip()})


@register.filter
def eh_checkbox(campo) -> bool:
    """Indica se o campo é um checkbox simples (renderizado ao lado do rótulo)."""
    return isinstance(campo.field.widget, forms.CheckboxInput)


@register.filter
def eh_multipla_opcao(campo) -> bool:
    """Indica se o campo é um grupo de opções (checkboxes múltiplos ou radios)."""
    return isinstance(campo.field.widget, forms.CheckboxSelectMultiple | forms.RadioSelect)


@register.filter
def opcoes_bootstrap(campo):
    """Opções de um grupo de checkboxes/radios com a classe ``form-check-input``.

    O widget pertence à instância do formulário (o Django copia os campos a cada
    form), então alterar ``attrs`` aqui não afeta outros formulários.
    """
    widget = campo.field.widget
    classes = widget.attrs.get("class", "").split()
    for classe in ("form-check-input", "is-invalid" if campo.errors else ""):
        if classe and classe not in classes:
            classes.append(classe)
    widget.attrs["class"] = " ".join(classes)
    return campo.subwidgets


@register.filter
def valor_resposta(valor) -> str:
    """Formata o valor de uma resposta de formulário para exibição."""
    if valor in (None, "", []):
        return "—"
    if isinstance(valor, list):
        return ", ".join(str(v) for v in valor)
    return str(valor)


@register.filter
def cor_status(status: str) -> str:
    """Classe de cor do badge para um status."""
    return _CORES_STATUS.get(str(status), "text-bg-secondary")


@register.filter
def icone_tipo(tipo: str) -> str:
    """Ícone (Bootstrap Icons) para o tipo da tarefa."""
    return _ICONES_TIPO.get(str(tipo), "bi-check2-square")
