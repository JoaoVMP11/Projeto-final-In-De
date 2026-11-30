"""Testes dos comandos de gerenciamento."""

import pytest
from django.core.management import call_command

from apps.contas.models import Organizacao, Usuario
from apps.onboarding.models import Onboarding, TipoItem

pytestmark = pytest.mark.django_db


def test_popular_demo_cria_e_recria(capsys):
    call_command("popular_demo")
    org = Organizacao.objects.get(slug="aurora")
    assert Onboarding.objects.filter(organizacao=org).count() == 2
    assert Usuario.objects.get(email="cliente@portal.local").check_password("demo12345")
    # A tarefa concluída na demo deve ser atribuída à cliente, não ao "Sistema"
    concluida = Onboarding.objects.get(cliente__email="cliente@portal.local").atividades.get(
        acao="tarefa concluída"
    )
    assert concluida.ator.email == "cliente@portal.local"

    # Assina um contrato para garantir que a recriação lida com assinaturas
    onboarding = Onboarding.objects.get(cliente__email="cliente@portal.local")
    cliente = onboarding.cliente
    contrato = onboarding.tarefas.get(tipo=TipoItem.CONTRATO).contrato
    contrato.assinar(cliente.usuario, cliente.nome, None, "")

    call_command("popular_demo")
    assert "já existe" in capsys.readouterr().out

    call_command("popular_demo", "--recriar")
    assert Organizacao.objects.filter(slug="aurora").count() == 1
    assert Onboarding.objects.count() == 2
