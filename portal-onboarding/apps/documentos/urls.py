"""Rotas de documentos."""

from django.urls import path

from . import views

app_name = "documentos"

urlpatterns = [
    path("<int:pk>/download/", views.download, name="download"),
]
