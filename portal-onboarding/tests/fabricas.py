"""Fábricas (factory-boy) para montar cenários de teste."""

import factory

from apps.clientes.models import Cliente
from apps.contas.models import MembroOrganizacao, Organizacao, PapelMembro, TipoUsuario, Usuario
from apps.contratos.models import ModeloContrato
from apps.formularios.models import CampoFormulario, Formulario, TipoCampo
from apps.lembretes.models import GatilhoLembrete, RegraLembrete
from apps.onboarding.models import ItemModeloChecklist, ModeloChecklist, TipoItem, TipoServico


class UsuarioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Usuario
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"usuario{n}@exemplo.com")
    nome_completo = factory.Faker("name", locale="pt_BR")
    tipo = TipoUsuario.PRESTADOR
    password = factory.PostGenerationMethodCall("set_password", "senha-segura-123")

    @factory.post_generation
    def salvar(obj, create, extracted, **kwargs):
        if create:
            obj.save()


class OrganizacaoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Organizacao

    nome = factory.Sequence(lambda n: f"Agência {n}")
    slug = factory.Sequence(lambda n: f"agencia-{n}")


class MembroFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = MembroOrganizacao

    usuario = factory.SubFactory(UsuarioFactory)
    organizacao = factory.SubFactory(OrganizacaoFactory)
    papel = PapelMembro.DONO


class ClienteFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Cliente

    organizacao = factory.SubFactory(OrganizacaoFactory)
    nome = factory.Faker("name", locale="pt_BR")
    empresa = "Padaria Pão Quente"
    email = factory.Sequence(lambda n: f"cliente{n}@exemplo.com")


class TipoServicoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = TipoServico

    organizacao = factory.SubFactory(OrganizacaoFactory)
    nome = "Criação de site"


class ModeloChecklistFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ModeloChecklist

    tipo_servico = factory.SubFactory(TipoServicoFactory)
    nome = "Padrão"


class FormularioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Formulario

    organizacao = factory.SubFactory(OrganizacaoFactory)
    titulo = "Briefing"


class CampoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = CampoFormulario

    formulario = factory.SubFactory(FormularioFactory)
    rotulo = factory.Sequence(lambda n: f"Pergunta {n}")
    tipo = TipoCampo.TEXTO
    ordem = factory.Sequence(lambda n: n)


class ModeloContratoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ModeloContrato

    organizacao = factory.SubFactory(OrganizacaoFactory)
    titulo = "Contrato de prestação de serviços"
    corpo = (
        "Contratante: {{cliente.nome}}\nContratada: {{organizacao.nome}}\nServiço: {{servico.nome}}"
    )


class ItemFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ItemModeloChecklist

    modelo = factory.SubFactory(ModeloChecklistFactory)
    titulo = factory.Sequence(lambda n: f"Item {n}")
    tipo_item = TipoItem.TAREFA
    ordem = factory.Sequence(lambda n: n)


class RegraFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = RegraLembrete

    organizacao = factory.SubFactory(OrganizacaoFactory)
    nome = "Prazo vencido"
    gatilho = GatilhoLembrete.PRAZO_VENCIDO
    dias = 0
    intervalo_reenvio_dias = 2
    max_envios = 3
