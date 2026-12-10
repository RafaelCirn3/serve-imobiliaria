"""Auditable location repairs. AI assistance is recorded, never inferred."""
from collections import Counter
from copy import deepcopy
import re

from apps.locations.normalization import canonical_city, normalized, BRAZIL_STATES
from .extraction.document import ExtractedPage
from .extraction.reference_facts import document_complements

LOCATION_FIELDS = frozenset(('cidade', 'bairro', 'uf', 'endereco', 'logradouro', 'numero', 'cep'))


def literal_value(proposal, quote):
    if normalized(proposal['value']) in quote:
        return True
    parts = proposal.get('value_fragments', [])
    if not isinstance(parts, list) or not parts or not all(isinstance(p, str) and p.strip() for p in parts):
        return False
    if normalized(' '.join(parts)) != normalized(proposal['value']):
        return False
    cursor = 0
    for part in parts:
        position = quote.find(normalized(part), cursor)
        if position < 0:
            return False
        cursor = position + len(normalized(part))
    return True


def reconcile_locations(evidence, proposals=()):
    result = deepcopy(evidence)
    pages = [ExtractedPage(**page) for page in result['pages']]
    reference = result.get('reference', {}).get('id')
    relevant = [p for p in proposals if p.get('reference') == reference]
    projects = {u['fields'].get('empreendimento') for u in result['units']}
    single_project = len(projects) == 1 and bool(next(iter(projects), '')) and 'avulsos' not in normalized(next(iter(projects), ''))
    facts, excerpts, conflicts = document_complements(pages, next(iter(projects)) if single_project else '') if single_project else ({}, [], [])
    events = []
    for unit in result['units']:
        fields = unit['fields']
        raw = unit.setdefault('raw', {})
        trace = raw.setdefault('resolucoes_localidade', [])
        for field in sorted(LOCATION_FIELDS & facts.keys()):
            value = facts[field]
            if fields.get(field):
                if normalized(fields[field]) != normalized(value):
                    unit['warnings'] = sorted(set(unit['warnings']) | {'COMPLEMENTO_CONFLITANTE:'+field})
                continue
            proof = next(e for e in excerpts if e['field'] == field and e['value'] == value)
            event = {'field': field, 'before': fields.get(field), 'after': value,
                     'method': 'document-rule', 'assistance': 'deterministic',
                     'reference': reference, 'source_sha256': result['content_sha256'],
                     'page': proof['page'], 'excerpt': proof['excerpt'], 'status': 'applied'}
            fields[field] = value
            trace.append(event)
            events.append(event)
        for proposal in relevant:
            if proposal.get('unit') and proposal['unit'] != fields.get('unidade'):
                continue
            if proposal.get('project') and proposal['project'] != fields.get('empreendimento'):
                continue
            event = {**proposal, 'status': 'rejected'}
            field, value = proposal.get('field'), proposal.get('value')
            page = next((p for p in pages if p.number == proposal.get('page')), None)
            quote = normalized(proposal.get('excerpt'))
            ambiguous = len({normalized(p.get('value')) for p in relevant if p.get('field') == field and p.get('unit') == proposal.get('unit') and p.get('reviewed_by')}) > 1
            reason = None
            if field not in LOCATION_FIELDS or not isinstance(value, str) or not value.strip() or len(value) > 255:
                reason = 'INVALID_FIELD_OR_VALUE'
            elif proposal.get('source_sha256') != result['content_sha256']:
                reason = 'SOURCE_CHANGED'
            elif not proposal.get('reviewed_by') or proposal.get('review_state') != 'reviewed' or proposal.get('assistance') not in ('ai-assisted', 'manual'):
                reason = 'REVIEW_REQUIRED'
            elif not proposal.get('unit') and not single_project:
                reason = 'UNIT_SCOPE_REQUIRED'
            elif proposal.get('unit') and not proposal.get('project') and sum(u['fields'].get('unidade')==proposal['unit'] for u in result['units']) > 1:
                reason = 'AMBIGUOUS_UNIT_SCOPE'
            elif ambiguous:
                reason = 'CONFLICTING_PROPOSALS'
            elif not page or not quote or quote not in normalized(page.text) or not literal_value(proposal, quote):
                reason = 'LITERAL_DOCUMENT_EVIDENCE_REQUIRED'
            elif (field == 'uf' and value not in BRAZIL_STATES) or (field == 'cidade' and not canonical_city(value)) or (field == 'cep' and not re.fullmatch(r'\d{8}', value)):
                reason = 'INVALID_LOCATION'
            elif fields.get(field) == value:
                reason = 'ALREADY_RESOLVED'
            elif fields.get(field) and ('expected_before' not in proposal or proposal['expected_before'] != fields[field]):
                reason = 'EXISTING_VALUE_PRESERVED'
            if reason:
                event['reason'] = reason
            else:
                event.update(status='applied', before=fields.get(field), after=value, method='reviewed-document-complement')
                fields[field] = value
                trace.append(event)
            events.append(event)
        unit['warnings'] = sorted(w for w in set(unit['warnings']) if w != 'FORA_DA_AREA_ATENDIDA'
            and not (w.startswith('CAMPO_PENDENTE:') and fields.get(w.split(':', 1)[1])))
        for field in ('cidade', 'bairro', 'uf'):
            if not fields.get(field):
                unit['warnings'] = sorted(set(unit['warnings']) | {'CAMPO_PENDENTE:'+field})
    return result, events


def resolution_summary(events):
    applied = [e for e in events if e['status'] == 'applied']
    return {'resolved_fields': len(applied), 'fields_filled': sum(not e.get('before') for e in applied),
            'fields_corrected': sum(bool(e.get('before')) for e in applied),
            'by_assistance': dict(Counter(e['assistance'] for e in applied)),
            'by_field': dict(Counter(e['field'] for e in applied)),
            'rejected': dict(Counter(e.get('reason') for e in events if e['status'] == 'rejected')),
            'publication_approved': False}
