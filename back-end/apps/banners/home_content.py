from django.db import models


class HomeContent(models.Model):
    """Single editable public-home configuration."""
    hero_title = models.CharField(max_length=180, default="Imóveis em João Pessoa e região.")
    hero_subtitle = models.TextField(default="Encontre apartamentos, casas e terrenos por localização e faixa de preço.")
    featured_label = models.CharField(max_length=100, default="Seleção SERVE")
    featured_title = models.CharField(max_length=180, default="Imóveis em destaque")
    regions_label = models.CharField(max_length=100, default="Localização importa")
    regions_title = models.CharField(max_length=180, default="Regiões mais procuradas")
    investment_label = models.CharField(max_length=100, default="Investir em João Pessoa")
    investment_title = models.CharField(max_length=240, default="Escolha primeiro a localização.")
    investment_body = models.TextField(default="Compare bairros, acessos e serviços próximos aos empreendimentos do catálogo.")
    investment_extra = models.TextField(default="Nossa equipe ajuda a conferir as informações e agendar sua visita.")
    owner_label = models.CharField(max_length=100, default="Para proprietários")
    owner_title = models.CharField(max_length=180, default="Quer vender ou alugar seu imóvel?")
    owner_body = models.TextField(default="Envie as informações do imóvel e converse com nossa equipe.")
    owner_button = models.CharField(max_length=80, default="Falar com a SERVE")

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Conteúdo da página inicial"
