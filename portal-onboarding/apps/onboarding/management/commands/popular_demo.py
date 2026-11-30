"""Comando ``popular_demo``: cria dados de demonstração.

Exemplo::

    python manage.py popular_demo            # cria se ainda não existir
    python manage.py popular_demo --recriar  # apaga e recria a demonstração

Credenciais criadas:

* prestador: ``demo@portal.local`` / ``demo12345``
* cliente:   ``cliente@portal.local`` / ``demo12345``
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.clientes.models import Cliente
from apps.clientes.services import aceitar_convite, convidar_cliente
from apps.contas.models import Organizacao, Usuario
from apps.contas.services import cadastrar_prestador
from apps.contratos.models import AssinaturaContrato, ModeloContrato
from apps.formularios.models import CampoFormulario, Formulario, TipoCampo
from apps.lembretes.models import GatilhoLembrete, RegraLembrete
from apps.onboarding.models import ItemModeloChecklist, ModeloChecklist, TipoItem, TipoServico
from apps.onboarding.services import criar_onboarding

SLUG = "aurora"
SENHA = "demo12345"

CONTRATO = """CONTRATO DE PRESTAÇÃO DE SERVIÇOS

CONTRATANTE: {{cliente.nome}} ({{cliente.empresa}}), e-mail {{cliente.email}}.
CONTRATADA: {{organizacao.nome}}.

1. OBJETO. A CONTRATADA prestará o serviço de {{servico.nome}}, conforme briefing \
preenchido pelo CONTRATANTE no portal de onboarding.

2. PRAZO. O projeto tem início após a conclusão do onboarding, com entrega prevista \
para {{onboarding.prazo_final}}.

3. OBRIGAÇÕES DO CONTRATANTE. Fornecer os materiais solicitados no checklist dentro \
dos prazos indicados.

4. ACEITE. Este contrato é aceito por assinatura eletrônica simples, registrada \
com data, hora, IP e código de verificação do documento.

Data: {{data}}
"""


class Command(BaseCommand):
    """Cria uma organização de demonstração com clientes e onboardings."""

    help = "Cria dados de demonstração (prestador, clientes, checklists e onboardings)."

    def add_arguments(self, parser):
        """Opção para apagar e recriar a demonstração."""
        parser.add_argument(
            "--recriar", action="store_true", help="Apaga a demonstração existente e recria."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        """Cria os dados de demonstração."""
        if Organizacao.objects.filter(slug=SLUG).exists():
            if not options["recriar"]:
                self.stdout.write(
                    self.style.WARNING("A demonstração já existe. Use --recriar para recriar.")
                )
                return
            self._apagar()

        prestador = cadastrar_prestador(
            nome_completo="Ana Prestadora",
            email="demo@portal.local",
            senha=SENHA,
            nome_organizacao="Estúdio Aurora",
            slug=SLUG,
        )
        org = prestador.organizacao_atual
        org.cor_primaria, org.cor_secundaria = "#7C3AED", "#F59E0B"
        org.save()

        briefing = self._formulario(org)
        contrato = ModeloContrato.objects.create(
            organizacao=org, titulo="Contrato padrão de prestação de serviços", corpo=CONTRATO
        )
        site = self._checklist_site(org, briefing, contrato)
        self._checklist_social(org, briefing, contrato)
        self._regras(org)

        # Cliente com acesso e onboarding em andamento (com uma tarefa atrasada)
        maria = Cliente.objects.create(
            organizacao=org,
            nome="Maria Oliveira",
            empresa="Padaria Pão Dourado",
            email="cliente@portal.local",
            telefone="(11) 99999-0000",
        )
        aceitar_convite(convidar_cliente(maria), nome_completo="Maria Oliveira", senha=SENHA)
        maria.refresh_from_db()  # carrega o usuário criado pelo aceite do convite
        onboarding = criar_onboarding(
            cliente=maria,
            modelo=site,
            criado_por=prestador,
            prazo_final=timezone.localdate() + timedelta(days=30),
        )
        primeira = onboarding.tarefas.first()
        primeira.prazo = timezone.localdate() - timedelta(days=2)
        primeira.save()
        onboarding.tarefas.filter(tipo=TipoItem.TAREFA).first().concluir(maria.usuario)

        # Cliente que ainda não aceitou o convite
        joao = Cliente.objects.create(
            organizacao=org, nome="João Santos", empresa="Oficina Santos", email="joao@exemplo.com"
        )
        convidar_cliente(joao)
        criar_onboarding(cliente=joao, modelo=site, criado_por=prestador)

        self.stdout.write(self.style.SUCCESS("Demonstração criada!"))
        self.stdout.write(f"  Prestador: demo@portal.local / {SENHA}  -> /painel/")
        self.stdout.write(f"  Cliente:   cliente@portal.local / {SENHA}  -> /portal/{SLUG}/")

    def _apagar(self):
        """Remove a organização de demonstração e os usuários criados por ela."""
        org = Organizacao.objects.get(slug=SLUG)
        usuarios = list(
            Usuario.objects.filter(membros__organizacao=org).values_list("pk", flat=True)
        ) + list(org.clientes.exclude(usuario=None).values_list("usuario_id", flat=True))
        # Assinaturas protegem os contratos (trilha de auditoria); na demo podem sair.
        AssinaturaContrato.objects.filter(contrato__modelo__organizacao=org).delete()
        org.onboardings.all().delete()
        org.clientes.all().delete()
        org.tipos_servico.all().delete()
        org.delete()
        Usuario.objects.filter(pk__in=usuarios).delete()

    def _formulario(self, org):
        """Cria o formulário de briefing."""
        form = Formulario.objects.create(
            organizacao=org,
            titulo="Briefing do projeto",
            descricao="Conte um pouco sobre o seu negócio para começarmos.",
        )
        campos = [
            ("Qual é o principal objetivo do projeto?", TipoCampo.TEXTO_LONGO, True, []),
            ("Público-alvo", TipoCampo.TEXTO, True, []),
            ("Site ou rede social de referência", TipoCampo.TEXTO, False, []),
            (
                "Tom de comunicação",
                TipoCampo.ESCOLHA,
                True,
                ["Formal", "Descontraído", "Técnico"],
            ),
            (
                "Canais de interesse",
                TipoCampo.MULTIPLA_ESCOLHA,
                False,
                ["Instagram", "Facebook", "LinkedIn", "TikTok"],
            ),
            ("Data desejada de lançamento", TipoCampo.DATA, False, []),
        ]
        for ordem, (rotulo, tipo, obrigatorio, opcoes) in enumerate(campos, start=1):
            CampoFormulario.objects.create(
                formulario=form,
                rotulo=rotulo,
                tipo=tipo,
                obrigatorio=obrigatorio,
                opcoes=opcoes,
                ordem=ordem * 10,
            )
        return form

    def _checklist_site(self, org, briefing, contrato):
        """Cria o serviço "Criação de site" com o seu checklist."""
        servico = TipoServico.objects.create(
            organizacao=org, nome="Criação de site", descricao="Site institucional responsivo."
        )
        modelo = ModeloChecklist.objects.create(tipo_servico=servico, nome="Site institucional")
        itens = [
            ("Enviar logo e identidade visual", TipoItem.UPLOAD, 3, True, {}),
            ("Preencher o briefing", TipoItem.FORMULARIO, 5, True, {"formulario": briefing}),
            ("Assinar o contrato", TipoItem.CONTRATO, 7, True, {"modelo_contrato": contrato}),
            ("Enviar textos e fotos do site", TipoItem.UPLOAD, 10, True, {}),
            ("Agendar reunião de kickoff", TipoItem.TAREFA, 7, False, {}),
        ]
        self._itens(modelo, itens)
        return modelo

    def _checklist_social(self, org, briefing, contrato):
        """Cria o serviço "Gestão de redes sociais" com o seu checklist."""
        servico = TipoServico.objects.create(organizacao=org, nome="Gestão de redes sociais")
        modelo = ModeloChecklist.objects.create(tipo_servico=servico, nome="Plano mensal")
        itens = [
            ("Preencher o briefing", TipoItem.FORMULARIO, 3, True, {"formulario": briefing}),
            ("Assinar o contrato", TipoItem.CONTRATO, 5, True, {"modelo_contrato": contrato}),
            ("Conceder acesso às contas", TipoItem.TAREFA, 5, True, {}),
            ("Enviar fotos dos produtos", TipoItem.UPLOAD, 10, False, {}),
        ]
        self._itens(modelo, itens)

    def _itens(self, modelo, itens):
        """Cria os itens de um modelo de checklist."""
        for ordem, (titulo, tipo, prazo, obrigatorio, extra) in enumerate(itens, start=1):
            ItemModeloChecklist.objects.create(
                modelo=modelo,
                titulo=titulo,
                tipo_item=tipo,
                ordem=ordem * 10,
                prazo_dias=prazo,
                obrigatorio=obrigatorio,
                **extra,
            )

    def _regras(self, org):
        """Cria as três regras de lembrete sugeridas."""
        regras = [
            ("Prazo em até 2 dias", GatilhoLembrete.PRAZO_PROXIMO, 2),
            ("Prazo vencido", GatilhoLembrete.PRAZO_VENCIDO, 0),
            ("Cliente inativo há 5 dias", GatilhoLembrete.INATIVIDADE, 5),
        ]
        for nome, gatilho, dias in regras:
            RegraLembrete.objects.create(organizacao=org, nome=nome, gatilho=gatilho, dias=dias)
