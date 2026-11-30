"""Regras de negócio de contas: cadastro de prestadores e organizações."""

from django.db import transaction

from .models import MembroOrganizacao, Organizacao, PapelMembro, TipoUsuario, Usuario


@transaction.atomic
def cadastrar_prestador(
    *, nome_completo: str, email: str, senha: str, nome_organizacao: str, slug: str
) -> Usuario:
    """Cria um prestador junto com a sua organização, como dono.

    Args:
        nome_completo: Nome do prestador.
        email: E-mail de login.
        senha: Senha (já validada pelo formulário).
        nome_organizacao: Nome da empresa/freelancer.
        slug: Endereço do portal (``/portal/<slug>/``).

    Returns:
        O ``Usuario`` criado.
    """
    usuario = Usuario.objects.create_user(
        email=email, password=senha, nome_completo=nome_completo, tipo=TipoUsuario.PRESTADOR
    )
    organizacao = Organizacao.objects.create(nome=nome_organizacao, slug=slug)
    MembroOrganizacao.objects.create(
        usuario=usuario, organizacao=organizacao, papel=PapelMembro.DONO
    )
    return usuario
