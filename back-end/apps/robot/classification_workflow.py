"""Metadata replay and scoped review queues; never approves a publication."""
from collections import Counter, defaultdict
from copy import deepcopy
from types import SimpleNamespace
import re
from django.utils import timezone
from .mapping import annotate_inventory
from .profiles import IMAGE_MIMES, ENGINE_VERSION, normalize, confidence
from .media_identification import media_scope, private_context


def counts(inventory):
    files = [f for s in inventory['sources'] for f in s['files']]
    return {'files': len(files), 'classified': sum(bool(f['classification'].get('categoria')) for f in files),
            'pending_classification': sum(not f['classification'].get('categoria') and not f['classification'].get('excluido') for f in files),
            'excluded': sum(bool(f['classification'].get('excluido')) for f in files)}


def content_key(item):
    project = item.get('project_identity', {})
    if not project.get('key') or project.get('project_confidence', {}).get('revisao', True):
        return None
    sha = item.get('sha256_checksum')
    md5 = item.get('md5_checksum')
    checksum = sha if isinstance(sha, str) and re.fullmatch(r'[a-f0-9]{64}', sha) else md5
    if not isinstance(checksum, str) or not re.fullmatch(r'[a-f0-9]{32}|[a-f0-9]{64}', checksum) or not item.get('size'):
        return None
    return (project['key'], 'sha256' if checksum == sha else 'md5', checksum, item['size'], item['mime_type'])


def replay_classification(inventory, reviewed_sources=()):
    result = deepcopy(inventory)
    previous_reviews = {}
    for source in inventory['sources']:
        for item in source['files']:
            proof = item.get('content_review', {})
            sha = item.get('sha256_checksum', '')
            if (proof.get('approved') is True and proof.get('sha256') == sha
                    and isinstance(sha, str) and re.fullmatch(r'[a-f0-9]{64}', sha)
                    and proof.get('basis') == 'reviewed-source-sha256-project-category'
                    and proof.get('scope') == 'inventory-version-only'):
                previous_reviews[(source['code'], item['id'])] = (
                    sha, item.get('project_identity', {}).get('key'),
                    item.get('classification', {}).get('categoria'), deepcopy(proof))
    result['classification_replay'] = {'engine': ENGINE_VERSION, 'classified_at': timezone.now().isoformat(),
                                       'before': counts(inventory), 'network_used': False}
    groups = defaultdict(list)
    for source in result['sources']:
        annotate_inventory(SimpleNamespace(pk=None, nome=source['code'], pasta_id=source['folder_id'], perfil={}),
                           source['folders'], source['files'])
        for item in source['files']:
            item['source_code'] = source['code']
            key = content_key(item)
            if key and item['mime_type'] in IMAGE_MIMES and not item['classification'].get('excluido'):
                groups[key].append(item)
    inherited = 0
    for key, files in groups.items():
        categories = {f['classification']['categoria'] for f in files if f['classification'].get('categoria')}
        if len(categories) > 1:
            for item in files:
                item['classification']['content_category_conflict'] = sorted(categories)
            continue
        if len(categories) != 1 or next(iter(categories)) not in ('fachada', 'lazer'):
            continue
        category = next(iter(categories))
        origin = next(f for f in files if f['classification'].get('categoria') == category)
        if private_context(origin):
            continue
        for item in files:
            c = item['classification']
            if c.get('categoria') or c.get('motivo') == 'AMBIGUOUS_CATEGORY' or private_context(item):
                continue
            c.update(categoria=category, motivo='SAME_PROJECT_CHECKSUM_CATEGORY', pontuacao=95,
                     candidato_selecionado=True, elegivel_anuncio=False)
            c['regras'].append('SAME_PROJECT_CHECKSUM_CATEGORY')
            c['evidencias'].append({'regra': 'SAME_PROJECT_CHECKSUM_CATEGORY', 'source_file_id': origin['id'],
                                   'project_key': key[0], 'checksum_kind': key[1], 'checksum': key[2]})
            c['confianca_categoria'] = confidence(95, c['evidencias'], 'SAME_PROJECT_CHECKSUM_CATEGORY',
                'Mesmo checksum e empreendimento; categoria herdada, conteúdo não vistoriado por esta regra.')
            c['motivos_revisao'] = [r for r in c.get('motivos_revisao', []) if r not in ('VISUAL_CLASSIFICATION_REQUIRED', 'CATEGORY_OR_SOURCE_REVIEW')]
            c['revisao'] = bool(c['motivos_revisao'])
            c['status_decisao'] = 'REVISAO' if c['revisao'] else 'SELECIONADO'
            inherited += 1
    for source in result['sources']:
        for item in source['files']:
            item['media_scope'] = media_scope(item)
            item['content_review'] = {'approved': False, 'basis': 'not-reviewed'}
            if item['media_scope']['kind'] != 'project-common-areas':
                continue
            previous = previous_reviews.get((source['code'], item['id']))
            if (previous and previous[0] == item.get('sha256_checksum')
                    and previous[1] and previous[1] == item.get('project_identity', {}).get('key')
                    and previous[2] == item['classification'].get('categoria')
                    and not item.get('project_identity', {}).get('project_confidence', {}).get('revisao', True)):
                item['content_review'] = previous[3]
            for proof in reviewed_sources:
                if (proof.get('approved') is True and proof.get('scope') == 'project-common-areas'
                        and isinstance(proof.get('source_sha256'), str) and re.fullmatch(r'[a-f0-9]{64}', proof['source_sha256'])
                        and proof['source_sha256'] == item.get('sha256_checksum')
                        and normalize(proof.get('project'), metadata=True) == normalize(item.get('project_identity', {}).get('name'), metadata=True)
                        and proof.get('category') == item['classification'].get('categoria')):
                    item['content_review'] = {'approved': True, 'basis': 'reviewed-source-sha256-project-category',
                                              'sha256': proof['source_sha256'], 'scope': 'inventory-version-only'}
    result['classification_replay'].update(after=counts(result), inherited_by_checksum=inherited)
    return result


def review_queue(inventory):
    groups, stages = {}, Counter()
    for source in inventory['sources']:
        for item in source['files']:
            c, scope = item['classification'], item.get('media_scope', media_scope(item))
            if c.get('excluido'):
                stage = 'technical-complement' if c.get('motivo') == 'TECHNICAL_DOCUMENT' else 'excluded'
            elif c.get('categoria') == 'tabela_precos':
                stage = 'commercial-document'
            elif c.get('content_category_conflict'):
                stage = 'resolve-category-conflict'
            elif item.get('project_identity', {}).get('project_confidence', {}).get('revisao', True):
                stage = 'identify-project'
            elif item['mime_type'] not in IMAGE_MIMES:
                stage = 'document-review'
            elif c.get('requires_conversion'):
                stage = 'convert-and-review'
            elif not c.get('categoria'):
                stage = 'visual-classification'
            elif scope.get('requires_reference_link') or scope['requires_unit_link']:
                stage = 'link-unit-or-typology'
            elif item.get('content_review', {}).get('approved'):
                stage = 'reviewed-source-content'
            else:
                stage = 'visual-review'
            stages[stage] += 1
            if stage in ('excluded', 'technical-complement', 'commercial-document'):
                continue
            key = (content_key(item) or (source['code'], item['id']), stage, scope.get('kind'),
                   scope.get('unit'), tuple(scope.get('units', [])), scope.get('tower'), tuple(scope.get('towers', [])),
                   tuple(item.get('unit_context', [])))
            entry = groups.setdefault(key, {'stage': stage, 'source': source['code'],
                'project': item.get('project_identity', {}).get('name'), 'scope': scope,
                'category': c.get('categoria'), 'files': [], 'publication_approved': False})
            entry['files'].append({'source': source['code'], 'file_id': item['id'], 'name': item['name'],
                                   'url': item.get('url'), 'folder_path': item.get('folder_path'), 'mime_type': item['mime_type']})
    priority = {'reviewed-source-content': 0, 'visual-review': 1, 'link-unit-or-typology': 2,
                'visual-classification': 3, 'convert-and-review': 4, 'identify-project': 5,
                'resolve-category-conflict': 6, 'document-review': 7}
    entries = sorted(groups.values(), key=lambda g: (priority[g['stage']], g['project'] or '', g['files'][0]['file_id']))
    return {'files_by_stage': dict(stages), 'review_tasks_after_scoped_deduplication': len(entries),
            'files_in_review_tasks': sum(len(e['files']) for e in entries),
            'duplicate_review_occurrences_saved': sum(len(e['files'])-1 for e in entries), 'entries': entries}
