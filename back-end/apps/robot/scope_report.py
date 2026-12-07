"""Reconcile a current inventory with extraction evidence and administrative stock."""

from collections import Counter
import hashlib
import re


def selected(item):
    return item.get('classification', {}).get('categoria') == 'tabela_precos' and not item['classification'].get('excluido')


def version_state(item, document, cache_dir):
    digest = document.get('content_sha256')
    if not digest:
        return 'unverified'
    if item.get('sha256_checksum'):
        return 'verified' if item['sha256_checksum'] == digest else 'changed'
    if item.get('md5_checksum') and re.fullmatch(r'[\w-]{1,128}', item['id']):
        for path in cache_dir.glob(item['id']+'-*'):
            if path.is_file() and path.stat().st_size <= 32*1024*1024:
                content = path.read_bytes()
                if hashlib.sha256(content).hexdigest() == digest:
                    return 'verified' if hashlib.md5(content).hexdigest() == item['md5_checksum'] else 'changed'
    return 'unverified'


def build_scope(inventory, extraction, admin, cache_dir):
    documents = {(d['source'], d['file_id']): d for d in extraction['documents']}
    sources, all_ids, table_ids, pending = [], set(), set(), []
    for source in inventory['sources']:
        code, files = source['code'], source['files']
        all_ids.update(f['id'] for f in files)
        tables = [f for f in files if selected(f)]
        table_ids.update(f['id'] for f in tables)
        row = {'source': code, 'folders': len(source['folders']), 'files': len(files),
               'files_classified': sum(bool(f.get('classification', {}).get('categoria')) for f in files),
               'files_without_category': sum(not f.get('classification', {}).get('categoria') for f in files),
               'files_classification_pending': sum(not f.get('classification', {}).get('categoria') and not f.get('classification', {}).get('excluido') for f in files),
               'files_excluded': sum(bool(f.get('classification', {}).get('excluido')) for f in files),
               'selected_tables': len(tables), 'mapped_tables': 0, 'tables_to_extract': 0,
               'mapped_version_verified': 0, 'changed_versions': 0, 'version_unverified': 0,
               'candidates': 0, 'failed_tables': 0, 'empty_tables': 0, 'tables_with_verified_census': 0,
               'offers_with_verified_census': 0}
        for item in tables:
            doc = documents.get((code, item['id']))
            mapped = bool(doc and not doc.get('error') and doc.get('units', 0) > 0)
            state = version_state(item, doc, cache_dir) if doc else 'unprocessed'
            row['mapped_tables'] += mapped
            row['candidates'] += doc.get('units', 0) if doc and not doc.get('error') else 0
            row['failed_tables'] += bool(doc and doc.get('error'))
            row['empty_tables'] += bool(doc and not doc.get('error') and doc.get('units', 0) == 0)
            if not mapped or state == 'changed':
                row['tables_to_extract'] += 1
                pending.append({'source': code, 'file_id': item['id'], 'filename': item['name'],
                                'reason': state if state == 'changed' or not doc else 'failed-or-empty', 'item': item})
            if mapped:
                row['mapped_version_verified'] += state == 'verified'
                row['changed_versions'] += state == 'changed'
                row['version_unverified'] += state == 'unverified'
                if state == 'verified' and doc.get('progress', {}).get('verified'):
                    row['tables_with_verified_census'] += 1
                    row['offers_with_verified_census'] += doc['progress'].get('matched_offers', 0)
        old = next((s for s in extraction['sources'] if s['code'] == code), {})
        row['unit_census_verified'] = (old.get('progress', {}).get('mapping_status') == 'verified'
                                      and not row['tables_to_extract'] and row['mapped_version_verified'] == len(tables))
        sources.append(row)
    counts = Counter(r['status'] for r in admin)
    totals = {key: sum(s[key] for s in sources) for key in
              ('folders', 'files', 'selected_tables', 'mapped_tables', 'tables_to_extract',
               'mapped_version_verified', 'changed_versions', 'version_unverified', 'candidates', 'failed_tables', 'empty_tables',
               'files_classified', 'files_without_category', 'files_classification_pending', 'files_excluded',
               'tables_with_verified_census', 'offers_with_verified_census')}
    totals['tables_without_verified_census'] = totals['selected_tables']-totals['tables_with_verified_census']
    totals.update(sources_scanned=len(sources), unique_files=len(all_ids), unique_selected_tables=len(table_ids),
                  files_metadata_mapped=len(all_ids), published_admin=counts['publicado'], drafts_admin=counts['rascunho'],
                  admin_total=len(admin), other_admin_statuses={k: v for k, v in counts.items() if k not in ('publicado', 'rascunho')})
    return {'inventory_complete': inventory.get('status') == 'complete', 'inventory_checked_at': inventory.get('finished_at'),
            'totals': totals, 'sources': sources, 'tables_pending': pending,
            'definitions': {'mapped_tables': 'Selected table files that returned candidates; does not certify all units.',
                            'tables_to_extract': 'Unprocessed/failed/empty selected tables, or changed versions.',
                            'unique_files': 'Distinct Drive file IDs; files counts occurrences across source roots.',
                            'candidates': 'Offers including unavailable/duplicate/pending rows, not unique publishable properties.',
                            'files_metadata_mapped': 'Metadata inventoried; media contents have not all been reviewed.'}}
