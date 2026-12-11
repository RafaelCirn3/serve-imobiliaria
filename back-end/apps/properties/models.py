from django.core.exceptions import ValidationError
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from apps.locations.normalization import normalized


class Property(models.Model):
    class Tipo(models.TextChoices):
        APARTAMENTO = "apartamento", "Apartamento"
        CASA = "casa", "Casa"
        COBERTURA = "cobertura", "Cobertura"
        TERRENO = "terreno", "Área/Terreno"
        COMERCIAL = "comercial", "Comercial"
        CONDOMINIO = "condominio", "Condomínio fechado"
        FLAT = "flat", "Flat"
        LANCAMENTO = "lancamento", "Lançamento"
        EM_CONSTRUCAO = "em_construcao", "Em construção"
        NOVO = "novo", "Novo"
        PRONTO = "pronto", "Pronto"

    class Finalidade(models.TextChoices):
        VENDA = "venda", "Venda"
        ALUGUEL = "aluguel", "Aluguel"

    class Status(models.TextChoices):
        RASCUNHO = "rascunho", "Rascunho"
        PUBLICADO = "publicado", "Publicado"
        VENDIDO = "vendido", "Vendido"
        ALUGADO = "alugado", "Alugado"
        INATIVO = "inativo", "Inativo"

    titulo = models.CharField(max_length=180)
    empreendimento = models.CharField(max_length=180, blank=True)
    unidade = models.CharField(max_length=80, blank=True)
    torre = models.CharField(max_length=80, blank=True)
    andar = models.CharField(max_length=40, blank=True)
    tipologia = models.CharField(max_length=80, blank=True)
    previsao_entrega = models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^\d{4}-(0[1-9]|1[0-2])$")])
    registro_incorporacao = models.CharField(max_length=80, blank=True)
    construtora = models.CharField(max_length=180, blank=True)
    origem_comercial = models.CharField(max_length=180, blank=True)
    agrupar_publicacao = models.BooleanField(default=False)
    grupo_publicacao = models.CharField(max_length=64, blank=True, editable=False, db_index=True)
    medidas = models.CharField(max_length=80, blank=True)
    area_informada = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    descricao = models.TextField()
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    finalidade = models.CharField(max_length=20, choices=Finalidade.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RASCUNHO)
    destaque = models.BooleanField(default=False)
    valor = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valor_condominio = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    valor_iptu = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    regiao = models.ForeignKey(
        "locations.Region",
        related_name="imoveis",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    cidade = models.CharField(max_length=120)
    bairro = models.CharField(max_length=120)
    endereco = models.CharField(max_length=255, blank=True)
    cep = models.CharField(max_length=12, blank=True)
    uf = models.CharField(max_length=2, default="PB")
    logradouro = models.CharField(max_length=255, blank=True)
    numero = models.CharField(max_length=30, blank=True)
    complemento = models.CharField(max_length=120, blank=True)
    cidade_busca = models.CharField(max_length=120, blank=True, editable=False, db_index=True)
    bairro_busca = models.CharField(max_length=120, blank=True, editable=False, db_index=True)
    logradouro_busca = models.CharField(max_length=255, blank=True, editable=False, db_index=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    localizacao_exata = models.BooleanField(default=False)
    area_total = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    area_privativa = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    quartos = models.PositiveSmallIntegerField(default=0)
    suites = models.PositiveSmallIntegerField(default=0)
    banheiros = models.PositiveSmallIntegerField(default=0)
    vagas = models.PositiveSmallIntegerField(default=0)
    vagas_rotativas = models.BooleanField(default=False)
    aceita_financiamento = models.BooleanField(default=False)
    mobiliado = models.BooleanField(default=False)
    possui_piscina = models.BooleanField(default=False)
    possui_academia = models.BooleanField(default=False)
    possui_elevador = models.BooleanField(default=False)
    possui_area_gourmet = models.BooleanField(default=False)
    descricao_seo = models.CharField(max_length=255, blank=True)
    titulo_seo = models.CharField(max_length=180, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    publicado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-publicado_em", "-criado_em"]
        indexes = [
            models.Index(fields=["status", "destaque"]),
            models.Index(fields=["cidade", "bairro"]),
            models.Index(fields=["tipo", "finalidade"]),
        ]

    def __str__(self):
        return self.titulo

    @property
    def situacao_obra(self):
        if not self.previsao_entrega:
            return ""
        return "em_construcao" if self.previsao_entrega >= timezone.localdate().strftime("%Y-%m") else "entrega_a_confirmar"

    def clean(self):
        super().clean()
        if self.finalidade == self.Finalidade.VENDA and self.status == self.Status.ALUGADO:
            raise ValidationError({"status": "Imóvel com finalidade de venda não pode ter status alugado."})
        if self.finalidade == self.Finalidade.ALUGUEL and self.status == self.Status.VENDIDO:
            raise ValidationError({"status": "Imóvel com finalidade de aluguel não pode ter status vendido."})

    def save(self, *args, **kwargs):
        from .publications import PublicationPolicy

        self.grupo_publicacao = PublicationPolicy.key(self)
        if kwargs.get("update_fields"):
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"grupo_publicacao"}
        for field in ("cidade", "bairro", "logradouro"):
            setattr(self, f"{field}_busca", normalized(getattr(self, field)))
        if kwargs.get("update_fields"):
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {
                f"{field}_busca" for field in ("cidade", "bairro", "logradouro") if field in kwargs["update_fields"]
            }
        if not self.slug:
            self.slug = self._build_unique_slug()
        if self.status == self.Status.PUBLICADO and self.publicado_em is None:
            self.publicado_em = timezone.now()
        self.clean()
        super().save(*args, **kwargs)

    def _build_unique_slug(self):
        base_slug = slugify(self.titulo) or "imovel"
        slug = base_slug
        counter = 2
        while Property.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        return slug


class CatalogOperation(models.Model):
    """Durable administrative audit and retry receipts; never publicly serialized."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.CharField(max_length=128)
    operation = models.CharField(max_length=40)
    fingerprint = models.CharField(max_length=64)
    property_id = models.PositiveBigIntegerField(null=True)
    before = models.JSONField(default=dict)
    after = models.JSONField(default=dict)
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'key'], name='unique_catalog_request')]


class CatalogMutex(models.Model):
    """Serializes catalog MCP mutations across workers, including identity checks."""
    name = models.CharField(max_length=30, primary_key=True)


class PublicationContent(models.Model):
    """Reviewed project content, independent of a representative unit."""
    grupo_publicacao = models.CharField(max_length=64, unique=True)
    descricao = models.TextField(blank=True)
    descricao_aprovada = models.BooleanField(default=False)
    descricao_fonte = models.JSONField(default=dict, blank=True)
    unidades_disponiveis = models.PositiveIntegerField(null=True, blank=True)
    estoque_fonte_sha256 = models.CharField(max_length=64, blank=True)
    estoque_conferido_em = models.DateTimeField(null=True, blank=True)
    estoque_valido_ate = models.DateTimeField(null=True, blank=True)
    estoque_aprovado = models.BooleanField(default=False)
    atualizado_em = models.DateTimeField(auto_now=True)

    def clean(self):
        import re
        if not isinstance(self.descricao_fonte, dict):
            raise ValidationError('A fonte da descrição deve ser um objeto com arquivo, hash e páginas.')
        pages = self.descricao_fonte.get('paginas', [])
        if self.descricao_aprovada and (not self.descricao.strip() or not self.descricao_fonte.get('arquivo_id')
                or not re.fullmatch(r'[a-f0-9]{64}', str(self.descricao_fonte.get('sha256', '')))
                or not isinstance(pages, list) or not pages
                or any(type(p) is not int or p < 1 for p in pages)):
            raise ValidationError('Descrição aprovada exige texto, arquivo, SHA256 e páginas da fonte.')
        if self.estoque_aprovado and (self.unidades_disponiveis is None
                or not re.fullmatch(r'[a-f0-9]{64}', self.estoque_fonte_sha256)
                or not self.estoque_conferido_em or not self.estoque_valido_ate
                or self.estoque_valido_ate <= self.estoque_conferido_em):
            raise ValidationError('Estoque aprovado exige quantidade, SHA256 e período válido de conferência.')

    def confirmed_stock(self):
        now = timezone.now()
        return (self.estoque_aprovado and self.unidades_disponiveis is not None
                and len(self.estoque_fonte_sha256) == 64 and self.estoque_conferido_em is not None
                and self.estoque_valido_ate is not None
                and self.estoque_conferido_em <= now < self.estoque_valido_ate)


class PropertyImage(models.Model):
    imovel = models.ForeignKey(Property, related_name="imagens", on_delete=models.CASCADE)
    imagem = models.ImageField(upload_to="imoveis/")
    legenda = models.CharField(max_length=180, blank=True)
    ordem = models.PositiveIntegerField(default=0)
    imagem_capa = models.BooleanField(default=False)
    categoria = models.CharField(max_length=16, blank=True, choices=[("fachada", "Fachada"), ("lazer", "Área de lazer"), ("internos", "Ambientes internos")])
    origem_drive_id = models.CharField(max_length=128, blank=True)
    origem_drive_url = models.URLField(max_length=500, blank=True)
    origem_pasta_id = models.CharField(max_length=128, blank=True)
    conteudo_sha256 = models.CharField(max_length=64, blank=True)
    vistoria_pendente = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ordem", "id"]
        constraints = [
            models.UniqueConstraint(fields=["imovel", "origem_drive_id"], condition=~models.Q(origem_drive_id=""), name="unique_property_drive_image"),
            models.UniqueConstraint(fields=["imovel", "conteudo_sha256"], condition=~models.Q(conteudo_sha256=""), name="unique_property_image_content"),
        ]

    def __str__(self):
        return f"Imagem {self.id} - {self.imovel}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.imagem_capa:
            PropertyImage.objects.filter(imovel=self.imovel, imagem_capa=True).exclude(pk=self.pk).update(imagem_capa=False)
