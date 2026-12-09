"""Actionable publication queues. Planning never authorizes remote mutations."""
from collections import Counter, defaultdict
from .profiles import normalize
from .publication_readiness import identity, evaluate, evaluate_mga, same_decimal
from .classification_workflow import content_key
from .extraction.coverage import positive, fields_complete


DEFERRED_CHECKS = {'FONTE_ATUAL_NAO_CONFERIDA', 'CADASTRO_ADMINISTRATIVO_ATUAL_NAO_CONFERIDO'}


def media_pools(inventory):
    pools = defaultdict(lambda: {'files': [], 'unique': {}, 'reviewed': {}})
    for source in inventory['sources']:
        for item in source['files']:
            c = item['classification']
            if (c.get('excluido') or c.get('content_category_conflict') or
                    c.get('situacao_comercial') == 'historico_ou_indisponivel' or
                    item.get('media_scope', {}).get('kind') != 'project-common-areas' or
                    item.get('media_scope', {}).get('requires_reference_link')):
                continue
            project = normalize(item.get('project_identity', {}).get('name'), metadata=True)
            if not project or item['project_identity'].get('project_confidence', {}).get('revisao', True):
                continue
            # Project label alone cannot combine pools across origins/namespaces.
            pool = pools[(source['code'], project, normalize(item['media_scope'].get('tower'), metadata=True))]
            key = content_key(item) or (source['code'], item['id'])
            pool['files'].append(item['id'])
            pool['unique'][key] = c['categoria']
            if item.get('content_review', {}).get('approved'):
                pool['reviewed'][key] = c['categoria']
    result = {}
    for key, pool in pools.items():
        categories, reviewed = Counter(pool['unique'].values()), Counter(pool['reviewed'].values())
        capacity = min(2, categories['fachada'])+min(4, categories['lazer'])
        result[key] = {'source': key[0], 'project': key[1], 'tower': key[2], 'facades': categories['fachada'],
                       'common_areas': categories['lazer'], 'unique_candidates': len(pool['unique']),
                       'common_only_gallery_capacity': capacity, 'common_only_gallery_gap': max(0, 6-capacity),
                       'reviewed_common_only_capacity': min(2, reviewed['fachada'])+min(4, reviewed['lazer']),
                       'source_file_ids': sorted(pool['files']), 'publication_approved': False,
                       '_unique': pool['unique'], '_reviewed': pool['reviewed']}
    return result


def pool_for(pools, source, project, tower):
    common = pools.get((source, project, ''), {})
    specific = pools.get((source, project, normalize(tower, metadata=True)), {})
    unique = {**common.get('_unique', {}), **specific.get('_unique', {})}
    reviewed = {**common.get('_reviewed', {}), **specific.get('_reviewed', {})}
    counts, approved = Counter(unique.values()), Counter(reviewed.values())
    capacity = min(2, counts['fachada'])+min(4, counts['lazer'])
    return {'facades': counts['fachada'], 'common_areas': counts['lazer'],
            'unique_candidates': len(unique), 'common_only_gallery_capacity': capacity,
            'common_only_gallery_gap': max(0, 6-capacity),
            'reviewed_common_only_capacity': min(2, approved['fachada'])+min(4, approved['lazer'])}


def issue_families(issues):
    families = set()
    for issue in issues:
        if 'FOTO' in issue or 'GALERIA' in issue or 'CAPA' in issue or 'IMAGEM' in issue:
            families.add('media')
        elif 'IDENTIDADE' in issue or 'DUPLIC' in issue or 'CADASTRO_NAO_LOCALIZADO' in issue:
            families.add('identity')
        elif 'cidade' in issue or 'bairro' in issue or 'ENDERECO' in issue:
            families.add('location')
        elif 'area' in issue.lower() or 'AREA' in issue:
            families.add('area')
        elif issue not in DEFERRED_CHECKS:
            families.add('commercial')
    return sorted(families)


def suggested_references(remote, documents):
    """Suggest only exact unit/tower/price/area evidence; never apply an alias."""
    suggestions = []
    target_name = normalize(remote.get('empreendimento'), metadata=True)
    for doc, result in documents:
        for unit in result['units']:
            f = unit['fields']
            name = normalize(f.get('empreendimento'), metadata=True)
            if (len(name.split()) < 2 or f' {name} ' not in f' {target_name} '
                    or str(f.get('unidade') or '').strip().casefold() != str(remote.get('unidade') or '').strip().casefold()
                    or str(f.get('torre') or '').strip().casefold() != str(remote.get('torre') or '').strip().casefold()
                    or not positive(f.get('valor')) or not same_decimal(f.get('valor'), remote.get('valor'))):
                continue
            areas = [f.get(k) for k in ('area_informada','area_total','area_privativa') if positive(f.get(k))]
            remote_areas = [remote.get(k) for k in ('area_informada','area_total','area_privativa') if positive(remote.get(k))]
            if not any(same_decimal(a, b) for a in areas for b in remote_areas):
                continue
            suggestions.append({'source': doc['source'], 'file_id': doc['file_id'],
                'reference': result['reference']['id'], 'content_sha256': result.get('content_sha256'),
                'source_project': f.get('empreendimento'), 'source_unit': f.get('unidade'),
                'source_issues': unit.get('warnings', []), 'decision': 'manual-reference-review-only',
                'evidence': ['exact-unit', 'exact-tower', 'exact-price', 'matching-area-value', 'project-title-contained'],
                'differences': [k for k in ('empreendimento','tipo','cidade','bairro')
                                if normalize(f.get(k), metadata=True) != normalize(remote.get(k), metadata=True)]})
    return suggestions


def build_plan(inventory, documents, admin, media_review, *, admin_checked_at=None):
    pools = media_pools(inventory)
    remote_by_key = defaultdict(list)
    for record in admin:
        remote_by_key[identity(record)].append(record)
    candidates_by_key = defaultdict(list)
    for doc, result in documents:
        for unit in result['units']:
            candidates_by_key[identity(unit['fields'])].append((doc, result, unit))
    entries, published_matches = [], set()
    for remote in admin:
        matches = candidates_by_key.get(identity(remote), [])
        if remote.get('status') == 'publicado':
            if matches: published_matches.add(remote['id'])
            continue
        if remote.get('status') != 'rascunho':
            continue
        assessments = []
        for doc, result, unit in matches:
            mga = doc['source'] == 'BASE-02' and unit['fields'].get('construtora') == 'MGA Construções'
            audit = (evaluate_mga if mga else evaluate)(unit, remote, source_verified=False,
                          current_admin=False, media_review=media_review)
            issues = [issue for issue in audit['issues'] if issue not in DEFERRED_CHECKS]
            if not mga and not doc.get('progress', {}).get('verified'):
                issues.append('CONTRATO_DA_FONTE_REQUER_HOMOLOGACAO')
            assessments.append({'source': doc['source'], 'file_id': doc['file_id'],
                                'reference': result['reference']['id'], 'issues': issues})
        issues = sorted({i for a in assessments for i in a['issues']}) if assessments else ['SEM_CORRESPONDENCIA_EXATA_NA_FONTE_ATUAL']
        families = issue_families(issues)
        suggestions = suggested_references(remote, documents) if not assessments else []
        if not assessments:
            stage, priority = ('reconcile-project-reference', 3) if len(suggestions) == 1 else ('confirm-source-identity', 5)
        elif not issues:
            stage, priority = 'live-preflight', 0
        elif families == ['media']:
            stage, priority = 'complete-reviewed-gallery', 1
        elif set(families) <= {'media', 'location', 'area'}:
            stage, priority = 'complete-property-evidence', 2
        else:
            stage, priority = 'verify-commercial-source', 4
        entries.append({'kind': 'existing-draft', 'id': remote['id'], 'project': remote.get('empreendimento'),
                        'unit': remote.get('unidade'), 'stage': stage, 'priority': priority, 'issues': issues,
                        'issue_families': families, 'source_assessments': assessments,
                        'suggested_references': suggestions,
                        'next_checks': sorted(DEFERRED_CHECKS), 'publication_approved': False})
    offer_count = 0
    for doc, result in documents:
        for unit in result['units']:
            offer_count += 1
            f = unit['fields']
            if remote_by_key.get(identity(f)):
                continue
            warnings = unit.get('warnings', [])
            pool = pool_for(pools, doc['source'], normalize(f.get('empreendimento'), metadata=True), f.get('torre'))
            mga = doc['source'] == 'BASE-02' and f.get('construtora') == 'MGA Construções'
            complete = fields_complete(unit) or (mga and all(f.get(k) for k in ('empreendimento','unidade','tipo','cidade','bairro','finalidade'))
                       and positive(f.get('valor')) and any(positive(f.get(k)) for k in ('area_informada','area_total','area_privativa')))
            status = normalize(unit.get('raw', {}).get('situacao', ''), metadata=True)
            unavailable = 'UNIDADE_NAO_DISPONIVEL' in warnings or status in (
                'vendido','vendida','reservado','reservada','indisponivel','alugado','alugada','bloqueado','bloqueada')
            unresolved = any(w.startswith(('COMPLEMENTO_CONFLITANTE:', 'VALOR_DESTINO_INVALIDO:')) or w in (
                'OCR_REQUER_CONFERENCIA','UNIDADE_DUPLICADA_NO_DOCUMENTO','VIGENCIA_EXPIRADA',
                'PRECO_ESCALA_NAO_CONFIRMADA','PRECO_TOTAL_INVALIDO','DISPONIBILIDADE_PENDENTE',
                'LAYOUT_REQUER_HOMOLOGACAO','NATUREZA_AREA_PENDENTE','FORA_DA_AREA_ATENDIDA') for w in warnings)
            if not mga and status != 'disponivel':
                unresolved = True
            complete = bool(complete and (f.get('endereco') or f.get('logradouro')) and
                            normalize(f.get('cidade'), metadata=True) in ('joao pessoa','cabedelo','bananeiras') and
                            (f.get('tipo') != 'apartamento' or f.get('quartos') or f.get('suites')))
            if unavailable:
                stage, priority = 'not-available-in-source', 9
            elif unresolved or (not mga and not doc.get('progress', {}).get('verified')):
                stage, priority = 'verify-commercial-source', 4
            elif not complete:
                stage, priority = 'complete-property-evidence', 3
            elif pool.get('common_only_gallery_capacity', 0) < 6:
                stage, priority = 'discover-project-media', 3
            elif pool.get('reviewed_common_only_capacity', 0) < 6:
                stage, priority = 'review-project-media', 2
            else:
                stage, priority = 'create-draft-and-live-preflight', 1
            entries.append({'kind': 'source-offer', 'source': doc['source'], 'file_id': doc['file_id'],
                            'reference': result['reference']['id'], 'project': f.get('empreendimento'),
                            'unit': f.get('unidade'), 'tower': f.get('torre'), 'stage': stage, 'priority': priority,
                            'source_issues': warnings, 'structural_fields_complete': bool(complete),
                            'media_summary': {k: v for k, v in pool.items() if k != 'source_file_ids'},
                            'publication_approved': False})
    entries.sort(key=lambda e: (e['priority'], e.get('project') or '', str(e.get('unit') or '')))
    return {'mode': 'planning-only', 'execution_allowed': False, 'admin_checked_at': admin_checked_at,
            'inventory_checked_at': inventory.get('finished_at'), 'offers_analyzed': offer_count,
            'admin_total': len(admin), 'published_admin': sum(r.get('status')=='publicado' for r in admin),
            'drafts_admin': sum(r.get('status')=='rascunho' for r in admin),
            'published_records_matching_current_offers': len(published_matches),
            'states': dict(Counter(e['stage'] for e in entries)),
            'draft_states': dict(Counter(e['stage'] for e in entries if e['kind']=='existing-draft')),
            'media_pools': [{k: v for k, v in p.items() if not k.startswith('_')} for p in pools.values()], 'entries': entries,
            'limits': 'Metadata or a snapshot never certifies publication. Recheck live source, administrative data and actual image bytes.'}
