from copy import deepcopy
from django.test import SimpleTestCase
from .extraction.reconciliation import reconcile_eloy


def document(reference, fields, warnings=()):
    return {'reference': {'id': reference}, 'content_sha256': 'a'*64,
            'units': [{'fields': fields, 'warnings': list(warnings),
                       'raw': {'preco_original': '474,9', 'celulas': ['808 - A', '67,44', 'R$ 474.900,00']}}]}


class ReconciliationTests(SimpleTestCase):
    def data(self):
        target = document('06:eloy-residence:comercial',
                          dict(unidade='808', torre='A', area_informada='67.44', valor=None, tipo=''),
                          ['CAMPO_PENDENTE:tipo', 'DISPONIBILIDADE_PENDENTE', 'PRECO_ESCALA_NAO_CONFIRMADA'])
        donor = document('06:eloy-residence:financiamento-torre-a',
                         dict(unidade='808', torre='A', area_informada='67.44', valor='474900.00',
                              tipo='apartamento', quartos=3))
        return [('06', 'map', target), ('06', 'financing', donor)]

    def test_exact_unit_tower_and_area_only_complete_structural_fields(self):
        data = self.data()
        report = reconcile_eloy(data)
        unit = data[0][2]['units'][0]
        self.assertEqual(unit['fields']['tipo'], 'apartamento')
        self.assertEqual(unit['fields']['quartos'], 3)
        self.assertIsNone(unit['fields']['valor'])
        self.assertIn('DISPONIBILIDADE_PENDENTE', unit['warnings'])
        self.assertIn('PRECO_ESCALA_NAO_CONFIRMADA', unit['warnings'])
        self.assertNotIn('CAMPO_PENDENTE:tipo', unit['warnings'])
        self.assertEqual(report[0]['price_scale_comparison'], 'equal-at-1000')
        self.assertEqual(unit['raw']['conciliacao_referencias'][0]['donor_file_id'], 'financing')

    def test_wrong_area_tower_ocr_or_multiple_donors_cannot_fill(self):
        for failure in ('area', 'tower', 'ocr', 'multiple'):
            data = self.data()
            donor = data[1][2]['units'][0]
            if failure == 'area': donor['fields']['area_informada'] = '50.00'
            if failure == 'tower': donor['fields']['torre'] = 'B'
            if failure == 'ocr': donor['warnings'].append('OCR_REQUER_CONFERENCIA')
            if failure == 'multiple': data.append(('06', 'other', deepcopy(data[1][2])))
            reconcile_eloy(data)
            self.assertFalse(data[0][2]['units'][0]['fields']['tipo'], failure)

    def test_existing_conflicting_field_is_preserved_and_flagged(self):
        data = self.data()
        data[0][2]['units'][0]['fields']['tipo'] = 'casa'
        reconcile_eloy(data)
        unit = data[0][2]['units'][0]
        self.assertEqual(unit['fields']['tipo'], 'casa')
        self.assertIn('COMPLEMENTO_CONFLITANTE:tipo', unit['warnings'])
