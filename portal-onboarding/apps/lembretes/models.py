"""Models de regras de lembrete e do histórico de lembretes enviados."""

from datetime import timedelta

from django.db import models
from django.db.models import Count, Max, Q
from django.utils import timezone


class GatilhoLembrete(models.TextChoices):
    """Situação que dispara o lembrete."""

    PRAZO_PROXIMO = "PRAZO_PROXIMO", "Prazo próximo"
    PRAZO_VENCIDO = "PRAZO_VENCIDO", "Prazo vencido"
    INATIVIDADE = "INATIVIDADE", "Inatividade do cliente"


class RegraLembrete(models.Model):
    """Regra que define quando enviar lembretes automáticos ao cliente.

    O significado de ``dias`` depende do gatilho:

    * ``PRAZO_PROXIMO``: faltam até ``dias`` dias para o prazo da tarefa;
    * ``PRAZO_VENCIDO``: o prazo venceu há pelo menos ``dias`` dias;
    * ``INATIVIDADE``: o cliente não interage há pelo menos ``dias`` dias.
    """

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="regras_lembrete",
        verbose_name="organização",
    )
    nome = models.CharField("nome", max_length=120)
    gatilho = models.CharField("gatilho", max_length=15, choices=GatilhoLembrete.choices)
    dias = models.PositiveIntegerField("dias", default=2)
    intervalo_reenvio_dias = models.PositiveIntegerField(
        "reenviar a cada (dias)", default=2, help_text="Intervalo mínimo entre dois envios."
    )
    max_envios = models.PositiveIntegerField(
        "máximo de envios", default=3, help_text="Por tarefa, nesta regra."
    )
    ativo = models.BooleanField("ativa", default=True)

    class Meta:
        verbose_name = "regra de lembrete"
        verbose_name_plural = "regras de lembrete"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome

    def tarefas_alvo(self):
        """Tarefas que devem receber um lembrete agora, segundo esta regra.

        Considera o gatilho, o limite de envios (``max_envios``) e o intervalo
        mínimo desde o último envio (``intervalo_reenvio_dias``).

        Returns:
            QuerySet de ``Tarefa`` anotado com ``envios`` (quantidade de
            lembretes já enviados por esta regra).
        """
        from apps.onboarding.models import Tarefa

        agora = timezone.now()
        hoje = timezone.localdate()
        tarefas = Tarefa.objects.pendentes().filter(
            onboarding__organizacao=self.organizacao,
            onboarding__cliente__usuario__isnull=False,  # só quem já tem acesso ao portal
        )
        match self.gatilho:
            case GatilhoLembrete.PRAZO_PROXIMO:
                limite_prazo = hoje + timedelta(days=self.dias)
                tarefas = tarefas.filter(prazo__gte=hoje, prazo__lte=limite_prazo)
            case GatilhoLembrete.PRAZO_VENCIDO:
                tarefas = tarefas.filter(prazo__lte=hoje - timedelta(days=self.dias))
            case GatilhoLembrete.INATIVIDADE:
                tarefas = tarefas.filter(
                    onboarding__ultima_atividade_em__lte=agora - timedelta(days=self.dias)
                )

        envios_da_regra = Q(lembretes__regra=self)
        tarefas = tarefas.annotate(
            envios=Count("lembretes", filter=envios_da_regra),
            ultimo_envio=Max("lembretes__enviado_em", filter=envios_da_regra),
        ).filter(envios__lt=self.max_envios)
        limite = agora - timedelta(days=self.intervalo_reenvio_dias)
        return tarefas.filter(Q(ultimo_envio__isnull=True) | Q(ultimo_envio__lte=limite))


class LembreteEnviado(models.Model):
    """Registro de um lembrete enviado (histórico e garantia de idempotência).

    A restrição de unicidade ``(regra, tarefa, numero_envio)`` impede que dois
    workers enviem o mesmo lembrete quando houver várias réplicas.
    """

    regra = models.ForeignKey(
        RegraLembrete, on_delete=models.CASCADE, related_name="historico", verbose_name="regra"
    )
    tarefa = models.ForeignKey(
        "onboarding.Tarefa",
        on_delete=models.CASCADE,
        related_name="lembretes",
        verbose_name="tarefa",
    )
    destinatario = models.EmailField("destinatário")
    enviado_em = models.DateTimeField("enviado em", default=timezone.now)
    numero_envio = models.PositiveIntegerField("número do envio")

    class Meta:
        verbose_name = "lembrete enviado"
        verbose_name_plural = "lembretes enviados"
        ordering = ["-enviado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["regra", "tarefa", "numero_envio"], name="lembrete_envio_unico"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.regra} → {self.destinatario} ({self.numero_envio}º envio)"
