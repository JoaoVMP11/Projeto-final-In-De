"""Models do onboarding: configuração (serviços e checklists) e execução.

Configuração (feita pelo prestador): ``TipoServico`` → ``ModeloChecklist`` →
``ItemModeloChecklist``.

Execução: ao criar um ``Onboarding``, cada item do modelo vira uma ``Tarefa``
(cópia dos dados do item), de modo que editar o modelo depois não altera
onboardings em andamento.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone


class TipoItem(models.TextChoices):
    """O que o cliente precisa fazer em uma tarefa."""

    UPLOAD = "UPLOAD", "Enviar arquivos"
    FORMULARIO = "FORMULARIO", "Preencher formulário"
    CONTRATO = "CONTRATO", "Assinar contrato"
    TAREFA = "TAREFA", "Tarefa simples"


class StatusOnboarding(models.TextChoices):
    """Situação de um onboarding."""

    RASCUNHO = "RASCUNHO", "Rascunho"
    EM_ANDAMENTO = "EM_ANDAMENTO", "Em andamento"
    CONCLUIDO = "CONCLUIDO", "Concluído"
    CANCELADO = "CANCELADO", "Cancelado"


class StatusTarefa(models.TextChoices):
    """Situação de uma tarefa do checklist."""

    PENDENTE = "PENDENTE", "Pendente"
    EM_ANDAMENTO = "EM_ANDAMENTO", "Em andamento"
    CONCLUIDA = "CONCLUIDA", "Concluída"
    ATRASADA = "ATRASADA", "Atrasada"


class TipoServico(models.Model):
    """Serviço oferecido pela organização (ex.: "Criação de site")."""

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="tipos_servico",
        verbose_name="organização",
    )
    nome = models.CharField("nome", max_length=120)
    descricao = models.TextField("descrição", blank=True)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "tipo de serviço"
        verbose_name_plural = "tipos de serviço"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome


class ModeloChecklist(models.Model):
    """Modelo de checklist de um tipo de serviço."""

    tipo_servico = models.ForeignKey(
        TipoServico,
        on_delete=models.CASCADE,
        related_name="modelos_checklist",
        verbose_name="tipo de serviço",
    )
    nome = models.CharField("nome", max_length=120)
    descricao = models.TextField("descrição", blank=True)

    class Meta:
        verbose_name = "modelo de checklist"
        verbose_name_plural = "modelos de checklist"
        ordering = ["nome"]

    def __str__(self) -> str:
        return f"{self.tipo_servico} - {self.nome}"


class ItemModeloChecklist(models.Model):
    """Passo de um modelo de checklist."""

    modelo = models.ForeignKey(
        ModeloChecklist, on_delete=models.CASCADE, related_name="itens", verbose_name="modelo"
    )
    titulo = models.CharField("título", max_length=150)
    descricao = models.TextField("descrição", blank=True)
    tipo_item = models.CharField(
        "tipo", max_length=12, choices=TipoItem.choices, default=TipoItem.TAREFA
    )
    ordem = models.PositiveIntegerField("ordem", default=0)
    prazo_dias = models.PositiveIntegerField(
        "prazo (dias)",
        null=True,
        blank=True,
        help_text="Dias após o início do onboarding. Deixe vazio para sem prazo.",
    )
    obrigatorio = models.BooleanField("obrigatório", default=True)
    formulario = models.ForeignKey(
        "formularios.Formulario",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="itens_checklist",
        verbose_name="formulário",
    )
    modelo_contrato = models.ForeignKey(
        "contratos.ModeloContrato",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="itens_checklist",
        verbose_name="modelo de contrato",
    )

    class Meta:
        verbose_name = "item do checklist"
        verbose_name_plural = "itens do checklist"
        ordering = ["ordem", "pk"]

    def __str__(self) -> str:
        return self.titulo

    def clean(self) -> None:
        """Exige o formulário ou o modelo de contrato conforme o tipo do item."""
        if self.tipo_item == TipoItem.FORMULARIO and not self.formulario_id:
            raise ValidationError({"formulario": "Selecione o formulário a ser preenchido."})
        if self.tipo_item == TipoItem.CONTRATO and not self.modelo_contrato_id:
            raise ValidationError({"modelo_contrato": "Selecione o modelo de contrato."})


class Onboarding(models.Model):
    """Processo de onboarding de um cliente para um tipo de serviço."""

    organizacao = models.ForeignKey(
        "contas.Organizacao",
        on_delete=models.CASCADE,
        related_name="onboardings",
        verbose_name="organização",
    )
    cliente = models.ForeignKey(
        "clientes.Cliente",
        on_delete=models.CASCADE,
        related_name="onboardings",
        verbose_name="cliente",
    )
    tipo_servico = models.ForeignKey(
        TipoServico,
        on_delete=models.PROTECT,
        related_name="onboardings",
        verbose_name="tipo de serviço",
    )
    status = models.CharField(
        "status",
        max_length=12,
        choices=StatusOnboarding.choices,
        default=StatusOnboarding.EM_ANDAMENTO,
    )
    iniciado_em = models.DateTimeField("iniciado em", default=timezone.now)
    prazo_final = models.DateField("prazo final", null=True, blank=True)
    ultima_atividade_em = models.DateTimeField("última atividade do cliente", default=timezone.now)
    concluido_em = models.DateTimeField("concluído em", null=True, blank=True)

    class Meta:
        verbose_name = "onboarding"
        verbose_name_plural = "onboardings"
        ordering = ["-iniciado_em"]

    def __str__(self) -> str:
        return f"{self.cliente} - {self.tipo_servico}"

    def get_absolute_url(self) -> str:
        """Página do onboarding no painel do prestador."""
        return reverse("painel:onboarding_detalhe", kwargs={"pk": self.pk})

    def progresso(self) -> int:
        """Percentual (0 a 100) de tarefas concluídas."""
        tarefas = list(self.tarefas.all())
        if not tarefas:
            return 0
        concluidas = sum(1 for t in tarefas if t.status == StatusTarefa.CONCLUIDA)
        return round(100 * concluidas / len(tarefas))

    def tarefas_pendentes(self):
        """Tarefas ainda não concluídas, na ordem do checklist."""
        return self.tarefas.exclude(status=StatusTarefa.CONCLUIDA)

    def registrar_atividade(self, ator, acao: str, detalhes: dict | None = None):
        """Adiciona um evento à linha do tempo do onboarding.

        Ações do próprio cliente renovam ``ultima_atividade_em``, usada pelos
        lembretes por inatividade.

        Args:
            ator: Usuário que realizou a ação (``None`` para o sistema).
            acao: Descrição curta da ação.
            detalhes: Dados adicionais (JSON).

        Returns:
            O ``RegistroAtividade`` criado.
        """
        registro = RegistroAtividade.objects.create(
            onboarding=self, ator=ator, acao=acao, detalhes=detalhes or {}
        )
        if ator is not None and ator.eh_cliente():
            self.ultima_atividade_em = registro.criado_em
            self.save(update_fields=["ultima_atividade_em"])
        return registro

    def atualizar_conclusao(self, ator=None) -> bool:
        """Conclui o onboarding quando todas as tarefas obrigatórias estão concluídas.

        Returns:
            ``True`` se o onboarding foi concluído nesta chamada.
        """
        if self.status != StatusOnboarding.EM_ANDAMENTO:
            return False
        faltam = self.tarefas.filter(obrigatoria=True).exclude(status=StatusTarefa.CONCLUIDA)
        if faltam.exists():
            return False
        self.status = StatusOnboarding.CONCLUIDO
        self.concluido_em = timezone.now()
        self.save(update_fields=["status", "concluido_em"])
        self.registrar_atividade(ator, "onboarding concluído")
        return True

    @property
    def ativo(self) -> bool:
        """Indica se o onboarding está em andamento."""
        return self.status == StatusOnboarding.EM_ANDAMENTO


class TarefaQuerySet(models.QuerySet):
    """Consultas reutilizáveis sobre tarefas."""

    def pendentes(self):
        """Tarefas não concluídas de onboardings em andamento."""
        return self.exclude(status=StatusTarefa.CONCLUIDA).filter(
            onboarding__status=StatusOnboarding.EM_ANDAMENTO
        )

    def atrasadas(self):
        """Tarefas pendentes cujo prazo já passou."""
        return self.pendentes().filter(prazo__lt=timezone.localdate())


class Tarefa(models.Model):
    """Passo do checklist de um onboarding, copiado de um item do modelo."""

    onboarding = models.ForeignKey(
        Onboarding, on_delete=models.CASCADE, related_name="tarefas", verbose_name="onboarding"
    )
    item_origem = models.ForeignKey(
        ItemModeloChecklist,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="tarefas",
        verbose_name="item de origem",
    )
    titulo = models.CharField("título", max_length=150)
    descricao = models.TextField("descrição", blank=True)
    tipo = models.CharField("tipo", max_length=12, choices=TipoItem.choices)
    ordem = models.PositiveIntegerField("ordem", default=0)
    obrigatoria = models.BooleanField("obrigatória", default=True)
    prazo = models.DateField("prazo", null=True, blank=True)
    status = models.CharField(
        "status", max_length=12, choices=StatusTarefa.choices, default=StatusTarefa.PENDENTE
    )
    concluida_em = models.DateTimeField("concluída em", null=True, blank=True)

    objects = TarefaQuerySet.as_manager()

    class Meta:
        verbose_name = "tarefa"
        verbose_name_plural = "tarefas"
        ordering = ["ordem", "pk"]

    def __str__(self) -> str:
        return self.titulo

    @property
    def concluida(self) -> bool:
        """Indica se a tarefa foi concluída."""
        return self.status == StatusTarefa.CONCLUIDA

    @property
    def formulario(self):
        """Formulário a ser preenchido (apenas tarefas do tipo FORMULARIO)."""
        if self.tipo == TipoItem.FORMULARIO and self.item_origem_id:
            return self.item_origem.formulario
        return None

    def esta_atrasada(self) -> bool:
        """Indica se o prazo passou e a tarefa não foi concluída."""
        return not self.concluida and self.prazo is not None and self.prazo < timezone.localdate()

    @transaction.atomic
    def concluir(self, usuario, acao: str = "tarefa concluída") -> None:
        """Marca a tarefa como concluída e registra a atividade.

        Se todas as tarefas obrigatórias estiverem concluídas, o onboarding é
        concluído automaticamente.

        Args:
            usuario: Quem concluiu a tarefa (cliente ou prestador).
            acao: Texto registrado na linha do tempo.
        """
        if self.concluida:
            return
        self.status = StatusTarefa.CONCLUIDA
        self.concluida_em = timezone.now()
        self.save(update_fields=["status", "concluida_em"])
        self.onboarding.registrar_atividade(usuario, acao, {"tarefa": self.titulo})
        self.onboarding.atualizar_conclusao(usuario)

    def reabrir(self, usuario) -> None:
        """Volta a tarefa para pendente (ex.: arquivo enviado estava errado)."""
        if not self.concluida:
            return
        self.status = StatusTarefa.ATRASADA if self._prazo_vencido() else StatusTarefa.PENDENTE
        self.concluida_em = None
        self.save(update_fields=["status", "concluida_em"])
        self.onboarding.registrar_atividade(usuario, "tarefa reaberta", {"tarefa": self.titulo})

    def _prazo_vencido(self) -> bool:
        """Indica se o prazo já passou, independentemente do status."""
        return self.prazo is not None and self.prazo < timezone.localdate()


class RegistroAtividade(models.Model):
    """Evento da linha do tempo de um onboarding."""

    onboarding = models.ForeignKey(
        Onboarding,
        on_delete=models.CASCADE,
        related_name="atividades",
        verbose_name="onboarding",
    )
    ator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="atividades",
        verbose_name="ator",
    )
    acao = models.CharField("ação", max_length=150)
    detalhes = models.JSONField("detalhes", default=dict, blank=True)
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "registro de atividade"
        verbose_name_plural = "registros de atividade"
        ordering = ["-criado_em", "-pk"]

    def __str__(self) -> str:
        return f"{self.criado_em:%d/%m/%Y %H:%M} - {self.acao}"
