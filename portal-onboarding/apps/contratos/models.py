"""Models de contratos e assinatura eletrônica simples.

A assinatura registra uma trilha de auditoria: nome digitado, IP, user-agent,
data/hora e o hash SHA-256 do texto exato que foi assinado.
"""

import hashlib
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone
from django.utils.formats import date_format

#: Placeholders aceitos no corpo do modelo de contrato e sua descrição.
PLACEHOLDERS = {
    "cliente.nome": "Nome do cliente",
    "cliente.empresa": "Empresa do cliente",
    "cliente.email": "E-mail do cliente",
    "organizacao.nome": "Nome da sua organização",
    "servico.nome": "Tipo de serviço contratado",
    "onboarding.prazo_final": "Prazo final do onboarding",
    "data": "Data de geração do contrato",
}
_REGEX_PLACEHOLDER = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


class StatusContrato(models.TextChoices):
    """Situação de um contrato."""

    PENDENTE = "PENDENTE", "Aguardando assinatura"
    ASSINADO = "ASSINADO", "Assinado"
    CANCELADO = "CANCELADO", "Cancelado"


class ModeloContrato(models.Model):
    """Modelo de contrato com placeholders, como ``{{cliente.nome}}``."""

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="modelos_contrato",
        verbose_name="organização",
    )
    titulo = models.CharField("título", max_length=150)
    corpo = models.TextField(
        "corpo do contrato",
        help_text="Use placeholders como {{cliente.nome}} e {{organizacao.nome}}.",
    )
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "modelo de contrato"
        verbose_name_plural = "modelos de contrato"
        ordering = ["titulo"]

    def __str__(self) -> str:
        return self.titulo

    def renderizar(self, onboarding) -> str:
        """Substitui os placeholders pelos dados do onboarding.

        Apenas os placeholders listados em ``PLACEHOLDERS`` são substituídos.
        Placeholders desconhecidos permanecem no texto, sem expor outros dados.

        Args:
            onboarding: Onboarding cujo cliente e serviço preenchem o contrato.

        Returns:
            Texto final do contrato.
        """
        cliente = onboarding.cliente
        prazo = onboarding.prazo_final
        valores = {
            "cliente.nome": cliente.nome,
            "cliente.empresa": cliente.empresa or cliente.nome,
            "cliente.email": cliente.email,
            "organizacao.nome": onboarding.organizacao.nome,
            "servico.nome": onboarding.tipo_servico.nome,
            "onboarding.prazo_final": date_format(prazo, "SHORT_DATE_FORMAT") if prazo else "-",
            "data": date_format(timezone.localdate(), "SHORT_DATE_FORMAT"),
        }
        return _REGEX_PLACEHOLDER.sub(lambda m: valores.get(m.group(1), m.group(0)), self.corpo)


class Contrato(models.Model):
    """Contrato gerado para uma tarefa do tipo CONTRATO.

    O texto é renderizado uma única vez, na criação do onboarding, e não muda
    depois: alterar o modelo não afeta contratos já gerados.
    """

    tarefa = models.OneToOneField(
        "onboarding.Tarefa",
        on_delete=models.CASCADE,
        related_name="contrato",
        verbose_name="tarefa",
    )
    modelo = models.ForeignKey(
        ModeloContrato, on_delete=models.PROTECT, related_name="contratos", verbose_name="modelo"
    )
    conteudo_renderizado = models.TextField("conteúdo")
    hash_sha256 = models.CharField("hash SHA-256", max_length=64, editable=False)
    status = models.CharField(
        "status", max_length=10, choices=StatusContrato.choices, default=StatusContrato.PENDENTE
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "contrato"
        verbose_name_plural = "contratos"

    def __str__(self) -> str:
        return f"{self.modelo.titulo} - {self.tarefa.onboarding.cliente}"

    def save(self, *args, **kwargs):
        """Recalcula o hash antes de salvar e impede alterar contrato assinado."""
        if self.pk and self.status == StatusContrato.ASSINADO:
            original = Contrato.objects.only("conteudo_renderizado").get(pk=self.pk)
            if original.conteudo_renderizado != self.conteudo_renderizado:
                raise ValidationError("Contratos assinados não podem ser alterados.")
        self.hash_sha256 = self.calcular_hash()
        super().save(*args, **kwargs)

    def calcular_hash(self) -> str:
        """Calcula o SHA-256 do conteúdo do contrato."""
        return hashlib.sha256(self.conteudo_renderizado.encode("utf-8")).hexdigest()

    @transaction.atomic
    def assinar(self, usuario, nome_digitado: str, ip: str | None, user_agent: str):
        """Registra a assinatura eletrônica e conclui a tarefa do contrato.

        Args:
            usuario: Usuário (cliente) que está assinando.
            nome_digitado: Nome completo digitado como assinatura.
            ip: Endereço IP de origem da requisição.
            user_agent: Navegador/dispositivo usado.

        Returns:
            A ``AssinaturaContrato`` criada.

        Raises:
            ValidationError: Se o contrato não estiver pendente ou o nome
                estiver vazio.
        """
        contrato = Contrato.objects.select_for_update().get(pk=self.pk)
        if contrato.status != StatusContrato.PENDENTE:
            raise ValidationError("Este contrato não está disponível para assinatura.")
        if not nome_digitado.strip():
            raise ValidationError("Digite seu nome completo para assinar.")
        assinatura = AssinaturaContrato.objects.create(
            contrato=contrato,
            signatario=usuario,
            nome_digitado=nome_digitado.strip(),
            ip=ip,
            user_agent=user_agent[:500],
            hash_documento=contrato.calcular_hash(),
        )
        contrato.status = StatusContrato.ASSINADO
        contrato.save(update_fields=["status", "hash_sha256"])
        self.status = contrato.status
        contrato.tarefa.concluir(usuario, acao="contrato assinado")
        return assinatura


class AssinaturaContrato(models.Model):
    """Trilha de auditoria da assinatura eletrônica. Imutável após criada."""

    contrato = models.OneToOneField(
        Contrato, on_delete=models.PROTECT, related_name="assinatura", verbose_name="contrato"
    )
    signatario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assinaturas",
        verbose_name="signatário",
    )
    nome_digitado = models.CharField("nome digitado", max_length=150)
    ip = models.GenericIPAddressField("IP", null=True, blank=True)
    user_agent = models.CharField("user-agent", max_length=500, blank=True)
    hash_documento = models.CharField("hash do documento", max_length=64)
    assinado_em = models.DateTimeField("assinado em", auto_now_add=True)

    class Meta:
        verbose_name = "assinatura de contrato"
        verbose_name_plural = "assinaturas de contrato"

    def __str__(self) -> str:
        return f"Assinatura de {self.nome_digitado} em {self.assinado_em:%d/%m/%Y %H:%M}"

    def save(self, *args, **kwargs):
        """Permite apenas a criação; assinaturas não podem ser editadas."""
        if self.pk:
            raise ValidationError("Assinaturas não podem ser alteradas.")
        super().save(*args, **kwargs)

    def eh_valida(self) -> bool:
        """Confere se o texto atual do contrato é o mesmo que foi assinado."""
        return self.hash_documento == self.contrato.calcular_hash()
