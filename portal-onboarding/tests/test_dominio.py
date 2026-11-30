"""Testes das regras de negócio (models e services)."""

from datetime import timedelta
from email.header import decode_header, make_header

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.clientes.services import aceitar_convite, convidar_cliente
from apps.contas.models import PapelMembro
from apps.contas.services import cadastrar_prestador
from apps.contratos.models import StatusContrato
from apps.onboarding.models import StatusOnboarding, StatusTarefa, TipoItem
from apps.onboarding.services import (
    cancelar_onboarding,
    concluir_tarefa_manual,
    criar_onboarding,
)

from . import fabricas as f

pytestmark = pytest.mark.django_db


# ---------------------------------------------------------------------------
# Contas
# ---------------------------------------------------------------------------
def test_cadastrar_prestador_cria_organizacao_com_dono():
    usuario = cadastrar_prestador(
        nome_completo="Ana Souza",
        email="ana@exemplo.com",
        senha="senha-segura-123",
        nome_organizacao="Ana Design",
        slug="ana-design",
    )
    assert usuario.eh_prestador()
    assert usuario.organizacao_atual.slug == "ana-design"
    assert usuario.membros.get().papel == PapelMembro.DONO
    assert usuario.check_password("senha-segura-123")


# ---------------------------------------------------------------------------
# Clientes e convites
# ---------------------------------------------------------------------------
def test_convidar_cliente_envia_email_com_link_e_marca(organizacao):
    cliente = f.ClienteFactory(organizacao=organizacao)
    convite = convidar_cliente(cliente)

    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert email.to == [cliente.email]
    assert convite.token in email.body
    remetente = str(make_header(decode_header(email.from_email)))
    assert remetente.startswith(organizacao.nome)
    assert organizacao.cor_primaria in email.alternatives[0][0]  # HTML com a cor da marca


def test_aceitar_convite_cria_usuario_cliente_e_invalida_convite(organizacao):
    cliente = f.ClienteFactory(organizacao=organizacao)
    convite = convidar_cliente(cliente)

    usuario = aceitar_convite(convite, nome_completo="Fulano", senha="senha-segura-123")

    cliente.refresh_from_db()
    convite.refresh_from_db()
    assert cliente.usuario == usuario
    assert usuario.eh_cliente()
    assert usuario.email == cliente.email
    assert not convite.esta_valido()
    with pytest.raises(ValidationError):
        aceitar_convite(convite, nome_completo="Fulano", senha="outra-senha-123")


def test_convite_expirado_nao_pode_ser_usado(organizacao):
    cliente = f.ClienteFactory(organizacao=organizacao)
    convite = convidar_cliente(cliente)
    convite.expira_em = timezone.now() - timedelta(minutes=1)
    convite.save()

    with pytest.raises(ValidationError):
        aceitar_convite(convite, nome_completo="Fulano", senha="senha-segura-123")


def test_nao_convida_cliente_que_ja_tem_acesso(cliente):
    with pytest.raises(ValidationError):
        convidar_cliente(cliente)


# ---------------------------------------------------------------------------
# Onboarding
# ---------------------------------------------------------------------------
def test_criar_onboarding_gera_tarefas_copiando_o_modelo(cenario):
    tarefas = list(cenario.onboarding.tarefas.all())
    hoje = timezone.localdate()

    assert [t.titulo for t in tarefas] == [
        "Enviar logo",
        "Briefing",
        "Assinar contrato",
        "Agendar reunião",
    ]
    assert tarefas[0].prazo == hoje + timedelta(days=3)
    assert tarefas[3].prazo is None
    assert tarefas[3].obrigatoria is False
    assert cenario.onboarding.status == StatusOnboarding.EM_ANDAMENTO
    assert cenario.onboarding.atividades.filter(acao="onboarding criado").exists()


def test_alterar_modelo_nao_altera_onboarding_existente(cenario):
    item = cenario.modelo.itens.first()
    item.titulo = "Novo título"
    item.save()
    assert cenario.onboarding.tarefas.first().titulo == "Enviar logo"


def test_criar_onboarding_gera_contrato_renderizado_com_hash(cenario):
    contrato = cenario.tarefas[TipoItem.CONTRATO].contrato
    assert "Contratante: Maria Silva" in contrato.conteudo_renderizado
    assert "Contratada: Estúdio Aurora" in contrato.conteudo_renderizado
    assert contrato.hash_sha256 == contrato.calcular_hash()
    assert len(contrato.hash_sha256) == 64


def test_criar_onboarding_rejeita_modelo_de_outra_organizacao(cliente):
    modelo_alheio = f.ModeloChecklistFactory()
    f.ItemFactory(modelo=modelo_alheio)
    with pytest.raises(ValidationError):
        criar_onboarding(cliente=cliente, modelo=modelo_alheio, criado_por=None)


def test_criar_onboarding_rejeita_modelo_sem_itens(cliente, organizacao):
    vazio = f.ModeloChecklistFactory(tipo_servico__organizacao=organizacao)
    with pytest.raises(ValidationError):
        criar_onboarding(cliente=cliente, modelo=vazio, criado_por=None)


def test_progresso_e_conclusao_automatica(cenario):
    usuario = cenario.usuario_cliente
    tarefas = cenario.tarefas
    assert cenario.onboarding.progresso() == 0

    tarefas[TipoItem.UPLOAD].concluir(usuario)
    tarefas[TipoItem.FORMULARIO].concluir(usuario)
    assert cenario.onboarding.progresso() == 50

    tarefas[TipoItem.CONTRATO].concluir(usuario)
    cenario.onboarding.refresh_from_db()
    # A tarefa opcional não impede a conclusão
    assert cenario.onboarding.status == StatusOnboarding.CONCLUIDO
    assert cenario.onboarding.concluido_em is not None


def test_atividade_do_cliente_atualiza_ultima_atividade(cenario):
    onboarding = cenario.onboarding
    passado = timezone.now() - timedelta(days=10)
    onboarding.ultima_atividade_em = passado
    onboarding.save()

    onboarding.registrar_atividade(cenario.prestador, "ação do prestador")
    onboarding.refresh_from_db()
    assert onboarding.ultima_atividade_em == passado

    onboarding.registrar_atividade(cenario.usuario_cliente, "ação do cliente")
    onboarding.refresh_from_db()
    assert onboarding.ultima_atividade_em > passado


def test_concluir_manual_exige_arquivo_em_tarefa_de_upload(cenario):
    with pytest.raises(ValidationError):
        concluir_tarefa_manual(cenario.tarefas[TipoItem.UPLOAD], cenario.usuario_cliente)


@pytest.mark.parametrize("tipo", [TipoItem.FORMULARIO, TipoItem.CONTRATO])
def test_concluir_manual_bloqueia_formulario_e_contrato(cenario, tipo):
    with pytest.raises(ValidationError):
        concluir_tarefa_manual(cenario.tarefas[tipo], cenario.usuario_cliente)


def test_reabrir_tarefa(cenario):
    tarefa = cenario.tarefas[TipoItem.TAREFA]
    tarefa.concluir(cenario.prestador)
    tarefa.reabrir(cenario.prestador)
    tarefa.refresh_from_db()
    assert tarefa.status == StatusTarefa.PENDENTE
    assert tarefa.concluida_em is None


def test_cancelar_onboarding(cenario):
    cancelar_onboarding(cenario.onboarding, cenario.prestador)
    assert cenario.onboarding.status == StatusOnboarding.CANCELADO
    with pytest.raises(ValidationError):
        concluir_tarefa_manual(cenario.tarefas[TipoItem.TAREFA], cenario.usuario_cliente)


def test_queryset_atrasadas(cenario):
    tarefa = cenario.tarefas[TipoItem.UPLOAD]
    tarefa.prazo = timezone.localdate() - timedelta(days=1)
    tarefa.save()
    atrasadas = type(tarefa).objects.atrasadas()
    assert list(atrasadas) == [tarefa]
    assert tarefa.esta_atrasada()


# ---------------------------------------------------------------------------
# Contratos
# ---------------------------------------------------------------------------
def test_placeholders_desconhecidos_nao_expoem_dados(cenario):
    modelo = f.ModeloContratoFactory(
        organizacao=cenario.organizacao,
        corpo="{{cliente.usuario.password}} {{ cliente.nome }} {{organizacao.slug}}",
    )
    texto = modelo.renderizar(cenario.onboarding)
    assert texto == "{{cliente.usuario.password}} Maria Silva {{organizacao.slug}}"


def test_assinar_contrato_registra_auditoria_e_conclui_tarefa(cenario):
    tarefa = cenario.tarefas[TipoItem.CONTRATO]
    contrato = tarefa.contrato

    assinatura = contrato.assinar(
        cenario.usuario_cliente, "Maria Silva", "203.0.113.10", "Mozilla/5.0 Teste"
    )

    contrato.refresh_from_db()
    tarefa.refresh_from_db()
    assert contrato.status == StatusContrato.ASSINADO
    assert tarefa.status == StatusTarefa.CONCLUIDA
    assert assinatura.ip == "203.0.113.10"
    assert assinatura.hash_documento == contrato.hash_sha256
    assert assinatura.eh_valida()
    with pytest.raises(ValidationError):
        contrato.assinar(cenario.usuario_cliente, "Maria Silva", None, "")


def test_contrato_assinado_e_assinatura_sao_imutaveis(cenario):
    contrato = cenario.tarefas[TipoItem.CONTRATO].contrato
    assinatura = contrato.assinar(cenario.usuario_cliente, "Maria Silva", None, "")

    contrato.conteudo_renderizado = "texto adulterado"
    with pytest.raises(ValidationError):
        contrato.save()
    assinatura.nome_digitado = "Outra pessoa"
    with pytest.raises(ValidationError):
        assinatura.save()


def test_assinatura_exige_nome(cenario):
    contrato = cenario.tarefas[TipoItem.CONTRATO].contrato
    with pytest.raises(ValidationError):
        contrato.assinar(cenario.usuario_cliente, "   ", None, "")


# ---------------------------------------------------------------------------
# Formulários
# ---------------------------------------------------------------------------
def test_formulario_dinamico_e_resposta(cenario):
    from apps.formularios.services import responder_formulario

    tarefa = cenario.tarefas[TipoItem.FORMULARIO]
    campos = list(tarefa.formulario.campos.all())
    dados = {f"campo_{campos[0].pk}": "Pequenas empresas", f"campo_{campos[1].pk}": ""}
    form = tarefa.formulario.gerar_form_django(dados)
    assert form.is_valid(), form.errors

    resposta = responder_formulario(tarefa, cenario.usuario_cliente, form)

    tarefa.refresh_from_db()
    assert resposta.dados == {"Público-alvo": "Pequenas empresas", "Observações": ""}
    assert tarefa.status == StatusTarefa.CONCLUIDA
    with pytest.raises(ValidationError):
        responder_formulario(tarefa, cenario.usuario_cliente, form)


def test_formulario_valida_campos_obrigatorios(cenario):
    form = cenario.tarefas[TipoItem.FORMULARIO].formulario.gerar_form_django({})
    assert not form.is_valid()
