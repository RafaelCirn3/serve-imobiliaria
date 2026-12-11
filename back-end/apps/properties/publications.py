"""Publications group verified units without losing their exact commercial data."""

from collections import defaultdict
from decimal import Decimal
import hashlib
from django.db.models import Q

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
        if property.uf and property.uf != 'PB':
            identity.append(property.uf.upper())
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
        properties = list(properties)
        from .models import Property, PublicationContent

        keys = {p.grupo_publicacao for p in properties if p.grupo_publicacao}
        self.members = defaultdict(list)
        self.contents = {row.grupo_publicacao: row for row in PublicationContent.objects.filter(grupo_publicacao__in=keys)}
        override = self.context.get('publication_preview_members')
        if keys:
            members = override if override is not None else Property.objects.filter(grupo_publicacao__in=keys, status=Property.Status.PUBLICADO).prefetch_related("imagens", "table_origins__document").order_by("id")
            for member in members:
                if member.grupo_publicacao and (override is not None or not self.explicitly_unavailable(member)):
                    self.members[member.grupo_publicacao].append(member)

    @staticmethod
    def latest_origin(property):
        origins = list(property.table_origins.all())
        return max(origins, key=lambda u: (u.document.created_at, u.pk)) if origins else None

    @classmethod
    def explicitly_unavailable(cls, property):
        from .models import CommercialReview
        if property.status in ('vendido', 'alugado') or CommercialReview.objects.filter(
                property=property).filter(Q(availability='indisponivel') | Q(situation__in=('vendida','alugada','reservada'))).exists():
            return True
        origin = cls.latest_origin(property)
        if not origin:
            return False
        return cls.origin_unavailable(origin)

    @staticmethod
    def origin_unavailable(origin):
        raw = origin.evidence.get('raw', {})
        status = normalized(raw.get('situacao_comercial') or raw.get('situacao', ''))
        return ('UNIDADE_NAO_DISPONIVEL' in origin.warnings or
                status in ('vendido', 'vendida', 'reservado', 'reservada', 'indisponivel', 'bloqueado', 'alugado'))

    def reference_price(self, members):
        priced = [p for p in members if p.valor is not None and p.valor > 0 and not self.explicitly_unavailable(p)]
        return min(priced, key=lambda p: (p.valor, p.pk)) if priced else None

    @staticmethod
    def typology_summary(members):
        groups = defaultdict(list)
        for member in members:
            groups[(member.tipo, member.quartos if member.quartos > 0 else None)].append(member)
        result = []
        for (kind, rooms), rows in sorted(groups.items(), key=lambda item: (item[0][0], item[0][1] or 0)):
            areas = {}
            for field in ('area_privativa', 'area_total', 'area_informada'):
                values = [getattr(p, field) for p in rows if getattr(p, field) is not None and getattr(p, field) > 0]
                if values:
                    areas[field] = {'min': str(min(values)), 'max': str(max(values))}
            prices = [p.valor for p in rows if p.valor is not None and p.valor > 0]
            result.append({'tipo': kind, 'quartos': rooms, 'areas_faixas': areas,
                           'valor_inicial': str(min(prices)) if prices else None})
        return result

    def for_property(self, property):
        return self.members.get(property.grupo_publicacao, [property])

    def apply(self, property, data):
        members = self.for_property(property)
        grouped = bool(property.grupo_publicacao)
        reference = self.reference_price(members)
        minimum = reference.valor if reference else None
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
        catalog_members = members
        members = [p for p in members if not self.explicitly_unavailable(p)]
        data['resumo_tipologias'] = self.typology_summary(members)
        # Catalog presence is not a statement of current source availability.
        data['preco_base'] = 'catalogo'
        representative = catalog_members[0]
        title = PublicationPolicy.group_title(catalog_members)
        data.update(id=representative.pk, slug=representative.slug,
                    titulo=title, valor=str(minimum) if minimum is not None else None)
        data["slug"] = PublicationPolicy.slug(property, title)
        if "imagens" in data:
            from .serializers import PropertyImageSerializer
            # Same gallery regardless of which matching unit the filter selected.
            gallery_member = max(catalog_members, key=lambda p: len(p.imagens.all()))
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
            if field in data and len({getattr(p, field) for p in members}) != 1:
                data[field] = 0 if field in ("quartos", "suites", "banheiros", "vagas") else False if isinstance(getattr(property, field), bool) else None
        # Keep different area definitions separate, never compare total and private area.
        areas = {}
        for field in ("area_privativa", "area_total", "area_informada"):
            values = [getattr(p, field) for p in members if getattr(p, field) is not None and getattr(p, field) > 0]
            if values:
                areas[field] = {"min": str(min(values)), "max": str(max(values))}
        room_counts = sorted({p.quartos for p in members if p.quartos > 0})
        parking = [p.vagas for p in members] or [0]
        types = sorted({p.tipo for p in members})
        data.update(areas_faixas=areas, quartos_disponiveis=room_counts,
                    quartos_min=min(room_counts) if room_counts else None,
                    quartos_max=max(room_counts) if room_counts else None,
                    vagas_min=min(parking), vagas_max=max(parking),
                    tipologias_disponiveis=types, torres_disponiveis=sorted({p.torre for p in members if p.torre}),
                    destaque=any(p.destaque for p in members))
        if len({p.torre for p in members}) > 1:
            data["torre"] = ""
        if "descricao" in data:
            summaries = []
            for row in data['resumo_tipologias']:
                text = dict(property.Tipo.choices).get(row['tipo'], row['tipo'])
                if row['quartos']:
                    text += f" de {row['quartos']} quarto(s)"
                for field, bounds in row['areas_faixas'].items():
                    if field == 'area_informada' and any(row['areas_faixas'].get(k) == bounds for k in ('area_privativa', 'area_total')):
                        continue
                    text += f"; {field.replace('_', ' ')}: {bounds['min']} a {bounds['max']} m²"
                summaries.append(text)
            data["descricao"] = data['descricao_empreendimento'] or '. '.join([data['titulo'], *summaries, 'Consulte as condições comerciais atuais.'])
        data['torre'] = ''

        return data
