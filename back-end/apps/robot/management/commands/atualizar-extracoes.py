"""Refresh selected current tables, reusing only checksum-matched evidence."""

import hashlib
import importlib
import json
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from apps.robot.drive import drive_service
from apps.robot.extraction.document import DocumentExtractor
from apps.robot.extraction.service import inspect_table
from apps.robot.extraction.reporting import audit_result
from apps.robot.profile_defaults import PROFILES, COMPANIES
from apps.robot.scope_report import selected, version_state


class Command(BaseCommand):
    help = 'Atualiza extrações pelo inventário atual; nenhuma escrita remota.'

    def add_arguments(self, parser):
        parser.add_argument('--inventory', type=Path, required=True)
        parser.add_argument('--input-report', type=Path, required=True)
        parser.add_argument('--cache-dir', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)

    def handle(self, **options):
        if options['output'].resolve() in (options['input_report'].resolve(), options['inventory'].resolve()):
            raise CommandError('A saída deve preservar os arquivos de entrada.')
        inventory = json.loads(options['inventory'].read_text(encoding='utf-8'))
        old = json.loads(options['input_report'].read_text(encoding='utf-8'))
        if inventory.get('status') != 'complete':
            raise CommandError('Atualização exige inventário completo; preserve fontes que falharam.')
        command = importlib.import_module('apps.robot.management.commands.extrair-fontes').Command
        baseline = {(d['source'], d['file_id']): d for d in old['documents']}
        active = {(s['code'], f['id']) for s in inventory['sources'] for f in s['files'] if selected(f)}
        report = {'mode': 'refresh-preview', 'status': 'running', 'started_at': timezone.now().isoformat(),
                  'sources': [], 'documents': [], 'errors': [], 'refreshed': 0, 'reused': 0,
                  'historical_documents': [d for key, d in baseline.items() if key not in active]}
        service = None
        resolve = importlib.import_module('apps.robot.management.commands.reprocessar-fontes').evidence_path
        extractor = DocumentExtractor(cache_dir=options['cache_dir']/'pages', progress=self.stdout.write)
        names = {c.key: c.name for c in COMPANIES}
        for source in inventory['sources']:
            code = source['code']
            profile = next(p for p in PROFILES if p['code'] == code)
            tables = [f for f in source['files'] if selected(f)]
            summary = {'code': code, 'folder_id': source['folder_id'], 'files': len(source['files']), 'tables': len(tables)}
            report['sources'].append(summary)
            for item in tables:
                prior = baseline.get((code, item['id']))
                reusable = False
                if prior and prior.get('evidence_file') and not prior.get('error'):
                    try:
                        existing = resolve(prior['evidence_file'], options['input_report'].resolve())
                        reusable = (existing.exists() and prior['filename'] == item['name']
                                    and prior.get('project', '') == item.get('project_identity', {}).get('name', '')
                                    and version_state(item, prior, options['cache_dir']) == 'verified')
                    except (OSError, ValueError):
                        reusable = False
                if reusable:
                    report['documents'].append({**prior, 'evidence_file': str(existing)})
                    report['reused'] += 1
                    continue
                row = {'source': code, 'file_id': item['id'], 'filename': item['name'], 'drive_url': item['url'],
                       'project': item.get('project_identity', {}).get('name', ''), 'mime_type': item['mime_type'], 'size': item.get('size')}
                report['documents'].append(row)
                self.stdout.write(f"{code}: extraindo {item['name']}")
                command.write_report(options['output'], report)
                try:
                    if service is None:
                        service = drive_service()
                    content = command.download(service, item, options['cache_dir'])
                    identity = item.get('project_identity', {})
                    context = {'origem_comercial': profile['origin'], 'empreendimento': identity.get('name', '')}
                    developers = identity.get('developers', [])
                    if len(developers) == 1 and not identity.get('developer_confidence', {}).get('revisao', True):
                        context['construtora'] = names.get(developers[0], developers[0])
                    filename = item['name']
                    if 'spreadsheet' in item['mime_type'] and not Path(filename).suffix:
                        filename += '.xlsx'
                    result = inspect_table(content, filename, context, source_folder_id=source['folder_id'], extractor=extractor)
                    evidence = options['output'].parent/(options['output'].stem+'-documents')/(hashlib.sha256(item['id'].encode()).hexdigest()+'.json')
                    command.write_report(evidence, result)
                    row.update(evidence_file=str(evidence), parser=result['parser_version'], units=len(result['units']),
                               warnings=result['warnings'], **audit_result(result))
                    report['refreshed'] += 1
                    self.stdout.write(f"  {len(result['units'])} candidatos")
                except Exception as exc:
                    row['error'] = type(exc).__name__
                    report['errors'].append({'source': code, 'file_id': item['id'], 'error': type(exc).__name__})
                command.write_report(options['output'], report)
            docs = [d for d in report['documents'] if d['source'] == code]
            summary.update(status='partial' if any(d.get('error') for d in docs) else 'complete',
                           processed=len(docs), units=sum(d.get('units', 0) for d in docs))
        report.update(status='partial' if report['errors'] else 'complete', finished_at=timezone.now().isoformat())
        command.write_report(options['output'], report)
        self.stdout.write(f"{report['refreshed']} atualizadas; {report['reused']} reutilizadas; {len(report['errors'])} falhas.")
