"""Publications group verified units without losing their exact commercial data."""

from collections import defaultdict
from decimal import Decimal
import hashlib

from apps.locations.normalization import normalized
from django.utils.text import slugify


class PublicationPolicy:
    @staticmethod
    def key(property):
        supplier = normalized(property.origem_comercial or property.construtora)
        if not property.agrupar_publicacao or not property.empreendimento.strip() or not supplier:
            return ""
        identity = [supplier, normalized(property.empreendimento),
                    normalized(property.cidade), normalized(property.finalidade)]
        return hashlib.sha256("|".join(identity).encode()).hexdigest()

    @staticmethod
    def area(property):
        for field in ("area_privativa", "area_total", "area_informada"):
            value = getattr(property, field)
            if value is not None and Decimal(str(value)) > 0:
                return Decimal(str(value)), field
        return None, ""

    @staticmethod
    def title(property):
        return property.empreendimento

    @staticmethod
    def group_title(members):
        return members[0].empreendimento

    @staticmethod
    def slug(property, title=None):
        return slugify(title or PublicationPolicy.title(property))[:140] + "-" + property.grupo_publicacao

    @staticmethod
    def starting_price(value):
        value = Decimal(str(value))
        if not value.is_finite() or value <= 0:
            raise ValueError("Preço positivo obrigatório.")
        return value


class PublicationGroups:
    """One cached query for the groups on a page, including only public units."""

    def __init__(self, properties, context=None):
        self.context = context or {}
        from .models import Property, PublicationContent

        keys = {p.grupo_publicacao for p in properties if p.grupo_publicacao}
        self.members = defaultdict(list)
        self.contents = {row.grupo_publicacao: row for row in PublicationContent.objects.filter(grupo_publicacao__in=keys)}
        if keys:
            for member in Property.objects.filter(grupo_publicacao__in=keys, status=Property.Status.PUBLICADO).prefetch_related("imagens").order_by("id"):
                self.members[member.grupo_publicacao].append(member)

    def for_property(self, property):
        return self.members.get(property.grupo_publicacao, [property])

    def apply(self, property, data):
        members = self.for_property(property)
        grouped = bool(property.grupo_publicacao)
        priced = [p.valor for p in members if p.valor is not None and p.valor > 0]
        minimum = min(priced) if priced else None
        data.update(agrupado=grouped, quantidade_unidades=len(members),
                    valor_exibicao=str(PublicationPolicy.starting_price(minimum) if grouped else minimum)
                    if minimum is not None else None)
        content = self.contents.get(property.grupo_publicacao)
        confirmed = bool(content and content.confirmed_stock())
        data.update(unidades_disponiveis=content.unidades_disponiveis if confirmed else None,
                    estoque_conferido_em=content.estoque_conferido_em.isoformat() if confirmed else None,
                    descricao_empreendimento=content.descricao if content and content.descricao_aprovada else '')
        if not grouped:
            return data
        representative = members[0]
        title = PublicationPolicy.group_title(members)
        data.update(id=representative.pk, slug=representative.slug,
                    titulo=title, valor=str(minimum) if minimum is not None else None)
        data["slug"] = PublicationPolicy.slug(property, title)
        if "imagens" in data:
            from .serializers import PropertyImageSerializer
            # Same gallery regardless of which matching unit the filter selected.
            gallery_member = max(members, key=lambda p: len(p.imagens.all()))
            photos = list(gallery_member.imagens.all())
            # Keep one unit's coherent gallery; never mix private interiors across units.
            priorities = {'fachada': 0, 'panoramica': 1, 'piscina': 2, 'lazer': 3}
            def photo_priority(photo):
                caption = normalized(photo.legenda)
                rank = priorities.get(photo.categoria, 4)
                if 'panoram' in caption or 'vista da praia' in caption or 'vista mar' in caption:
                    rank = min(rank, 1)
                elif 'piscina' in caption:
                    rank = min(rank, 2)
                return not photo.imagem_capa, rank, photo.ordem, photo.pk
            photos.sort(key=photo_priority)
            seen, names, gallery = set(), set(), []
            for photo in photos:
                identity = photo.conteudo_sha256
                if photo.imagem.name in names or (identity and identity in seen):
                    continue
                if identity:
                    seen.add(identity)
                names.add(photo.imagem.name)
                gallery.append(photo)
            data["imagens"] = PropertyImageSerializer(gallery[:10],
                                                       many=True, context=self.context).data
        if "unidade" in data:
            data["unidade"] = ""
        if "tipo" in data and len({p.tipo for p in members}) > 1:
            data["tipo"] = "lancamento"
        # Do not present one unit's dimensions or amenities as applying to all.
        for field in ("area_total", "area_privativa", "area_informada", "valor_condominio", "valor_iptu",
                      "quartos", "suites", "banheiros", "vagas", "vagas_rotativas", "mobiliado",
                      "aceita_financiamento", "possui_piscina", "possui_academia", "possui_elevador", "possui_area_gourmet"):
            if field in data and len({getattr(p, field) for p in members}) > 1:
                data[field] = 0 if field in ("quartos", "suites", "banheiros", "vagas") else False if isinstance(getattr(property, field), bool) else None
        # Keep different area definitions separate, never compare total and private area.
        areas = {}
        for field in ("area_privativa", "area_total", "area_informada"):
            values = [getattr(p, field) for p in members if getattr(p, field) is not None and getattr(p, field) > 0]
            if values:
                areas[field] = {"min": str(min(values)), "max": str(max(values))}
        room_counts = sorted({p.quartos for p in members if p.quartos > 0})
        parking = [p.vagas for p in members]
        types = sorted({p.tipo for p in members})
        labels = sorted({p.get_tipo_display() for p in members})
        data.update(areas_faixas=areas, quartos_disponiveis=room_counts,
                    quartos_min=min(room_counts) if room_counts else None,
                    quartos_max=max(room_counts) if room_counts else None,
                    vagas_min=min(parking), vagas_max=max(parking),
                    tipologias_disponiveis=types, torres_disponiveis=sorted({p.torre for p in members if p.torre}),
                    destaque=any(p.destaque for p in members))
        if len({p.torre for p in members}) > 1:
            data["torre"] = ""
        if "descricao" in data:
            parts = [data["titulo"], ", ".join(labels)]
            if room_counts:
                parts.append("Quartos: " + ", ".join(map(str, room_counts)))
            for field, bounds in areas.items():
                parts.append(field.replace("_", " ").capitalize() + ": " + bounds["min"] + " a " + bounds["max"] + " m²")
            parts.append(f"Vagas: {min(parking)} a {max(parking)}")
            if minimum is not None:
                parts.append(f"A partir de R$ {minimum:,.2f}".translate(str.maketrans(",.", ".,")))
            data["descricao"] = data['descricao_empreendimento'] or ". ".join(parts) + ". Consulte nossa equipe."

        return data
