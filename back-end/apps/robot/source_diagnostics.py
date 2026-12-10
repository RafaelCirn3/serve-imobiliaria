"""Evidence-based source queues. Source names never establish a developer."""

from collections import Counter

from .extraction.coverage import fields_complete, positive


SOURCE_NAMES = {
    'BASE-01': 'Alliance', 'BASE-02': 'MGA', '01': 'ARC Space', '02': 'DRX',
    '03': 'Urban Prime', '04': 'Pirâmide', '05': 'MOSS / Icon',
    '06': 'Compartilhado', '07': 'TF', '08': 'Brascon avulsos',
    '09': 'Elevare', '10': 'Bauten', '11': 'Mídia complementar',
    '12': 'Avulsos Holanda', '13': 'Gold Hotel Tambaú', '14': 'Gold Hotel Bessa',
}


def diagnose_sources(sources, documents):
    rows = []
    for source in sources:
        refs = {}
        for document, evidence in documents:
            if document['source'] != source['code']:
                continue
            reference = evidence.get('reference', {})
            key = reference.get('id') or document['file_id']
            row = refs.setdefault(key, {
                'reference': key, 'project': reference.get('canonical_name', document.get('project', '')),
                'candidates': 0, 'unavailable': 0, 'fields_complete': 0,
                'developer_labels_in_fields': Counter(), 'blockers': Counter(), 'documents': [],
                'resolutions_by_assistance': Counter(), 'resolutions_by_field': Counter(), 'ai_assisted_candidates': 0,
                'census_verified_documents': 0,
            })
            row['documents'].append({'file_id': document['file_id'],
                'content_sha256': evidence['content_sha256'], 'parser': evidence['parser_version']})
            row['census_verified_documents'] += bool(document.get('progress', {}).get('verified'))
            for unit in evidence['units']:
                fields = unit['fields']
                row['candidates'] += 1
                row['fields_complete'] += fields_complete(unit)
                resolutions = [e for e in unit.get('raw', {}).get('resolucoes_localidade', []) if e.get('status')=='applied']
                row['resolutions_by_assistance'].update(e['assistance'] for e in resolutions)
                row['resolutions_by_field'].update(e['field'] for e in resolutions)
                row['ai_assisted_candidates'] += any(e['assistance']=='ai-assisted' for e in resolutions)
                if fields.get('construtora'):
                    row['developer_labels_in_fields'][fields['construtora']] += 1
                warnings = set(unit.get('warnings', [])) | set(evidence.get('warnings', []))
                if 'UNIDADE_NAO_DISPONIVEL' in warnings:
                    row['unavailable'] += 1
                    continue  # Sold/reserved stock is not an enrichment task.
                for field in ('empreendimento', 'unidade', 'tipo', 'finalidade', 'cidade', 'bairro'):
                    if not fields.get(field):
                        warnings.add('CAMPO_PENDENTE:' + field)
                if not positive(fields.get('valor')):
                    warnings.add('PRECO_TOTAL_PENDENTE')
                if not (positive(fields.get('area_total')) or positive(fields.get('area_privativa'))):
                    warnings.add('NATUREZA_AREA_PENDENTE')
                row['blockers'].update(warnings)
        blockers = Counter()
        for row in refs.values():
            blockers.update(row['blockers'])
            row['blockers'] = dict(sorted(row['blockers'].items(), key=lambda item: (-item[1], item[0])))
            row['developer_labels_in_fields'] = dict(row['developer_labels_in_fields'])
            row['resolutions_by_assistance'] = dict(row['resolutions_by_assistance'])
            row['resolutions_by_field'] = dict(row['resolutions_by_field'])
        closed = source.get('progress', {}).get('fully_complete', False)
        rows.append({'source': source['code'], 'source_name': SOURCE_NAMES.get(source['code'], source['code']),
            'tables': source.get('tables', 0), 'candidates': sum(r['candidates'] for r in refs.values()),
            'failed_documents': source.get('failed_documents', 0),
            'mapping_status': source.get('progress', {}).get('mapping_status', 'pending'),
            'state': 'monitor-audited-version' if closed else 'media-only' if not source.get('tables') else 'pending',
            'main_blockers': {} if closed else dict(sorted(blockers.items(), key=lambda item: (-item[1], item[0]))),
            'historical_warnings_only': bool(closed),
            'references': sorted(refs.values(), key=lambda r: (r['candidates'] - r['unavailable'], r['reference']))})
    return {'scope': 'document-offers-not-unique-properties', 'publication_approved': False,
        'developer_rule': 'Field labels are reported without inferring a developer from the source folder.',
        'blocker_rule': 'Each reason counts once per candidate; unavailable offers are excluded from remediation counts.',
        'sources': rows, 'total_candidates': sum(r['candidates'] for r in rows)}
