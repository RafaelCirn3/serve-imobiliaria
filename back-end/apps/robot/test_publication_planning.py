from django.test import SimpleTestCase
from .publication_planning import build_plan, media_pools, pool_for


class PublicationPlanningTests(SimpleTestCase):
    def document(self, status=''):
        fields = {'empreendimento': 'Teste', 'unidade': '001', 'torre': '', 'tipo': 'flat', 'finalidade': 'venda',
                  'cidade': 'João Pessoa', 'bairro': 'Bessa', 'valor': '300000', 'area_privativa': '20', 'endereco': 'Rua Teste'}
        doc = {'source': '08', 'file_id': 'table', 'progress': {'verified': True}}
        result = {'reference': {'id': '08:teste:comercial'}, 'units': [{'fields': fields, 'raw': {'situacao': status}, 'warnings': []}]}
        return doc, result

    def test_census_and_full_fields_without_availability_do_not_become_media_only(self):
        plan = build_plan({'sources': []}, [self.document()], [], {})
        self.assertEqual(plan['entries'][0]['stage'], 'verify-commercial-source')
        self.assertFalse(plan['execution_allowed'])
        self.assertFalse(plan['entries'][0]['publication_approved'])

    def test_reserved_and_missing_current_unit_are_not_near_publication(self):
        doc = self.document('Reservado')
        remote = {**doc[1]['units'][0]['fields'], 'unidade': '002', 'id': 3, 'status': 'rascunho'}
        plan = build_plan({'sources': []}, [doc], [remote], {})
        self.assertEqual(plan['states']['not-available-in-source'], 1)
        self.assertEqual(plan['draft_states']['confirm-source-identity'], 1)

    def test_published_records_are_preserved_and_not_added_to_actions(self):
        doc = self.document('Disponível')
        remote = {**doc[1]['units'][0]['fields'], 'id': 3, 'status': 'publicado'}
        plan = build_plan({'sources': []}, [doc], [remote], {})
        self.assertEqual(plan['entries'], [])
        self.assertEqual(plan['published_records_matching_current_offers'], 1)

    def test_private_or_other_source_media_do_not_complete_common_gallery(self):
        file = {'id': 'image', 'classification': {'categoria': 'lazer'},
                'project_identity': {'key': 'test', 'name': 'Teste', 'project_confidence': {'revisao': False}},
                'media_scope': {'kind': 'private-or-model'}}
        self.assertFalse(media_pools({'sources': [{'code': '08', 'files': [file]}]}))

    def test_exact_price_area_and_unit_can_propose_alias_but_never_approve(self):
        doc, result = self.document()
        result['units'][0]['fields']['empreendimento'] = 'Sandro Barros'
        remote = {**result['units'][0]['fields'], 'empreendimento': 'SETAI Sandro Barros',
                  'id': 3, 'status': 'rascunho'}
        plan = build_plan({'sources': []}, [(doc, result)], [remote], {})
        entry = next(e for e in plan['entries'] if e['kind']=='existing-draft')
        self.assertEqual(entry['stage'], 'reconcile-project-reference')
        self.assertEqual(len(entry['suggested_references']), 1)
        self.assertFalse(entry['publication_approved'])
        self.assertEqual(result['units'][0]['fields']['empreendimento'], 'Sandro Barros')
        remote['valor'] = '1'
        plan = build_plan({'sources': []}, [(doc, result)], [remote], {})
        entry = next(e for e in plan['entries'] if e['kind']=='existing-draft')
        self.assertEqual(entry['suggested_references'], [])

    def test_tower_b_amenities_do_not_complete_tower_a_gallery(self):
        files = []
        for i in range(6):
            files.append({'id': str(i), 'size': 1000, 'mime_type': 'image/jpeg', 'sha256_checksum': f'{i:064x}',
                'classification': {'categoria': 'fachada' if i<2 else 'lazer'},
                'project_identity': {'key': 'test', 'name': 'Teste', 'project_confidence': {'revisao': False}},
                'media_scope': {'kind': 'project-common-areas', 'tower': 'A' if i<2 else 'B'}})
        pools = media_pools({'sources': [{'code': '06', 'files': files}]})
        self.assertEqual(pool_for(pools,'06','teste','A')['common_only_gallery_capacity'],2)
        self.assertEqual(pool_for(pools,'06','teste','B')['common_only_gallery_capacity'],4)
