"""Models de clientes e convites de acesso ao portal."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Cliente(models.Model):
    """Cliente de uma organização.

    O acesso ao portal (``usuario``) só é criado quando o cliente aceita o
    convite enviado por e-mail.
    """

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="clientes",
        verbose_name="organização",
    )
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cliente",
        verbose_name="usuário de acesso",
    )
    nome = models.CharField("nome", max_length=150)
    empresa = models.CharField("empresa", max_length=150, blank=True)
    email = models.EmailField("e-mail")
    telefone = models.CharField("telefone", max_length=30, blank=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["organizacao", "email"], name="cliente_email_unico_por_organizacao"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.empresa})" if self.empresa else self.nome

    def tem_acesso(self) -> bool:
        """Indica se o cliente já aceitou o convite e tem login."""
        return self.usuario_id is not None

    def convite_pendente(self):
        """Retorna o convite válido mais recente, se houver."""
        return next((c for c in self.convites.all() if c.esta_valido()), None)


def _gerar_token() -> str:
    """Gera um token aleatório seguro para o link do convite."""
    return secrets.token_urlsafe(32)


def _expiracao_padrao():
    """Data de expiração padrão de um convite."""
    return timezone.now() + timedelta(days=settings.CONVITE_VALIDADE_DIAS)


class Convite(models.Model):
    """Convite (link mágico) enviado por e-mail para o cliente criar o acesso."""

    cliente = models.ForeignKey(
        Cliente, on_delete=models.CASCADE, related_name="convites", verbose_name="cliente"
    )
    token = models.CharField("token", max_length=64, unique=True, default=_gerar_token)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    expira_em = models.DateTimeField("expira em", default=_expiracao_padrao)
    usado_em = models.DateTimeField("usado em", null=True, blank=True)

    class Meta:
        verbose_name = "convite"
        verbose_name_plural = "convites"
        ordering = ["-criado_em"]

    def __str__(self) -> str:
        return f"Convite para {self.cliente}"

    def get_absolute_url(self) -> str:
        """Caminho do link de aceite do convite."""
        return reverse("contas:aceitar_convite", kwargs={"token": self.token})

    def esta_valido(self) -> bool:
        """Indica se o convite ainda pode ser usado."""
        return self.usado_em is None and timezone.now() < self.expira_em

    def marcar_como_usado(self) -> None:
        """Registra o uso do convite, impedindo reutilização."""
        self.usado_em = timezone.now()
        self.save(update_fields=["usado_em"])
