from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.utils import timezone
from django.contrib.auth.models import AbstractUser
from django.db import models


class UsuarioReal(AbstractUser):
    nome_completo = models.CharField(max_length=150, blank=True)  # opcional
    email = models.EmailField(unique=True)
    telefone = models.CharField(max_length=20, blank=True)
    data_nascimento = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    data_cadastro = models.DateTimeField(auto_now_add=True)
    sexo = models.CharField(max_length=10, choices=[("M", "Masculino"), ("F", "Feminino"), ("O", "Outro")], blank=True)
    cadastro_completo = models.BooleanField(default=False)

    def __str__(self):
        return self.nome_completo or self.username


class Categoria(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    icone_imagem = models.ImageField(blank=True, null=True, upload_to="categorias/")

    def __str__(self):
        return self.nome

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["nome"]

    @property
    def contador_ofertas(self):
        agora = timezone.now()
        return self.ofertas.filter(data_inicio__lte=agora, data_fim__gte=agora).count()


class LojaParceira(models.Model):
    nome = models.CharField(max_length=100, unique=True)
    logo_imagem = models.ImageField(blank=True, null=True, upload_to="lojas/")
    verificado = models.BooleanField(default=True)

    def __str__(self):
        return self.nome

    class Meta: 
        verbose_name = "Loja Parceira"
        verbose_name_plural = "Lojas Parceiras"
        ordering = ["nome"]

    @property
    def contador_ofertas(self):
        agora = timezone.now()
        return self.ofertas.filter(data_inicio__lte=agora, data_fim__gte=agora).count()

    @property
    def contador_cupons(self):
        agora = timezone.now()
        return self.cupons.filter(ativo=True, data_validade__gte=agora).count()


class Cupom(models.Model):
    loja = models.ForeignKey(
        LojaParceira,
        on_delete=models.CASCADE,
        related_name="cupons",
    )
    codigo = models.CharField(max_length=20, unique=True)
    descricao = models.TextField()
    data_validade = models.DateTimeField()
    desconto = models.DecimalField(max_digits=5, decimal_places=2)
    ativo = models.BooleanField(default=True)

    def __str__(self):
        return self.codigo

    class Meta:
        verbose_name = "Cupom"
        verbose_name_plural = "Cupons"
        ordering = ["-data_validade"]

    def quantidade_usos(self):
        return ClickCupom.objects.filter(cupom=self).count()

    @property
    def esta_disponivel(self):
        """True se o cupom está ativo e ainda dentro da validade."""
        return self.ativo and self.data_validade >= timezone.now()


class DescontoCalculadoMixin(models.Model):
    preco_atual = models.DecimalField(max_digits=10, decimal_places=2)
    preco_anterior = models.DecimalField(max_digits=10, decimal_places=2)

    duracao_horas = models.PositiveIntegerField(
        "Duração (horas)",
        default=24,
        help_text="Por quantas horas a oferta fica no ar, a partir do cadastro.",
    )

    data_inicio = models.DateTimeField(default=timezone.now, editable=False)
    data_fim = models.DateTimeField(editable=False)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.data_inicio:
            self.data_inicio = timezone.now()
        self.data_fim = self.data_inicio + timedelta(hours=self.duracao_horas)
        super().save(*args, **kwargs)

    @property
    def desconto(self):
        if self.preco_anterior and self.preco_anterior > 0:
            valor = (self.preco_anterior - self.preco_atual) / self.preco_anterior * 100
            return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return Decimal("0.00")

    @property
    def economia(self):
        return self.preco_anterior - self.preco_atual

    @property
    def esta_ativa(self):
        return self.data_inicio <= timezone.now() <= self.data_fim

    @property
    def tempo_restante(self):
        return max(self.data_fim - timezone.now(), timedelta(0))

    def clean(self):
        super().clean()
        if self.preco_anterior is not None and self.preco_atual is not None:
            if self.preco_atual > self.preco_anterior:
                raise ValidationError(
                    {"preco_atual": "O preço atual não pode ser maior que o preço anterior."}
                )


class Produto(models.Model):

    nome = models.CharField(max_length=100, unique=True)
    # Imagem guardada do produto: serve quando todas as ofertas dele forem deletadas.
    imagem = models.ImageField(upload_to="ofertas/", blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
        ordering = ["nome"]

    def __str__(self):
        return self.nome

    @classmethod
    def buscar_ou_criar(cls, nome):
        """Acha o produto pelo nome (sem diferenciar maiúsculas) ou cria um novo."""
        nome = " ".join((nome or "").split())
        produto = cls.objects.filter(nome__iexact=nome).first()
        if produto is None:
            produto = cls.objects.create(nome=nome)
        return produto


class Oferta(DescontoCalculadoMixin):
    loja = models.ForeignKey(
        LojaParceira,
        on_delete=models.CASCADE,
        related_name="ofertas",
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.SET_NULL,
        null=True,
        blank=False,
        related_name="ofertas",
    )
    cupom = models.ForeignKey(
        Cupom,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ofertas",
    )
    produto = models.ForeignKey(
        Produto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="ofertas",
    )
    nome_produto = models.CharField(max_length=100)
    link_afiliado = models.URLField(max_length=500)
    image_url = models.ImageField(upload_to="ofertas/", blank=True, null=True)
    descricao = models.TextField(blank=True, null=True)
    is_destaque = models.BooleanField(default=False)
    is_relampago = models.BooleanField("Oferta relâmpago", default=False)
    criado_em = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.nome_produto

    def save(self, *args, **kwargs):
        # Liga a oferta ao produto (cria o produto se ainda não existir).
        # Ofertas com o mesmo nome de produto caem no mesmo produto.
        # Se o nome for editado depois, a oferta passa para o produto com o novo nome.
        nome = " ".join((self.nome_produto or "").split())
        if self.produto_id is None or self.produto.nome.lower() != nome.lower():
            self.produto = Produto.buscar_ou_criar(nome)
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Oferta"
        verbose_name_plural = "Ofertas"
        ordering = ["-criado_em"]


class Favorito(models.Model):
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.CASCADE,
        related_name="favoritos",
    )
    # Se a oferta for deletada, o favorito continua existindo (oferta fica vazia).
    oferta = models.ForeignKey(
        Oferta,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="favoritos",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    # Cópia dos dados da oferta, guardada no momento em que ela é deletada
    # (ver "guardar_dados_nos_favoritos" mais abaixo).
    nome_salvo = models.CharField(max_length=100, blank=True)
    loja_salva = models.CharField(max_length=100, blank=True)
    preco_atual_salvo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    preco_anterior_salvo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    imagem_salva = models.ImageField(upload_to="ofertas/", blank=True, null=True)

    class Meta:
        verbose_name = "Favorito"
        verbose_name_plural = "Favoritos"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "oferta"],
                name="unique_favorito",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.nome}"

    # Se a oferta ainda existe usa os dados dela; se foi deletada usa a cópia guardada.
    @property
    def nome(self):
        return self.oferta.nome_produto if self.oferta_id else self.nome_salvo

    @property
    def loja(self):
        return self.oferta.loja.nome if self.oferta_id else self.loja_salva

    @property
    def preco_atual(self):
        return self.oferta.preco_atual if self.oferta_id else self.preco_atual_salvo

    @property
    def preco_anterior(self):
        return self.oferta.preco_anterior if self.oferta_id else self.preco_anterior_salvo

    @property
    def imagem(self):
        return self.oferta.image_url if self.oferta_id else self.imagem_salva

    @property
    def link(self):
        return self.oferta.link_afiliado if self.oferta_id else ""

    @property
    def disponivel(self):
        """True só se a oferta ainda existe e está dentro do prazo."""
        return bool(self.oferta_id) and self.oferta.esta_ativa


@receiver(pre_delete, sender=Oferta)
def guardar_dados_nos_favoritos(sender, instance, **kwargs):
    """Antes de deletar uma oferta, copia os dados dela para os favoritos."""
    Favorito.objects.filter(oferta=instance).update(
        nome_salvo=instance.nome_produto,
        loja_salva=instance.loja.nome,
        preco_atual_salvo=instance.preco_atual,
        preco_anterior_salvo=instance.preco_anterior,
        imagem_salva=instance.image_url.name or "",
    )

    # Guarda a imagem no produto (se ele ainda não tiver uma),
    # para o produto curtido não ficar sem imagem quando a última oferta sumir.
    if instance.produto_id and instance.image_url and not instance.produto.imagem:
        Produto.objects.filter(pk=instance.produto_id).update(imagem=instance.image_url.name)


class Curtida(models.Model):
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.CASCADE,
        related_name="curtidas",
    )
    produto = models.ForeignKey(
        Produto,
        on_delete=models.CASCADE,
        related_name="curtidas",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Curtida"
        verbose_name_plural = "Curtidas"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "produto"],
                name="unique_curtida",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.produto}"


class ClickOferta(models.Model):
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="clicks_ofertas",
    )
    oferta = models.ForeignKey(
        Oferta,
        on_delete=models.CASCADE,
        related_name="clicks_registros",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Click de Oferta"
        verbose_name_plural = "Clicks de Ofertas"
        ordering = ["-criado_em"]


class Banner(models.Model):
    etiqueta = models.CharField(
        max_length=30,
        blank=True,
        default="",
        verbose_name="Etiqueta",
        help_text="Selo curto acima do título. Ex.: OFERTA RELÂMPAGO, NOVIDADE, DESTAQUE.",
    )
    titulo = models.CharField(max_length=100)
    imagem = models.ImageField(upload_to="banners/")
    descricao = models.TextField(blank=True, null=True)
    link = models.URLField()
    ativo = models.BooleanField(default=True)
    ordem = models.PositiveIntegerField(default=0, verbose_name="Ordem de exibição")
    criado_em = models.DateTimeField(auto_now_add=True)
    texto_botao = models.CharField(max_length=50, blank=True, null=True, default="Saiba mais", verbose_name="Texto do botão")

    def __str__(self):
        return self.titulo

    class Meta:
        verbose_name = "Banner"
        verbose_name_plural = "Banners"
        ordering = ["-criado_em"]

class FavoritoCupom(models.Model):
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.CASCADE,
        related_name="favoritoscupons",
    )
    cupom = models.ForeignKey(
        Cupom,
        on_delete=models.CASCADE,
        related_name="favoritoscupons",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Favorito de Cupom"
        verbose_name_plural = "Favoritos de Cupom"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "cupom"],
                name="unique_favoritocupom",
            ),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.cupom}"


class ClickCupom(models.Model):
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="clicks_cupons",
    )
    cupom = models.ForeignKey(
        Cupom,
        on_delete=models.CASCADE,
        related_name="clicks_registros_cupons",
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Click de Cupom"
        verbose_name_plural = "Clicks de Cupons"
        ordering = ["-criado_em"]


class Visita(models.Model):
    """Uma visita ao site (no máximo uma por sessão a cada dia). Alimenta o gráfico do painel."""
    usuario = models.ForeignKey(
        UsuarioReal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="visitas",
    )
    criado_em = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Visita"
        verbose_name_plural = "Visitas"
        ordering = ["-criado_em"]

    def __str__(self):
        return f"Visita em {self.criado_em:%d/%m/%Y %H:%M}"