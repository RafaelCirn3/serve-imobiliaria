"""ARC hidden plan text must never become current commercial stock."""

from django.test import SimpleTestCase
from .extraction.arc import ArcSpaceParser
from .extraction.document import ExtractedPage


def word(text, x, y, width=20):
    return dict(text=text, x0=x, x1=x+width, top=y, bottom=y+10, score=.9)


def page(words, number=1):
    return ExtractedPage(number, 'ocr', '\n'.join(w['text'] for w in words), words, [], 500, 500)


class ArcTests(SimpleTestCase):
    def test_interleaved_native_label_recovers_identity_without_price(self):
        units = ArcSpaceParser().parse([page([word('MOD5U02LO', 10, 10),
            word('R$195,566.40', 10, 40)])], {})
        self.assertEqual([u.fields['unidade'] for u in units], ['502'])
        self.assertIsNone(units[0].fields['valor'])

    def test_plain_floor_plan_identity_requires_floor_and_adjacent_area(self):
        words = [word('Pavimento 18', 10, 0), word('1801', 10, 40),
                 word('21,96 m2', 10, 55), word('1812', 200, 40),
                 word('1701', 300, 40), word('20,00 m2', 300, 55)]
        units = ArcSpaceParser().parse([page(words)], {})
        self.assertEqual([u.fields['unidade'] for u in units], ['1801'])
        self.assertIsNone(units[0].fields['valor'])
        self.assertFalse(units[0].fields.get('area_informada'))
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[0].warnings)
        self.assertEqual(ArcSpaceParser().parse([page(words[1:])], {}), [])

    def test_common_floor_and_ambiguous_area_do_not_create_units(self):
        common = page([word('Club Arc Space', 10, 0), word('1201', 10, 40),
                       word('21,96 m²', 10, 55)])
        ambiguous = page([word('Pavimento 18', 10, 0), word('1801', 10, 40),
                          word('21,96 m²', 10, 55), word('20,00 m²', 12, 56)])
        self.assertEqual(ArcSpaceParser().parse([common, ambiguous], {}), [])

    def test_plan_labels_do_not_supply_hidden_price_or_area(self):
        p = page([word('MÓDULO', 10, 10, 40), word('501', 20, 23),
                  word('10.06m2', 15, 40), word('R$195,566.40', 15, 55),
                  word('RESERVADO', 10, 70), word('SALA1501', 100, 10), word('HALL', 300, 10)])
        units = ArcSpaceParser().parse([p], {'empreendimento': 'ARC Space'})
        self.assertEqual([u.fields['unidade'] for u in units], ['501', '1501'])
        self.assertTrue(all(u.fields['valor'] is None for u in units))
        self.assertFalse(units[0].fields.get('area_informada'))
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[0].warnings)

    def table(self, value='R$431,805.17', number=1):
        return page([word('UNIDADE', 200, 10), word('POSICAO', 260, 10),
                     word('M2', 320, 10), word('VALOR', 380, 10),
                     word('1501', 200, 40), word('OESTE/NORTE', 260, 40),
                     word('23.63', 320, 40), word(value, 380, 40),
                     word('SALA1501', 10, 50), word('RESERVADO', 10, 65)], number)

    def test_coordinate_table_parses_explicit_us_currency_and_merges_plan_evidence(self):
        units = ArcSpaceParser().parse([self.table()], {'empreendimento': 'ARC Space'})
        self.assertEqual(len(units), 1)
        self.assertEqual(units[0].fields['valor'], '431805.17')
        self.assertEqual(units[0].fields['area_informada'], '23.63')
        self.assertEqual(len(units[0].raw['ancoras']), 1)
        self.assertEqual(len(units[0].raw['tabela_precos']), 1)
        self.assertIn('OCR_REQUER_CONFERENCIA', units[0].warnings)
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[0].warnings)

    def test_invalid_currency_and_conflicting_rows_never_choose_a_price(self):
        units = ArcSpaceParser().parse([self.table('R$431.805,17')], {'empreendimento': 'ARC Space'})
        self.assertIsNone(units[0].fields['valor'])
        units = ArcSpaceParser().parse([self.table(), self.table('R$500,000.00', 2)],
                                      {'empreendimento': 'ARC Space'})
        self.assertEqual(len(units), 1)
        self.assertIsNone(units[0].fields['valor'])
        self.assertFalse(units[0].fields.get('area_informada'))
        self.assertIn('COMPLEMENTO_CONFLITANTE:valor', units[0].warnings)
