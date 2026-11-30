"""Fixtures compartilhadas pelos testes.

O cenário padrão (``cenario``) tem uma organização com um prestador, um
cliente com acesso ao portal e um modelo de checklist com os quatro tipos de
item (upload, formulário, contrato e tarefa simples).
"""

from types import SimpleNamespace

import pytest

from apps.clientes.services import aceitar_convite, convidar_cliente
from apps.contas.models import TipoUsuario
from apps.onboarding.models import TipoItem
from apps.onboarding.services import criar_onboarding

from . import fabricas as f


@pytest.fixture(autouse=True)
def _executar_on_commit(monkeypatch):
    """Executa callbacks ``transaction.on_commit`` (envio de e-mails) imediatamente.

    Os testes rodam dentro de uma transação que nunca é confirmada, então sem
    isso os e-mails agendados para depois do commit não seriam enviados.
    """
    monkeypatch.setattr(
        "django.db.transaction.on_commit", lambda func, using=None, robust=False: func()
    )


@pytest.fixture
def organizacao(db):
    return f.OrganizacaoFactory(nome="Estúdio Aurora", slug="aurora", cor_primaria="#AA3366")


@pytest.fixture
def prestador(organizacao):
    return f.MembroFactory(organizacao=organizacao).usuario


@pytest.fixture
def modelo(organizacao):
    """Modelo de checklist com um item de cada tipo."""
    tipo = f.TipoServicoFactory(organizacao=organizacao)
    modelo = f.ModeloChecklistFactory(tipo_servico=tipo)
    formulario = f.FormularioFactory(organizacao=organizacao)
    f.CampoFactory(formulario=formulario, rotulo="Público-alvo")
    f.CampoFactory(formulario=formulario, rotulo="Observações", obrigatorio=False)
    contrato = f.ModeloContratoFactory(organizacao=organizacao)
    f.ItemFactory(modelo=modelo, titulo="Enviar logo", tipo_item=TipoItem.UPLOAD, prazo_dias=3)
    f.ItemFactory(
        modelo=modelo,
        titulo="Briefing",
        tipo_item=TipoItem.FORMULARIO,
        formulario=formulario,
        prazo_dias=5,
    )
    f.ItemFactory(
        modelo=modelo,
        titulo="Assinar contrato",
        tipo_item=TipoItem.CONTRATO,
        modelo_contrato=contrato,
        prazo_dias=7,
    )
    f.ItemFactory(modelo=modelo, titulo="Agendar reunião", obrigatorio=False)
    return modelo


@pytest.fixture
def cliente(organizacao):
    """Cliente que já aceitou o convite (tem usuário)."""
    cliente = f.ClienteFactory(organizacao=organizacao, nome="Maria Silva")
    convite = convidar_cliente(cliente)
    aceitar_convite(convite, nome_completo="Maria Silva", senha="senha-segura-123")
    cliente.refresh_from_db()
    assert cliente.usuario.tipo == TipoUsuario.CLIENTE
    return cliente


@pytest.fixture
def onboarding(cliente, modelo, prestador):
    return criar_onboarding(cliente=cliente, modelo=modelo, criado_por=prestador)


@pytest.fixture
def cenario(organizacao, prestador, cliente, modelo, onboarding):
    tarefas = {t.tipo: t for t in onboarding.tarefas.all()}
    return SimpleNamespace(
        organizacao=organizacao,
        prestador=prestador,
        cliente=cliente,
        usuario_cliente=cliente.usuario,
        modelo=modelo,
        onboarding=onboarding,
        tarefas=tarefas,
    )
