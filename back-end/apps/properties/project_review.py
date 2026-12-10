"""Read-only project work queues; no identity changes or publication approvals."""
from collections import Counter, defaultdict

from apps.locations.normalization import normalized
from .publications import PublicationGroups


def project_identity(property):
    name = normalized(property.empreendimento)
    # Explicit, already documented alias; only suggests reconciliation.
    if name in ('sandro barros', 'setai sandro barros'):
        name = 'setai sandro barros'
    return name, normalized(property.cidade), property.finalidade


def project_queue(properties):
    properties = list(properties)
    policy = PublicationGroups(properties, {'publication_preview_members': properties})
    groups = defaultdict(list)
    for property in properties:
        groups[property.grupo_publicacao or f'unit:{property.pk}'].append(property)
    identities = defaultdict(list)
    for key, members in groups.items():
        if members[0].empreendimento:
            identities[project_identity(members[0])].append(key)
    rows = []
    for key, members in groups.items():
        representative = min(members, key=lambda p: p.pk)
        active = [p for p in members if p.status in ('publicado', 'rascunho') and not policy.explicitly_unavailable(p)]
        reference = policy.reference_price(active)
        blockers = Counter()
        for property in active:
            for field in ('cidade', 'bairro', 'tipo', 'finalidade'):
                if not getattr(property, field):
                    blockers[f'CAMPO_PENDENTE:{field}'] += 1
            if not property.valor or property.valor <= 0:
                blockers['PRECO_TOTAL_PENDENTE'] += 1
            if not any(getattr(property, k) and getattr(property, k) > 0 for k in ('area_privativa', 'area_total')):
                blockers['NATUREZA_AREA_PENDENTE'] += 1
            if len(property.imagens.all()) < 6:
                blockers['ACERVO_INSUFICIENTE'] += 1
            origin = policy.latest_origin(property)
            if origin:
                blockers.update(set(origin.warnings))
        related = [k for k in identities.get(project_identity(representative), []) if k != key]
        if related:
            blockers['IDENTIDADE_A_CONCILIAR'] += 1
        if not representative.grupo_publicacao:
            blockers['AGRUPAMENTO_DESATIVADO'] += 1
        content = policy.contents.get(representative.grupo_publicacao)
        if not content or not content.descricao_aprovada:
            blockers['DESCRICAO_DO_PREDIO_PENDENTE'] += 1
        if not content or not content.confirmed_stock():
            blockers['ESTOQUE_A_CONFERIR'] += 1
        statuses = Counter(p.status for p in members)
        rows.append({'grupo': key, 'property_id': representative.pk,
            'empreendimento': representative.empreendimento or representative.titulo,
            'cidade': representative.cidade, 'bairro': representative.bairro,
            'finalidade': representative.finalidade, 'origem': representative.origem_comercial or representative.construtora,
            'unidades_cadastradas': len(members), 'status_unidades': dict(statuses),
            'valor_inicial': str(reference.valor) if reference else None,
            'unidade_preco_referencia_id': reference.pk if reference else None,
            'grupos_relacionados': related, 'pendencias': dict(sorted(blockers.items())),
            'estado': 'sem_oferta_ativa' if not active else 'revisar' if blockers else 'conferir_publicacao',
            'publicacao_aprovada': False,
            'unidades': [{'id': p.pk, 'unidade': p.unidade, 'torre': p.torre, 'status': p.status,
                           'valor': str(p.valor) if p.valor is not None else None} for p in members]})
    return sorted(rows, key=lambda r: (r['estado'] == 'sem_oferta_ativa', len(r['pendencias']),
                                       r['unidades_cadastradas'], r['empreendimento'], r['property_id']))
