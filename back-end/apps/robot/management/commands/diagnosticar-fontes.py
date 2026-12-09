import importlib
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.robot.source_diagnostics import diagnose_sources


class Command(BaseCommand):
    help = 'Quantifica pendências por fonte e referência sem alterar o catálogo.'

    def add_arguments(self, parser):
        parser.add_argument('--input-report', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)

    def handle(self, **options):
        source = options['input_report'].resolve()
        output = options['output'].resolve()
        report = json.loads(source.read_text(encoding='utf-8'))
        resolve = importlib.import_module('apps.robot.management.commands.reprocessar-fontes').evidence_path
        paths = [(d, resolve(d['evidence_file'], source)) for d in report['documents']
                 if d.get('evidence_file') and not d.get('error')]
        if output in {source, *(p for _, p in paths)}:
            raise CommandError('A saída deve preservar o relatório e suas evidências.')
        documents = [(d, json.loads(p.read_text(encoding='utf-8'))) for d, p in paths]
        result = diagnose_sources(report['sources'], documents)
        result['input_report'] = str(source)
        writer = importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        writer(output, result)
        self.stdout.write(f"{len(result['sources'])} fontes; {result['total_candidates']} candidatos diagnosticados.")
