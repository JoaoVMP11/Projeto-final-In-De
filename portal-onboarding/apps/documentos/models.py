"""Model de arquivos enviados pelos clientes."""

import uuid
from pathlib import PurePath

from django.conf import settings
from django.db import models
from django.urls import reverse


def caminho_arquivo(instancia: "Arquivo", nome_original: str) -> str:
    """Gera um caminho não adivinhável para o arquivo enviado.

    Os arquivos ficam separados por organização e onboarding, e o nome físico
    é um UUID: o nome original fica apenas no banco (``nome_original``).
    """
    tarefa = instancia.tarefa
    extensao = PurePath(nome_original).suffix.lower()
    return (
        f"uploads/org-{tarefa.onboarding.organizacao_id}/"
        f"onboarding-{tarefa.onboarding_id}/{uuid.uuid4().hex}{extensao}"
    )


class Arquivo(models.Model):
    """Arquivo anexado a uma tarefa do tipo UPLOAD.

    O download passa sempre por uma view que verifica a permissão; o caminho
    físico nunca é exposto diretamente.
    """

    tarefa = models.ForeignKey(
        "onboarding.Tarefa",
        on_delete=models.CASCADE,
        related_name="arquivos",
        verbose_name="tarefa",
    )
    enviado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="arquivos_enviados",
        verbose_name="enviado por",
    )
    arquivo = models.FileField("arquivo", upload_to=caminho_arquivo)
    nome_original = models.CharField("nome original", max_length=255)
    tamanho = models.PositiveBigIntegerField("tamanho (bytes)")
    content_type = models.CharField("tipo de conteúdo", max_length=120, blank=True)
    enviado_em = models.DateTimeField("enviado em", auto_now_add=True)

    class Meta:
        verbose_name = "arquivo"
        verbose_name_plural = "arquivos"
        ordering = ["-enviado_em"]

    def __str__(self) -> str:
        return self.nome_original

    def get_absolute_url(self) -> str:
        """Caminho da view de download protegido."""
        return reverse("documentos:download", kwargs={"pk": self.pk})
