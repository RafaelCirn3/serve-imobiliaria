"""Commercial regressions for native map cells and financing separation."""

from django.test import SimpleTestCase

from .extraction.document import ExtractedPage
from .extraction.layouts import SharedTableParser


def page(text):
    return ExtractedPage(1, "texto", text, [], [], 100, 100)


class SharedMapTests(SimpleTestCase):
    def parse(self, name, text):
        return SharedTableParser().parse([page(text)], {"empreendimento": name})

    def test_eloy_towers_keep_abbreviated_price_and_unknown_legend(self):
        units = self.parse("Eloy Residence", "808 A 67,44 m² $ 474,9 808 B V 001 C 54,61 m² $ 347,9")
        self.assertEqual([(u.fields['unidade'], u.fields['torre']) for u in units],
                         [("808", "A"), ("808", "B"), ("001", "C")])
        self.assertEqual(units[0].raw['preco_original'], '474,9')
        self.assertIsNone(units[0].fields['valor'])
        self.assertIn('PRECO_ESCALA_NAO_CONFIRMADA', units[0].warnings)
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[1].warnings)
        self.assertNotIn('UNIDADE_DUPLICADA_NO_DOCUMENTO', units[0].warnings)

    def test_running_cells_do_not_join_broken_numbers_or_capture_payment_flow(self):
        units = self.parse("Get Running", "614 25,98 525 612 V 610 18,89 435\n"
                           "1\n0\n2 19,00 400\n20% 50% 30%\n( 1x ) ( 24x ) ( 1x )")
        self.assertEqual([u.fields['unidade'] for u in units], ['614', '612', '610'])
        self.assertEqual(units[2].fields['area_informada'], '18.89')
        self.assertTrue(all(u.fields['valor'] is None for u in units))

    def test_summer_leading_zero_and_get_like_prefix_are_preserved(self):
        units = self.parse("Get Summer", "003 33,45 $ 891 002 V 004 84,74 $ 1.178")
        self.assertEqual([u.fields['unidade'] for u in units], ['003', '002', '004'])
        self.assertEqual(units[2].raw['preco_original'], '1.178')
        flat = self.parse("Get Like", "F912 34,51 $ 844 R801 V F911 20,16 $ 531")
        self.assertEqual([u.fields['unidade'] for u in flat], ['F912', 'R801', 'F911'])
        self.assertIn('IDENTIDADE_UNIDADE_PENDENTE', flat[0].warnings)

    def test_malformed_price_is_not_partially_accepted(self):
        self.assertFalse(self.parse('Get Summer', '003 33,45 $ 1.178,9'))
        self.assertFalse(self.parse('Get Running', '614 25,98 525,9'))

    def test_eloy_composite_ground_area_is_captured_without_discarding_the_garden(self):
        units = self.parse('Eloy Residence', '006 C 55,91 + $ 475,1 003 C 65,85+11, $ 486,9 '
                           '007 D 67,44 $ 561,8')
        self.assertEqual([u.fields['unidade'] for u in units], ['006', '003', '007'])
        self.assertFalse(units[0].fields.get('area_informada'))
        self.assertIn('AREA_COMPOSTA_REQUER_CONFERENCIA', units[0].warnings)
        self.assertEqual(units[1].raw['area_composta_original'], '65,85+11,')
        self.assertEqual(units[2].fields['area_informada'], '67.44')
        self.assertTrue(all(u.fields['valor'] is None for u in units))

    def test_shops_choose_investment_before_signal_and_preserve_special_uses(self):
        units = self.parse('Get Like', 'GET LIKE - COMERCIAL\nUnidade Posição Área priv. Investimento Sinal Chaves\n'
            'L001 Norte 76,82 R$ 1.504.088 R$ 3 00.818 R$ 6 01.635 D\n'
            'GYM Sul/poente 501,76 R$ 9.335.700 R$ 1.867.140 V')
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0].fields['valor'], '1504088.00')
        self.assertEqual(units[0].fields['area_privativa'], '76.82')
        self.assertEqual(units[0].fields['tipo'], 'comercial')
        self.assertFalse(units[1].fields['tipo'])
        self.assertTrue(all('DISPONIBILIDADE_PENDENTE' in u.warnings for u in units))

    def test_get_away_requires_header_and_keeps_sold_separate(self):
        text = '# M2 R$ # M2 R$\nV 69,41 880.197 S 54,61 759.864\nV1 24,58 VENDIDO S1 28,50 669.259'
        units = self.parse('Get-A-Way', text)
        self.assertEqual([u.fields['unidade'] for u in units], ['V', 'S', 'V1', 'S1'])
        self.assertEqual(units[0].fields['valor'], '880197.00')
        self.assertIn('UNIDADE_NAO_DISPONIVEL', units[2].warnings)
        self.assertFalse(self.parse('Get-A-Way', 'V 69,41 880.197'))

    def test_same_identity_duplicates_are_not_silently_discarded(self):
        units = self.parse('Get Summer', '003 33,45 $ 891\n003 V')
        self.assertEqual(len(units), 2)
        self.assertTrue(all('UNIDADE_DUPLICADA_NO_DOCUMENTO' in u.warnings for u in units))

    def test_get_for_you_cross_page_band_requires_matching_column_counts(self):
        units = SharedTableParser().parse([
            page('301 303\nHONEST MKT'),
            ExtractedPage(2, 'texto', '21,74 20,97\nNORTE NORTE\nVENDIDA 498.930\n'
                          '302 304\n21,76\nVENDIDA VENDIDA', [], [], 100, 100),
        ], {'empreendimento': 'Get For You'})
        self.assertEqual([u.fields['unidade'] for u in units], ['301', '303', '302', '304'])
        self.assertEqual(units[0].fields['area_informada'], '21.74')
        self.assertIn('UNIDADE_NAO_DISPONIVEL', units[0].warnings)
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[1].warnings)
        self.assertIsNone(units[1].fields['valor'])
        self.assertFalse(units[2].fields.get('area_informada'))
        self.assertIn('ASSOCIACAO_ESPACIAL_AMBIGUA', units[2].warnings)
        self.assertEqual(units[0].raw['faixa_documental'][2]['page'], 2)
