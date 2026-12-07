from types import SimpleNamespace
from django.test import SimpleTestCase
from .extraction.property_values import map_values
from .extraction.service import property_payload
from .extraction.layouts import room_fields
from .publication_readiness import public_copy


class PropertyValueTests(SimpleTestCase):
    def test_explicit_area_kind_is_required_and_conflicts_are_preserved(self):
        values, warnings, _ = map_values({'area_informada': '40.00'})
        self.assertNotIn('area_privativa', values)
        values, warnings, decisions = map_values({'area_informada': '40.00'}, area_kind='privativa')
        self.assertEqual(values['area_privativa'], '40.00')
        self.assertTrue(decisions)
        values, warnings, _ = map_values({'area_informada': '40', 'area_privativa': '30'}, area_kind='privativa')
        self.assertEqual(values['area_privativa'], '30')
        self.assertIn('COMPLEMENTO_CONFLITANTE:area_privativa', warnings)

    def test_prices_never_use_human_format_or_nonfinite_numbers(self):
        for price in ('R$ 300.000,00', 'NaN', 'Infinity', '-1', '0'):
            values, warnings, _ = map_values({'valor': price})
            self.assertIsNone(values['valor'])
            self.assertIn('VALOR_DESTINO_INVALIDO:valor', warnings)
        self.assertEqual(map_values({'valor': '300000.12'})[0]['valor'], '300000.12')

    def test_commercial_type_and_explicit_bathrooms_reach_property_object(self):
        fields = {'tipo': 'loja', 'empreendimento': 'Teste', 'unidade': 'L001',
                  'valor': '300000', **room_fields('2 quartos, 1 suíte, 2 banheiros e 1 vaga')}
        obj = SimpleNamespace(fields=fields, document=SimpleNamespace(filename='teste.pdf', context={}))
        payload = property_payload(obj)
        self.assertEqual(payload['tipo'], 'comercial')
        self.assertEqual(payload['tipologia'], 'Loja')
        self.assertEqual(payload['banheiros'], 2)
        self.assertEqual(payload['valor'], '300000')
        self.assertEqual(payload['status'], 'rascunho')

    def test_public_copy_does_not_invent_zero_suites(self):
        copy = public_copy({'tipo': 'flat', 'bairro': 'Bessa', 'cidade': 'João Pessoa', 'quartos': 1})
        self.assertNotIn('suíte', copy['descricao'])

    def test_only_same_project_header_with_explicit_city_supplies_address(self):
        from .extraction.document import ExtractedPage
        from .extraction.reference_facts import document_complements
        p = ExtractedPage(1, 'texto', 'GET LIKE | TABELA DE VALORES Av. Cairú, Cabo Branco, João Pessoa-PB\n'
                          'EMPRESA | Rua da sede, Bessa, João Pessoa-PB', [], [], 100, 100)
        facts, _, _ = document_complements([p], project='Get Like')
        self.assertEqual(facts['cidade'], 'João Pessoa')
        self.assertEqual(facts['bairro'], 'Cabo Branco')
        self.assertTrue(facts['endereco'].startswith('Av. Cairú'))
        self.assertFalse(document_complements([p], project='Outro projeto')[0])
