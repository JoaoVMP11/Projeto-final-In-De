"""Rotas raiz do projeto."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

admin.site.site_header = "Portal de Onboarding — Administração"
admin.site.site_title = "Portal de Onboarding"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="contas:redirecionar", permanent=False)),
    path("admin/", admin.site.urls),
    path("", include("apps.contas.urls")),
    path("painel/", include("apps.painel.urls")),
    path("portal/", include("apps.portal.urls")),
    path("arquivos/", include("apps.documentos.urls")),
    path("", include("apps.observabilidade.urls")),
    # /metrics para o Prometheus
    path("", include("django_prometheus.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
