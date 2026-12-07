import importlib
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase


class RefreshTests(SimpleTestCase):
    def test_same_version_reuses_existing_evidence_without_drive_and_archives_removed_table(self):
        module = importlib.import_module('apps.robot.management.commands.atualizar-extracoes')
        with TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = root/'table.json'
            evidence.write_text('{}', encoding='utf-8')
            inventory = {'status': 'complete', 'sources': [{'code': '05', 'folder_id': 'folder', 'files': [
                {'id': 'current', 'name': 'table.pdf', 'sha256_checksum': 'a'*64,
                 'classification': {'categoria': 'tabela_precos', 'excluido': False}}]}]}
            doc = {'source': '05', 'file_id': 'current', 'filename': 'table.pdf', 'content_sha256': 'a'*64,
                   'evidence_file': str(evidence), 'units': 2}
            baseline = {'documents': [doc, {**doc, 'file_id': 'removed'}]}
            inv, source, output = root/'inventory.json', root/'baseline.json', root/'out.json'
            inv.write_text(json.dumps(inventory), encoding='utf-8')
            source.write_text(json.dumps(baseline), encoding='utf-8')
            with patch.object(module, 'drive_service', side_effect=AssertionError('must remain offline')):
                call_command('atualizar-extracoes', inventory=inv, input_report=source, output=output,
                             cache_dir=root/'cache', stdout=StringIO())
            result = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(result['reused'], 1)
            self.assertEqual(result['refreshed'], 0)
            self.assertEqual(len(result['historical_documents']), 1)
            self.assertEqual(len(result['documents']), 1)
            inventory['status'] = 'partial'
            inv.write_text(json.dumps(inventory), encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('atualizar-extracoes', inventory=inv, input_report=source, output=output,
                             cache_dir=root/'cache', stdout=StringIO())
