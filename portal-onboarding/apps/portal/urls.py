"""Rotas do portal do cliente."""

from django.urls import path

from . import views

app_name = "portal"

urlpatterns = [
    path("<slug:slug>/", views.InicioView.as_view(), name="inicio"),
    path("<slug:slug>/onboardings/<int:pk>/", views.OnboardingView.as_view(), name="onboarding"),
    path("<slug:slug>/tarefas/<int:pk>/", views.TarefaView.as_view(), name="tarefa"),
    path("<slug:slug>/tarefas/<int:pk>/upload/", views.UploadView.as_view(), name="upload"),
    path(
        "<slug:slug>/tarefas/<int:pk>/concluir/",
        views.ConcluirTarefaView.as_view(),
        name="concluir",
    ),
    path(
        "<slug:slug>/tarefas/<int:pk>/formulario/",
        views.ResponderFormularioView.as_view(),
        name="responder",
    ),
    path(
        "<slug:slug>/tarefas/<int:pk>/assinar/",
        views.AssinarContratoView.as_view(),
        name="assinar",
    ),
    path(
        "<slug:slug>/arquivos/<int:pk>/remover/",
        views.RemoverArquivoView.as_view(),
        name="remover_arquivo",
    ),
]
