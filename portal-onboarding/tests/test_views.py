"""Testes das views: fluxo completo, permissões entre organizações e observabilidade."""

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.clientes.models import Cliente, Convite
from apps.contratos.models import StatusContrato
from apps.onboarding.models import Onboarding, StatusOnboarding, TipoItem

from . import fabricas as f

pytestmark = pytest.mark.django_db


@pytest.fixture
def cliente_http(client, cenario):
    client.force_login(cenario.usuario_cliente)
    return client


@pytest.fixture
def prestador_http(client, cenario):
    client.force_login(cenario.prestador)
    return client


def url_portal(nome, cenario, **kwargs):
    return reverse(f"portal:{nome}", kwargs={"slug": cenario.organizacao.slug, **kwargs})


# ---------------------------------------------------------------------------
# Fluxo completo: prestador cadastra, cliente conclui tudo pelo portal
# ---------------------------------------------------------------------------
def test_fluxo_completo_de_onboarding(client, organizacao, prestador, modelo):
    # 1. Prestador cadastra o cliente (com convite) e cria o onboarding
    client.force_login(prestador)
    resposta = client.post(
        reverse("painel:cliente_novo"),
        {"nome": "João Lima", "email": "joao@cliente.com", "enviar_convite": "on"},
    )
    assert resposta.status_code == 302
    cliente = Cliente.objects.get(email="joao@cliente.com")
    resposta = client.post(
        reverse("painel:onboarding_novo"), {"cliente": cliente.pk, "modelo": modelo.pk}
    )
    onboarding = Onboarding.objects.get(cliente=cliente)
    assert resposta.url == onboarding.get_absolute_url()
    assert len(mail.outbox) == 1  # convite (não duplica ao criar o onboarding)
    client.logout()

    # 2. Cliente abre o link do convite e cria a senha
    convite = Convite.objects.get(cliente=cliente)
    resposta = client.post(
        reverse("contas:aceitar_convite", args=[convite.token]),
        {
            "nome_completo": "João Lima",
            "senha": "senha-segura-123",
            "senha_confirmacao": "senha-segura-123",
        },
    )
    assert resposta.status_code == 302
    slug = organizacao.slug
    tarefas = {t.tipo: t for t in onboarding.tarefas.all()}

    # 3. Upload via HTMX e conclusão da tarefa de upload
    upload = tarefas[TipoItem.UPLOAD]
    resposta = client.post(
        reverse("portal:upload", kwargs={"slug": slug, "pk": upload.pk}),
        {"arquivo": SimpleUploadedFile("logo.png", b"\x89PNG...", content_type="image/png")},
        HTTP_HX_REQUEST="true",
    )
    assert resposta.status_code == 200
    assert "logo.png" in resposta.content.decode()
    client.post(reverse("portal:concluir", kwargs={"slug": slug, "pk": upload.pk}))

    # 4. Formulário
    form_tarefa = tarefas[TipoItem.FORMULARIO]
    campos = list(form_tarefa.formulario.campos.all())
    client.post(
        reverse("portal:responder", kwargs={"slug": slug, "pk": form_tarefa.pk}),
        {f"campo_{campos[0].pk}": "Jovens adultos"},
    )

    # 5. Assinatura do contrato
    contrato_tarefa = tarefas[TipoItem.CONTRATO]
    client.post(
        reverse("portal:assinar", kwargs={"slug": slug, "pk": contrato_tarefa.pk}),
        {"nome_digitado": "João Lima", "aceite": "on"},
        HTTP_USER_AGENT="pytest",
        REMOTE_ADDR="198.51.100.7",
    )
    contrato_tarefa.contrato.refresh_from_db()
    assert contrato_tarefa.contrato.status == StatusContrato.ASSINADO
    assert contrato_tarefa.contrato.assinatura.ip == "198.51.100.7"

    onboarding.refresh_from_db()
    assert onboarding.status == StatusOnboarding.CONCLUIDO
    assert onboarding.progresso() == 75  # a tarefa opcional ficou pendente


def test_upload_rejeita_extensao_nao_permitida(cliente_http, cenario):
    tarefa = cenario.tarefas[TipoItem.UPLOAD]
    resposta = cliente_http.post(
        url_portal("upload", cenario, pk=tarefa.pk),
        {"arquivo": SimpleUploadedFile("virus.exe", b"MZ")},
        HTTP_HX_REQUEST="true",
    )
    assert "não permitido" in resposta.content.decode()
    assert not tarefa.arquivos.exists()


def test_assinatura_exige_aceite(cliente_http, cenario):
    tarefa = cenario.tarefas[TipoItem.CONTRATO]
    resposta = cliente_http.post(
        url_portal("assinar", cenario, pk=tarefa.pk), {"nome_digitado": "Maria Silva"}
    )
    assert resposta.status_code == 200
    tarefa.contrato.refresh_from_db()
    assert tarefa.contrato.status == StatusContrato.PENDENTE


# ---------------------------------------------------------------------------
# Páginas renderizam sem erro
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "rota",
    [
        "painel:inicio",
        "painel:onboardings",
        "painel:clientes",
        "painel:servicos",
        "painel:formularios",
        "painel:contratos",
        "painel:lembretes",
        "painel:organizacao",
        "painel:onboarding_novo",
        "painel:cliente_novo",
    ],
)
def test_paginas_do_painel(prestador_http, rota):
    assert prestador_http.get(reverse(rota)).status_code == 200


def test_paginas_de_detalhe_do_painel(prestador_http, cenario):
    tarefa_form = cenario.tarefas[TipoItem.FORMULARIO]
    urls = [
        reverse("painel:onboarding_detalhe", args=[cenario.onboarding.pk]),
        reverse("painel:cliente_detalhe", args=[cenario.cliente.pk]),
        reverse("painel:modelo_detalhe", args=[cenario.modelo.pk]),
        reverse("painel:formulario_detalhe", args=[tarefa_form.formulario.pk]),
    ]
    for url in urls:
        assert prestador_http.get(url).status_code == 200, url


def test_paginas_do_portal(cliente_http, cenario):
    url = url_portal("onboarding", cenario, pk=cenario.onboarding.pk)
    assert cliente_http.get(url).status_code == 200
    for tarefa in cenario.tarefas.values():
        assert cliente_http.get(url_portal("tarefa", cenario, pk=tarefa.pk)).status_code == 200


def test_campo_de_multipla_escolha_renderiza_cada_opcao_em_form_check(cliente_http, cenario):
    """Regressão: checkboxes múltiplos sem .form-check sobrepunham os campos seguintes."""
    import re

    from apps.formularios.models import TipoCampo

    tarefa = cenario.tarefas[TipoItem.FORMULARIO]
    f.CampoFactory(
        formulario=tarefa.formulario,
        rotulo="Canais",
        tipo=TipoCampo.MULTIPLA_ESCOLHA,
        opcoes=["Instagram", "Facebook", "TikTok"],
        obrigatorio=False,
    )
    html = cliente_http.get(url_portal("tarefa", cenario, pk=tarefa.pk)).content.decode()

    blocos = re.findall(
        r'<div class="form-check">\s*<input[^>]*type="checkbox"[^>]*>\s*<label[^>]*>(\w+)</label>',
        html,
    )
    assert blocos == ["Instagram", "Facebook", "TikTok"]
    assert html.count('class="form-check-input"') >= 3


def test_portal_aplica_cores_da_marca(cliente_http, cenario):
    resposta = cliente_http.get(url_portal("onboarding", cenario, pk=cenario.onboarding.pk))
    assert "--marca-primaria: #AA3366" in resposta.content.decode()


def test_portal_redireciona_para_o_unico_onboarding(cliente_http, cenario):
    resposta = cliente_http.get(url_portal("inicio", cenario))
    assert resposta.url == url_portal("onboarding", cenario, pk=cenario.onboarding.pk)


def test_painel_htmx_concluir_tarefa(prestador_http, cenario):
    tarefa = cenario.tarefas[TipoItem.TAREFA]
    resposta = prestador_http.post(
        reverse("painel:tarefa_concluir", args=[tarefa.pk]), HTTP_HX_REQUEST="true"
    )
    assert resposta.status_code == 200
    assert f'id="tarefa-{tarefa.pk}"' in resposta.content.decode()
    tarefa.refresh_from_db()
    assert tarefa.concluida


def test_cadastro_de_prestador_pela_tela(client):
    resposta = client.post(
        reverse("contas:cadastro"),
        {
            "nome_completo": "Ana",
            "email": "ana@exemplo.com",
            "nome_organizacao": "Ana Design Studio",
            "senha": "senha-segura-123",
            "senha_confirmacao": "senha-segura-123",
        },
    )
    assert resposta.url == reverse("painel:organizacao")
    assert client.get(reverse("painel:inicio")).status_code == 200


# ---------------------------------------------------------------------------
# Isolamento entre organizações e perfis
# ---------------------------------------------------------------------------
def test_prestador_nao_ve_dados_de_outra_organizacao(client, cenario):
    intruso = f.MembroFactory().usuario
    client.force_login(intruso)
    urls = [
        reverse("painel:onboarding_detalhe", args=[cenario.onboarding.pk]),
        reverse("painel:cliente_detalhe", args=[cenario.cliente.pk]),
        reverse("painel:modelo_detalhe", args=[cenario.modelo.pk]),
    ]
    for url in urls:
        assert client.get(url).status_code == 404, url
    tarefa = cenario.tarefas[TipoItem.TAREFA]
    assert client.post(reverse("painel:tarefa_concluir", args=[tarefa.pk])).status_code == 404


def test_prestador_de_outra_org_nao_baixa_arquivo(client, cliente_http, cenario):
    tarefa = cenario.tarefas[TipoItem.UPLOAD]
    cliente_http.post(
        url_portal("upload", cenario, pk=tarefa.pk),
        {"arquivo": SimpleUploadedFile("doc.pdf", b"%PDF-1.4")},
    )
    arquivo = tarefa.arquivos.get()
    url = arquivo.get_absolute_url()
    assert cliente_http.get(url).status_code == 200

    client.force_login(cenario.prestador)
    assert client.get(url).status_code == 200

    client.force_login(f.MembroFactory().usuario)
    assert client.get(url).status_code == 404


def test_cliente_nao_acessa_painel(cliente_http):
    assert cliente_http.get(reverse("painel:inicio")).status_code == 403


def test_cliente_nao_acessa_portal_de_outra_organizacao(cliente_http, cenario):
    outra = f.OrganizacaoFactory()
    resposta = cliente_http.get(reverse("portal:inicio", kwargs={"slug": outra.slug}))
    assert resposta.status_code == 404


def test_cliente_nao_acessa_tarefa_de_outro_cliente(client, cenario, modelo, prestador):
    from apps.clientes.services import aceitar_convite, convidar_cliente
    from apps.onboarding.services import criar_onboarding

    outro = f.ClienteFactory(organizacao=cenario.organizacao)
    convite = convidar_cliente(outro)
    usuario = aceitar_convite(convite, nome_completo="Outro", senha="senha-segura-123")
    criar_onboarding(cliente=outro, modelo=modelo, criado_por=prestador)
    client.force_login(usuario)

    tarefa_alheia = cenario.tarefas[TipoItem.TAREFA]
    assert client.get(url_portal("tarefa", cenario, pk=tarefa_alheia.pk)).status_code == 404
    assert client.post(url_portal("concluir", cenario, pk=tarefa_alheia.pk)).status_code == 404


def test_anonimo_e_redirecionado_para_login(client, cenario):
    for url in [reverse("painel:inicio"), url_portal("inicio", cenario)]:
        resposta = client.get(url)
        assert resposta.status_code == 302
        assert reverse("contas:login") in resposta.url


def test_login_redireciona_por_perfil(client, cenario):
    client.force_login(cenario.prestador)
    assert client.get(reverse("contas:redirecionar")).url == reverse("painel:inicio")
    client.force_login(cenario.usuario_cliente)
    assert client.get(reverse("contas:redirecionar")).url == url_portal("inicio", cenario)


# ---------------------------------------------------------------------------
# Observabilidade
# ---------------------------------------------------------------------------
def test_health_checks(client, db):
    assert client.get("/health/live").json() == {"status": "ok"}
    pronto = client.get("/health/ready").json()
    assert pronto["status"] == "ok"
    assert pronto["verificacoes"]["banco"] is True
    assert pronto["verificacoes"]["broker"] is None  # modo eager: sem broker


def test_metricas_prometheus_incluem_negocio(client, cenario):
    conteudo = client.get("/metrics").content.decode()
    assert 'portal_onboardings{status="EM_ANDAMENTO"} 1.0' in conteudo
    assert "portal_tarefas_atrasadas" in conteudo
    assert "django_http_requests_total" in conteudo


def test_request_id_propagado(client, db):
    resposta = client.get("/health/live", HTTP_X_REQUEST_ID="abc123")
    assert resposta["X-Request-ID"] == "abc123"
    assert len(client.get("/health/live")["X-Request-ID"]) == 32
