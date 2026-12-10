"""Repair location evidence locally, preserving commercial fields and originals."""
import hashlib
import importlib
import json
from pathlib import Path
from collections import Counter

from django.core.management.base import BaseCommand, CommandError
from apps.robot.assisted_resolution import reconcile_locations, resolution_summary, LOCATION_FIELDS
from apps.robot.extraction.reporting import audit_result
from apps.robot.source_diagnostics import diagnose_sources


class Command(BaseCommand):
    help = 'Concilia localidades documentadas e mede complementos revisados de IA, sem publicar.'

    def add_arguments(self, parser):
        parser.add_argument('--input-report', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--revisoes', type=Path)

    def handle(self, *args, **options):
        original, output = options['input_report'].resolve(), options['output'].resolve()
        if original == output or original.parent != output.parent:
            raise CommandError('Use uma saída diferente no mesmo diretório do relatório de entrada.')
        replay = importlib.import_module('apps.robot.management.commands.reprocessar-fontes')
        write = importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        try:
            baseline = json.loads(original.read_text(encoding='utf-8'))
            proposals = json.loads(options['revisoes'].read_text(encoding='utf-8')) if options['revisoes'] else []
            if not isinstance(proposals, list) or not all(isinstance(p, dict) for p in proposals):
                raise ValueError('As revisões devem ser uma lista.')
            target = output.parent / (output.stem+'-documents')
            paths = [replay.evidence_path(d['evidence_file'], original) for d in baseline['documents'] if d.get('evidence_file')]
            if any(p.is_relative_to(target) for p in paths):
                raise ValueError('A saída substituiria evidências originais.')
            events, documents, counts = [], [], Counter()
            for document in baseline['documents']:
                if not document.get('evidence_file'):
                    continue
                before = json.loads(replay.evidence_path(document['evidence_file'], original).read_text(encoding='utf-8'))
                result, changes = reconcile_locations(before, proposals)
                for old, new in zip(before['units'], result['units'], strict=True):
                    assert {k:v for k,v in old['fields'].items() if k not in LOCATION_FIELDS} == {k:v for k,v in new['fields'].items() if k not in LOCATION_FIELDS}
                path = target / (hashlib.sha256(document['file_id'].encode()).hexdigest()+'.json')
                write(path, result)
                document.update(evidence_file=str(path), **audit_result(result))
                events.extend({**e, 'source':document['source'], 'file_id':document['file_id']} for e in changes)
                counts[document['source']] += sum(e['status']=='applied' for e in changes)
                documents.append((document, result))
            baseline.update(mode='location-reconciliation', input_report=str(original), resolution_summary=resolution_summary(events),
                            resolutions=events, location_fields_filled_by_source=dict(counts), commercial_fields_unchanged=True,
                            publication_approved=False, imported=0)
            baseline['unmatched_proposals'] = [p.get('id') for p in proposals if p.get('id') not in {e.get('id') for e in events}]
            from apps.robot.extraction.coverage import source_progress, work_queue
            for source in baseline['sources']:
                source['progress'] = source_progress(source, [d for d in baseline['documents'] if d['source']==source['code']])
            baseline['work_queue'] = work_queue(baseline['sources'])
            write(output, baseline)
            diagnostic = diagnose_sources(baseline['sources'], documents)
            write(output.with_name(output.stem+'-diagnostico.json'), diagnostic)
        except (OSError, ValueError, KeyError, TypeError, AssertionError) as exc:
            raise CommandError(f'Conciliação interrompida: {type(exc).__name__}: {exc}') from None
        self.stdout.write(json.dumps(baseline['resolution_summary'], ensure_ascii=True))
        self.stdout.write(f'Documentos: {len(documents)}. Campos por fonte: {dict(counts)}. Originais e valores preservados.')
