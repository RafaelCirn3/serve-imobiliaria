from copy import deepcopy
from django.test import SimpleTestCase
from .test_v2 import synthetic
from .classification_workflow import replay_classification, review_queue
from .media_identification import media_scope


class ClassificationWorkflowTests(SimpleTestCase):
    def test_replay_preserves_exact_previous_review_and_invalidates_changed_category(self):
        inventory = self.inventory('Fachada.png')
        inventory['sources'][0]['files'][0].update(size=1000, sha256_checksum='a'*64)
        result = replay_classification(inventory, [{'approved': True, 'scope': 'project-common-areas',
            'project': 'Projeto', 'source_sha256': 'a'*64, 'category': 'fachada'}])
        self.assertTrue(result['sources'][0]['files'][0]['content_review']['approved'])
        self.assertTrue(replay_classification(result)['sources'][0]['files'][0]['content_review']['approved'])
        for changes in ({'sha256_checksum': 'b'*64}, {'name': 'Piscina.png'}):
            changed = deepcopy(result)
            changed['sources'][0]['files'][0].update(changes)
            self.assertFalse(replay_classification(changed)['sources'][0]['files'][0]['content_review']['approved'])

    def test_explicit_common_variants_and_embedded_technical_codes(self):
        for name in ('SALAO FESTAS.png', 'SALAO JOGOS.png', 'QUADRA-GRAMADA.jpg', 'PISTA-COOPER.jpg'):
            file = replay_classification(self.inventory(name))['sources'][0]['files'][0]
            self.assertEqual(file['classification']['categoria'], 'lazer')
            self.assertFalse(file['content_review']['approved'])
        for name in ('KOTA_ALL_GRA_PH_IMPLANTACAO.png', 'IMPLANTACAO FALADA.png'):
            file = replay_classification(self.inventory(name))['sources'][0]['files'][0]
            self.assertTrue(file['classification']['excluido'])
        private = replay_classification(self.inventory('APTO107_SALAO JOGOS.png'))['sources'][0]['files'][0]
        self.assertNotEqual(private['classification']['categoria'], 'lazer')

    def inventory(self, name='LOBBY.png', path='MGA/Projeto/Imagens'):
        source, folders, files = synthetic(1, path, name, 'image/png')
        return {'status': 'complete', 'sources': [{'code': 'BASE-02', 'folder_id': source.pasta_id,
                'folders': folders, 'files': files}]}

    def test_common_room_and_explicit_common_ancestor_can_resolve_generic_filename(self):
        for name, path in [('SALAO DE FESTAS.png', 'MGA/Projeto/Imagens'),
                           ('IMG_001.png', 'MGA/Projeto/Áreas Comuns/Lavanderia'),
                           ('AC_COBERTURA 01_SOHO_V03.png', 'MGA/Soho/Imagens')]:
            result = replay_classification(self.inventory(name, path))
            file = result['sources'][0]['files'][0]
            self.assertEqual(file['classification']['categoria'], 'lazer')
            self.assertFalse(file['classification']['elegivel_anuncio'])
            self.assertFalse(file['content_review']['approved'])
            self.assertEqual(file['media_scope']['kind'], 'project-common-areas')

    def test_private_room_does_not_inherit_common_amenity_and_technical_plan_is_excluded(self):
        result = replay_classification(self.inventory('APTO107_LOBBY.png'))
        f = result['sources'][0]['files'][0]
        self.assertNotEqual(f['classification']['categoria'], 'lazer')
        self.assertEqual(f['media_scope']['unit'], '107')
        result = replay_classification(self.inventory('PH_ROOFTOP_LUMINI.png'))
        self.assertTrue(result['sources'][0]['files'][0]['classification']['excluido'])
        self.assertIn('technical-complement', review_queue(result)['files_by_stage'])

    def test_checksum_inheritance_is_same_project_and_not_a_visual_approval(self):
        inventory = self.inventory('Fachada.png')
        f = inventory['sources'][0]['files'][0]
        f.update(size=1000, sha256_checksum='a'*64)
        other = deepcopy(f); other.update(id='second', name='IMG_0001.png')
        inventory['sources'][0]['files'].append(other)
        result = replay_classification(inventory)
        files = result['sources'][0]['files']
        self.assertEqual(files[1]['classification']['categoria'], 'fachada')
        self.assertFalse(files[1]['content_review']['approved'])
        self.assertEqual(result['classification_replay']['inherited_by_checksum'], 1)
        self.assertEqual(files[1]['classification']['confianca_categoria']['pontuacao'], 95)
        self.assertEqual(inventory['sources'][0]['files'][1]['name'], 'IMG_0001.png')
        self.assertEqual(review_queue(result)['duplicate_review_occurrences_saved'], 1)

    def test_proof_requires_exact_source_sha_project_and_category(self):
        inventory = self.inventory('AC_ROOFTOP_LUMINI.png', 'MGA/Lumini/Imagens')
        inventory['sources'][0]['files'][0].update(size=1000, sha256_checksum='a'*64)
        proof = {'approved': True, 'scope': 'project-common-areas', 'project': 'Lumini',
                 'source_sha256': 'a'*64, 'category': 'lazer'}
        result = replay_classification(inventory, [proof])
        self.assertTrue(result['sources'][0]['files'][0]['content_review']['approved'])
        self.assertFalse(result['sources'][0]['files'][0]['classification']['elegivel_anuncio'])
        for change in ({'project': 'Outro'}, {'source_sha256': 'b'*64}, {'category': 'fachada'}):
            result = replay_classification(inventory, [{**proof, **change}])
            self.assertFalse(result['sources'][0]['files'][0]['content_review']['approved'])

    def test_different_unit_contexts_never_merge_and_conflicting_units_remain_ambiguous(self):
        first = self.inventory('APTO107_QUARTO.png')
        f = first['sources'][0]['files'][0]
        f.update(size=1000, sha256_checksum='a'*64)
        other = deepcopy(f); other.update(id='other', name='APTO108_QUARTO.png')
        first['sources'][0]['files'].append(other)
        result = replay_classification(first)
        queue = review_queue(result)
        self.assertEqual(queue['duplicate_review_occurrences_saved'], 0)
        self.assertEqual(media_scope({'name': 'APTO107.png', 'folder_path': 'MGA/Apto108', 'classification': {}})['kind'], 'ambiguous-unit')

    def test_same_checksum_with_conflicting_categories_is_not_used_to_fill_unknown(self):
        inventory = self.inventory('Fachada.png')
        f = inventory['sources'][0]['files'][0]
        f.update(size=1000, sha256_checksum='a'*64)
        pool = deepcopy(f); pool.update(id='pool', name='Piscina.png')
        unknown = deepcopy(f); unknown.update(id='unknown', name='IMG_001.png')
        inventory['sources'][0]['files'] += [pool, unknown]
        result = replay_classification(inventory)
        self.assertIsNone(result['sources'][0]['files'][2]['classification']['categoria'])
        self.assertEqual(review_queue(result)['files_by_stage']['resolve-category-conflict'], 3)

    def test_same_hash_does_not_deduplicate_different_projects(self):
        first = self.inventory('Fachada.png', 'MGA/Projeto Um/Imagens')
        second = self.inventory('IMG_001.png', 'MGA/Projeto Dois/Imagens')
        for source in (first['sources'][0], second['sources'][0]):
            source['files'][0].update(size=1000, sha256_checksum='a'*64)
        first['sources'].append(second['sources'][0])
        result = replay_classification(first)
        self.assertIsNone(result['sources'][1]['files'][0]['classification']['categoria'])
        self.assertEqual(review_queue(result)['duplicate_review_occurrences_saved'], 0)

    def test_final_and_ambiguous_towers_require_explicit_reference_link(self):
        private = replay_classification(self.inventory('APTO_FINAL01_LOBBY.png'))
        file = private['sources'][0]['files'][0]
        self.assertNotEqual(file['classification']['categoria'], 'lazer')
        scope = media_scope({'name': 'Rooftop.png', 'folder_path': 'Projeto/Torre A e B',
                             'classification': {'categoria': 'lazer'}})
        self.assertEqual(scope['towers'], ['A','B'])
        self.assertTrue(scope['requires_reference_link'])
