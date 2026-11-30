"""Models de contas: usuário, organização (hub da marca) e membros."""

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

validar_cor_hex = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Informe uma cor no formato hexadecimal #RRGGBB.",
)


class TipoUsuario(models.TextChoices):
    """Perfil do usuário no sistema."""

    PRESTADOR = "PRESTADOR", "Prestador de serviço"
    CLIENTE = "CLIENTE", "Cliente"


class PapelMembro(models.TextChoices):
    """Papel de um usuário dentro de uma organização."""

    DONO = "DONO", "Dono"
    MEMBRO = "MEMBRO", "Membro"


class UsuarioManager(BaseUserManager):
    """Manager que usa o e-mail como identificador de login."""

    use_in_migrations = True

    def _criar(self, email, password, **campos):
        """Cria e salva um usuário com o e-mail normalizado."""
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        usuario = self.model(email=self.normalize_email(email).lower(), **campos)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **campos):
        """Cria um usuário comum."""
        campos.setdefault("is_staff", False)
        campos.setdefault("is_superuser", False)
        return self._criar(email, password, **campos)

    def create_superuser(self, email, password=None, **campos):
        """Cria um superusuário com acesso ao admin."""
        campos.setdefault("is_staff", True)
        campos.setdefault("is_superuser", True)
        campos.setdefault("tipo", TipoUsuario.PRESTADOR)
        return self._criar(email, password, **campos)


class Usuario(AbstractUser):
    """Usuário do sistema, prestador ou cliente, autenticado pelo e-mail."""

    username = None
    first_name = None
    last_name = None
    email = models.EmailField("e-mail", unique=True)
    nome_completo = models.CharField("nome completo", max_length=150)
    tipo = models.CharField(
        "tipo", max_length=10, choices=TipoUsuario.choices, default=TipoUsuario.PRESTADOR
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome_completo"]

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"

    def __str__(self) -> str:
        return self.nome_completo or self.email

    def get_full_name(self) -> str:
        """Retorna o nome completo (usado pelo admin do Django)."""
        return self.nome_completo

    def get_short_name(self) -> str:
        """Retorna o primeiro nome."""
        return (self.nome_completo or self.email).split()[0]

    def eh_prestador(self) -> bool:
        """Indica se o usuário é um prestador de serviço."""
        return self.tipo == TipoUsuario.PRESTADOR

    def eh_cliente(self) -> bool:
        """Indica se o usuário é um cliente."""
        return self.tipo == TipoUsuario.CLIENTE

    @property
    def organizacao_atual(self):
        """Organização em que o prestador atua (a primeira em que é membro)."""
        membro = self.membros.select_related("organizacao").order_by("adicionado_em").first()
        return membro.organizacao if membro else None


class Organizacao(models.Model):
    """Empresa ou freelancer prestador de serviços: o "hub da marca".

    O logo e as cores são aplicados ao portal do cliente e aos e-mails.
    """

    nome = models.CharField("nome", max_length=120)
    slug = models.SlugField("endereço do portal", max_length=60, unique=True)
    logo = models.ImageField("logo", upload_to="logos/", blank=True)
    cor_primaria = models.CharField(
        "cor primária", max_length=7, default="#4F46E5", validators=[validar_cor_hex]
    )
    cor_secundaria = models.CharField(
        "cor secundária", max_length=7, default="#0EA5E9", validators=[validar_cor_hex]
    )
    nome_remetente_email = models.CharField(
        "nome do remetente nos e-mails", max_length=120, blank=True
    )
    criada_em = models.DateTimeField("criada em", auto_now_add=True)

    class Meta:
        verbose_name = "organização"
        verbose_name_plural = "organizações"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome

    def url_portal(self) -> str:
        """Caminho do portal do cliente desta organização."""
        return reverse("portal:inicio", kwargs={"slug": self.slug})

    @property
    def remetente(self) -> str:
        """Nome exibido como remetente nos e-mails enviados aos clientes."""
        return self.nome_remetente_email or self.nome


class MembroOrganizacao(models.Model):
    """Vínculo entre um usuário prestador e uma organização."""

    usuario = models.ForeignKey(
        Usuario, on_delete=models.CASCADE, related_name="membros", verbose_name="usuário"
    )
    organizacao = models.ForeignKey(
        Organizacao, on_delete=models.CASCADE, related_name="membros", verbose_name="organização"
    )
    papel = models.CharField(
        "papel", max_length=10, choices=PapelMembro.choices, default=PapelMembro.MEMBRO
    )
    adicionado_em = models.DateTimeField("adicionado em", auto_now_add=True)

    class Meta:
        verbose_name = "membro da organização"
        verbose_name_plural = "membros da organização"
        constraints = [
            models.UniqueConstraint(fields=["usuario", "organizacao"], name="membro_unico"),
        ]

    def __str__(self) -> str:
        return f"{self.usuario} em {self.organizacao} ({self.get_papel_display()})"
