"""Rotas do painel do prestador."""

from django.urls import path

from . import views

app_name = "painel"

urlpatterns = [
    path("", views.InicioView.as_view(), name="inicio"),
    # Onboardings e tarefas
    path("onboardings/", views.OnboardingListView.as_view(), name="onboardings"),
    path("onboardings/novo/", views.NovoOnboardingView.as_view(), name="onboarding_novo"),
    path("onboardings/<int:pk>/", views.OnboardingDetailView.as_view(), name="onboarding_detalhe"),
    path(
        "onboardings/<int:pk>/cancelar/",
        views.CancelarOnboardingView.as_view(),
        name="onboarding_cancelar",
    ),
    path(
        "tarefas/<int:pk>/concluir/",
        views.TarefaAcaoView.as_view(acao="concluir"),
        name="tarefa_concluir",
    ),
    path(
        "tarefas/<int:pk>/reabrir/",
        views.TarefaAcaoView.as_view(acao="reabrir"),
        name="tarefa_reabrir",
    ),
    # Clientes
    path("clientes/", views.ClienteListView.as_view(), name="clientes"),
    path("clientes/novo/", views.ClienteCreateView.as_view(), name="cliente_novo"),
    path("clientes/<int:pk>/", views.ClienteDetailView.as_view(), name="cliente_detalhe"),
    path("clientes/<int:pk>/editar/", views.ClienteUpdateView.as_view(), name="cliente_editar"),
    path(
        "clientes/<int:pk>/convidar/", views.ConvidarClienteView.as_view(), name="cliente_convidar"
    ),
    # Serviços e checklists
    path("servicos/", views.TipoServicoListView.as_view(), name="servicos"),
    path("servicos/novo/", views.TipoServicoCreateView.as_view(), name="servico_novo"),
    path("servicos/<int:pk>/editar/", views.TipoServicoUpdateView.as_view(), name="servico_editar"),
    path(
        "servicos/<int:tipo_pk>/modelos/novo/",
        views.ModeloChecklistCreateView.as_view(),
        name="modelo_novo",
    ),
    path("modelos/<int:pk>/", views.ModeloChecklistDetailView.as_view(), name="modelo_detalhe"),
    path(
        "modelos/<int:pk>/editar/", views.ModeloChecklistUpdateView.as_view(), name="modelo_editar"
    ),
    path("itens/<int:pk>/editar/", views.ItemUpdateView.as_view(), name="item_editar"),
    path("itens/<int:pk>/excluir/", views.ItemExcluirView.as_view(), name="item_excluir"),
    # Formulários
    path("formularios/", views.FormularioListView.as_view(), name="formularios"),
    path("formularios/novo/", views.FormularioCreateView.as_view(), name="formulario_novo"),
    path("formularios/<int:pk>/", views.FormularioDetailView.as_view(), name="formulario_detalhe"),
    path(
        "formularios/<int:pk>/editar/",
        views.FormularioUpdateView.as_view(),
        name="formulario_editar",
    ),
    path("campos/<int:pk>/editar/", views.CampoUpdateView.as_view(), name="campo_editar"),
    path("campos/<int:pk>/excluir/", views.CampoExcluirView.as_view(), name="campo_excluir"),
    # Contratos
    path("contratos/", views.ModeloContratoListView.as_view(), name="contratos"),
    path("contratos/novo/", views.ModeloContratoCreateView.as_view(), name="contrato_novo"),
    path(
        "contratos/<int:pk>/editar/",
        views.ModeloContratoUpdateView.as_view(),
        name="contrato_editar",
    ),
    # Lembretes
    path("lembretes/", views.RegraLembreteListView.as_view(), name="lembretes"),
    path("lembretes/nova/", views.RegraLembreteCreateView.as_view(), name="regra_nova"),
    path(
        "lembretes/<int:pk>/editar/", views.RegraLembreteUpdateView.as_view(), name="regra_editar"
    ),
    path("lembretes/<int:pk>/alternar/", views.RegraAlternarView.as_view(), name="regra_alternar"),
    # Marca
    path("marca/", views.OrganizacaoUpdateView.as_view(), name="organizacao"),
]
