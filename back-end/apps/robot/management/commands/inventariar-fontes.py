"""Persist a complete classified inventory for delta extraction and scope reports."""
import importlib
from pathlib import Path
from types import SimpleNamespace
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.robot.drive import drive_service, scan_source
from apps.robot.sources import DEFAULT_SOURCES
from apps.robot.profile_defaults import PROFILES


class Command(BaseCommand):
    help = 'Inventaria todas as fontes em JSON, sem download de mídias nem escrita remota.'

    def add_arguments(self, parser):
        parser.add_argument('--output', required=True, type=Path)

    def handle(self, **options):
        write = importlib.import_module('apps.robot.management.commands.extrair-fontes').Command.write_report
        report = {'started_at': timezone.now().isoformat(), 'status': 'running', 'sources': [], 'errors': []}
        service = drive_service()
        for (name, folder), profile in zip(DEFAULT_SOURCES, PROFILES):
            code = profile['code']
            self.stdout.write(f'Inventariando {code}.')
            try:
                folders, files = scan_source(service, SimpleNamespace(pk=None, nome=name, pasta_id=folder, perfil={}),
                                             progress=self.stdout.write)
                report['sources'].append({'code': code, 'folder_id': folder, 'folders': folders, 'files': files})
            except Exception as exc:
                report['errors'].append({'source': code, 'type': type(exc).__name__})
            write(options['output'], report)
        report.update(status='partial' if report['errors'] else 'complete', finished_at=timezone.now().isoformat())
        write(options['output'], report)
        self.stdout.write(f"{len(report['sources'])} fontes inventariadas; {len(report['errors'])} falhas.")
