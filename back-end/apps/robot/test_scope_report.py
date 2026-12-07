from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import SimpleTestCase
from .scope_report import build_scope


def file(identity, digest='a'*64):
    return {'id': identity, 'name': identity+'.pdf', 'sha256_checksum': digest,
            'classification': {'categoria': 'tabela_precos', 'excluido': False}}


class ScopeReportTests(SimpleTestCase):
    def test_current_missing_and_changed_tables_are_not_hidden_by_historical_extraction(self):
        inventory = {'status': 'complete', 'sources': [{'code': '01', 'folders': [],
                      'files': [file('current'), file('new'), file('changed', 'b'*64)]}]}
        documents = [{'source': '01', 'file_id': identity, 'content_sha256': 'a'*64, 'units': 2}
                     for identity in ('current', 'changed', 'removed')]
        with TemporaryDirectory() as directory:
            result = build_scope(inventory, {'sources': [], 'documents': documents},
                                 [{'status': 'publicado'}, {'status': 'rascunho'}], Path(directory))
        totals = result['totals']
        self.assertEqual(totals['files'], 3)
        self.assertEqual(totals['mapped_tables'], 2)
        self.assertEqual(totals['tables_to_extract'], 2)
        self.assertEqual(totals['mapped_version_verified'], 1)
        self.assertEqual(totals['changed_versions'], 1)
        self.assertEqual(totals['candidates'], 4)  # old removed file never counted
        self.assertEqual(totals['published_admin'], 1)

    def test_unknown_file_classification_and_unit_census_are_separate_from_extraction(self):
        item = file('current')
        inventory = {'status': 'complete', 'sources': [{'code': '01', 'folders': [], 'files': [item,
                     {'id': 'picture', 'classification': {'categoria': None, 'excluido': False}},
                     {'id': 'excluded', 'classification': {'categoria': None, 'excluido': True}}]}]}
        doc = {'source': '01', 'file_id': 'current', 'content_sha256': 'a'*64, 'units': 2,
               'progress': {'verified': True, 'matched_offers': 2}}
        with TemporaryDirectory() as directory:
            result = build_scope(inventory, {'sources': [], 'documents': [doc]}, [], Path(directory))
        self.assertEqual(result['totals']['tables_to_extract'], 0)
        self.assertEqual(result['totals']['files_classification_pending'], 1)
        self.assertEqual(result['totals']['files_without_category'], 2)
        self.assertEqual(result['totals']['offers_with_verified_census'], 2)
