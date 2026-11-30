"""Download protegido de arquivos enviados."""

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from .models import Arquivo


def pode_acessar(usuario, arquivo: Arquivo) -> bool:
    """Verifica se o usuário pode baixar o arquivo.

    Têm acesso os membros da organização dona do onboarding e o próprio
    cliente do onboarding.
    """
    onboarding = arquivo.tarefa.onboarding
    if usuario.eh_cliente():
        cliente = getattr(usuario, "cliente", None)
        return cliente is not None and cliente.pk == onboarding.cliente_id
    return usuario.membros.filter(organizacao_id=onboarding.organizacao_id).exists()


@login_required
def download(request, pk):
    """Entrega o arquivo após checar a permissão (funciona com disco ou S3)."""
    arquivo = get_object_or_404(Arquivo.objects.select_related("tarefa__onboarding"), pk=pk)
    if not pode_acessar(request.user, arquivo):
        raise Http404("Arquivo não encontrado.")
    return FileResponse(
        arquivo.arquivo.open("rb"),
        as_attachment=True,
        filename=arquivo.nome_original,
        content_type=arquivo.content_type or "application/octet-stream",
    )
