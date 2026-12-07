"""Reconcile known complementary references without mixing commercial offers."""

from collections import defaultdict
from decimal import Decimal, InvalidOperation


FIELDS = ('tipo', 'tipologia', 'quartos', 'suites', 'endereco', 'previsao_entrega')


def number(value):
    try:
        return Decimal(str(value)) if value not in (None, '') else None
    except InvalidOperation:
        return None


def reconcile_eloy(results):
    donors = defaultdict(list)
    for source, file_id, result in results:
        reference = result['reference']['id']
        if source != '06' or not reference.startswith('06:eloy-residence:financiamento-torre-'):
            continue
        for unit in result['units']:
            f = unit['fields']
            if (not f.get('unidade') or not f.get('torre') or not number(f.get('area_informada'))
                    or reference != f"06:eloy-residence:financiamento-torre-{f['torre'].lower()}"
                    or 'OCR_REQUER_CONFERENCIA' in unit['warnings']
                    or 'UNIDADE_DUPLICADA_NO_DOCUMENTO' in unit['warnings']):
                continue
            donors[(f['unidade'], f['torre'])].append((file_id, result, unit))
    report = []
    for source, file_id, result in results:
        if source != '06' or result['reference']['id'] != '06:eloy-residence:comercial':
            continue
        for unit in result['units']:
            f = unit['fields']
            matching = donors.get((f.get('unidade'), f.get('torre')), [])
            if not matching:
                continue
            entry = {'unit': f.get('unidade'), 'tower': f.get('torre'), 'target_file_id': file_id,
                     'target_sha256': result['content_sha256'], 'applied_fields': [], 'conflicts': []}
            if len(matching) != 1:
                entry['decision'] = 'ambiguous-donors'
                report.append(entry)
                continue
            donor_id, document, donor = matching[0]
            df = donor['fields']
            entry.update(donor_file_id=donor_id, donor_sha256=document['content_sha256'],
                         donor_reference=document['reference']['id'])
            if number(f.get('area_informada')) != number(df.get('area_informada')):
                entry['decision'] = 'area-missing-or-conflicting'
                report.append(entry)
                continue
            for field in FIELDS:
                value = df.get(field)
                if value in (None, '') or f'COMPLEMENTO_CONFLITANTE:{field}' in donor['warnings']:
                    continue
                if f.get(field) not in (None, '') and f[field] != value:
                    entry['conflicts'].append(field)
                    warning = f'COMPLEMENTO_CONFLITANTE:{field}'
                    if warning not in unit['warnings']:
                        unit['warnings'].append(warning)
                elif f.get(field) in (None, ''):
                    f[field] = value
                    entry['applied_fields'].append(field)
            entry['decision'] = 'structural-only-commercial-offers-preserved'
            # Compare explicitly, but never copy financing prices or certify scale.
            abbreviated = number(str(unit['raw'].get('preco_original') or '').replace(',', '.'))
            entry['price_scale_comparison'] = ('equal-at-1000' if abbreviated and
                abbreviated*1000 == number(df.get('valor')) else 'different-or-unavailable')
            unit['raw']['conciliacao_referencias'] = [{**entry, 'donor_page': donor.get('page'),
                'donor_row': donor.get('row'), 'donor_cells': donor['raw'].get('celulas', [])}]
            unit['warnings'] = sorted({w for w in unit['warnings'] if not
                (w.startswith('CAMPO_PENDENTE:') and f.get(w.split(':', 1)[1]))})
            report.append(entry)
    return report
