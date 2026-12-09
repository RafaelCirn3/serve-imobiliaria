from django.test import SimpleTestCase

from .source_diagnostics import diagnose_sources


class SourceDiagnosticsTests(SimpleTestCase):
    def test_blockers_count_candidates_not_warning_occurrences_and_skip_sold(self):
        evidence = {'reference': {'id': '02:park:comercial'}, 'content_sha256': 'a',
                    'parser_version': 'drx-1.1', 'warnings': ['OCR_REQUER_CONFERENCIA'],
                    'units': [
                        {'fields': {'unidade': '101'}, 'warnings': ['OCR_REQUER_CONFERENCIA']},
                        {'fields': {'unidade': '102'}, 'warnings': ['UNIDADE_NAO_DISPONIVEL']}]}
        report = diagnose_sources([{'code': '02', 'tables': 1}, {'code': '11', 'tables': 0}],
                                  [({'source': '02', 'file_id': 'file'}, evidence)])
        source = report['sources'][0]
        self.assertEqual(source['candidates'], 2)
        self.assertEqual(source['main_blockers']['OCR_REQUER_CONFERENCIA'], 1)
        self.assertEqual(source['main_blockers']['PRECO_TOTAL_PENDENTE'], 1)
        self.assertEqual(source['references'][0]['unavailable'], 1)
        self.assertEqual(source['references'][0]['developer_labels_in_fields'], {})
        self.assertEqual(report['sources'][1]['candidates'], 0)
        self.assertFalse(report['publication_approved'])

    def test_version_closed_by_receipt_is_monitoring_not_active_remediation(self):
        result = diagnose_sources([{'code': '05', 'tables': 1,
                                    'progress': {'fully_complete': True}}], [])
        self.assertEqual(result['sources'][0]['state'], 'monitor-audited-version')
        self.assertEqual(result['sources'][0]['main_blockers'], {})
