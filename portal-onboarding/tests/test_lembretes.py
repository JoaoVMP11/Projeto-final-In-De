"""Testes dos lembretes automáticos (regras, idempotência e e-mail)."""

from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.lembretes import services
from apps.lembretes.models import GatilhoLembrete, LembreteEnviado
from apps.onboarding.models import StatusTarefa, TipoItem
from apps.onboarding.services import criar_onboarding

from . import fabricas as f

pytestmark = pytest.mark.django_db


def _vencer(tarefa, dias=1):
    tarefa.prazo = timezone.localdate() - timedelta(days=dias)
    tarefa.save()


@pytest.fixture
def limpar_caixa(cenario):
    """Descarta os e-mails de convite gerados ao montar o cenário."""
    mail.outbox.clear()
    return cenario


def test_prazo_vencido_envia_um_email_por_cliente(limpar_caixa):
    cenario = limpar_caixa
    regra = f.RegraFactory(organizacao=cenario.organizacao, gatilho=GatilhoLembrete.PRAZO_VENCIDO)
    _vencer(cenario.tarefas[TipoItem.UPLOAD])
    _vencer(cenario.tarefas[TipoItem.FORMULARIO])

    agendados = services.verificar_pendencias()

    assert agendados == 1
    assert len(mail.outbox) == 1
    corpo = mail.outbox[0].body
    assert "Enviar logo" in corpo and "Briefing" in corpo
    assert "Assinar contrato" not in corpo
    assert LembreteEnviado.objects.filter(regra=regra).count() == 2
    assert cenario.onboarding.atividades.filter(acao="lembrete enviado").exists()


def test_tarefas_vencidas_sao_marcadas_como_atrasadas(limpar_caixa):
    tarefa = limpar_caixa.tarefas[TipoItem.UPLOAD]
    _vencer(tarefa)
    assert services.marcar_tarefas_atrasadas() == 1
    tarefa.refresh_from_db()
    assert tarefa.status == StatusTarefa.ATRASADA


def test_nao_reenvia_antes_do_intervalo(limpar_caixa):
    cenario = limpar_caixa
    f.RegraFactory(organizacao=cenario.organizacao, intervalo_reenvio_dias=2)
    _vencer(cenario.tarefas[TipoItem.UPLOAD])

    services.verificar_pendencias()
    services.verificar_pendencias()  # execução seguinte do beat (1h depois)

    assert len(mail.outbox) == 1


def test_reenvia_apos_intervalo_ate_o_maximo(limpar_caixa):
    cenario = limpar_caixa
    regra = f.RegraFactory(organizacao=cenario.organizacao, intervalo_reenvio_dias=1, max_envios=2)
    _vencer(cenario.tarefas[TipoItem.UPLOAD])

    for _ in range(4):
        services.verificar_pendencias()
        # simula a passagem do tempo empurrando os envios para o passado
        LembreteEnviado.objects.update(enviado_em=timezone.now() - timedelta(days=2))

    assert len(mail.outbox) == 2
    numeros = sorted(regra.historico.values_list("numero_envio", flat=True))
    assert numeros == [1, 2]


def test_envio_concorrente_e_idempotente(limpar_caixa, monkeypatch):
    """Se outra réplica do worker já reservou o envio, este worker não envia nada."""
    cenario = limpar_caixa
    regra = f.RegraFactory(organizacao=cenario.organizacao)
    tarefa = cenario.tarefas[TipoItem.UPLOAD]
    _vencer(tarefa)
    # Simula a corrida: o outro worker grava o envio nº 1 entre a contagem e o INSERT.
    LembreteEnviado.objects.create(
        regra=regra, tarefa=tarefa, destinatario="x@x.com", numero_envio=1
    )
    monkeypatch.setattr("django.db.models.query.QuerySet.count", lambda self: 0, raising=True)

    enviados = services.enviar_lembrete(regra, [tarefa])

    assert enviados == []
    assert len(mail.outbox) == 0
    monkeypatch.undo()
    assert LembreteEnviado.objects.filter(regra=regra, tarefa=tarefa).count() == 1


def test_prazo_proximo(limpar_caixa):
    cenario = limpar_caixa
    f.RegraFactory(organizacao=cenario.organizacao, gatilho=GatilhoLembrete.PRAZO_PROXIMO, dias=3)
    # "Enviar logo" vence em 3 dias; "Briefing" em 5 e "Contrato" em 7
    services.verificar_pendencias()
    assert len(mail.outbox) == 1
    assert "Enviar logo" in mail.outbox[0].body
    assert "Briefing" not in mail.outbox[0].body


def test_inatividade_do_cliente(limpar_caixa):
    cenario = limpar_caixa
    f.RegraFactory(organizacao=cenario.organizacao, gatilho=GatilhoLembrete.INATIVIDADE, dias=5)

    services.verificar_pendencias()
    assert len(mail.outbox) == 0  # cliente ativo

    cenario.onboarding.ultima_atividade_em = timezone.now() - timedelta(days=6)
    cenario.onboarding.save()
    services.verificar_pendencias()
    assert len(mail.outbox) == 1
    # Todas as tarefas pendentes entram no lembrete de inatividade
    assert "Agendar reunião" in mail.outbox[0].body


def test_ignora_regras_inativas_tarefas_concluidas_e_onboarding_cancelado(limpar_caixa):
    cenario = limpar_caixa
    regra = f.RegraFactory(organizacao=cenario.organizacao, ativo=False)
    tarefa = cenario.tarefas[TipoItem.TAREFA]
    _vencer(tarefa)
    assert services.verificar_pendencias() == 0

    regra.ativo = True
    regra.save()
    tarefa.concluir(cenario.usuario_cliente)
    assert services.verificar_pendencias() == 0


def test_nao_envia_para_cliente_sem_acesso(organizacao, modelo, prestador):
    cliente_sem_acesso = f.ClienteFactory(organizacao=organizacao)
    onboarding = criar_onboarding(cliente=cliente_sem_acesso, modelo=modelo, criado_por=prestador)
    f.RegraFactory(organizacao=organizacao)
    for tarefa in onboarding.tarefas.all():
        _vencer(tarefa)
    mail.outbox.clear()

    assert services.verificar_pendencias() == 0
    assert len(mail.outbox) == 0


def test_regras_sao_isoladas_por_organizacao(limpar_caixa):
    outra = f.OrganizacaoFactory()
    f.RegraFactory(organizacao=outra)
    _vencer(limpar_caixa.tarefas[TipoItem.UPLOAD])
    assert services.verificar_pendencias() == 0


def test_comando_verificar_lembretes(limpar_caixa, capsys):
    f.RegraFactory(organizacao=limpar_caixa.organizacao)
    _vencer(limpar_caixa.tarefas[TipoItem.UPLOAD])
    call_command("verificar_lembretes")
    assert "1 e-mail(s)" in capsys.readouterr().out
    assert len(mail.outbox) == 1
