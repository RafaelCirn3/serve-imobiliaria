import json
import importlib
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from apps.robot.scope_report import build_scope


class Command(BaseCommand):
    help = 'Consolida inventário, extrações e estoque sem alterações remotas.'

    def add_arguments(self, parser):
        parser.add_argument('--inventory', required=True, type=Path)
        parser.add_argument('--extraction', required=True, type=Path)
        parser.add_argument('--admin', required=True, type=Path)
        parser.add_argument('--cache-dir', required=True, type=Path)
        parser.add_argument('--output', required=True, type=Path)

    def handle(self, **options):
        if options['output'].resolve() in [options[key].resolve() for key in ('inventory', 'extraction', 'admin')]:
            raise CommandError('O relatório deve preservar os arquivos de entrada.')
        def read(key):
            return json.loads(options[key].read_text(encoding='utf-8'))
        report = build_scope(read('inventory'), read('extraction'), read('admin')['results'], options['cache_dir'])
        importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report(options['output'], report)
        self.stdout.write(json.dumps(report['totals']))
