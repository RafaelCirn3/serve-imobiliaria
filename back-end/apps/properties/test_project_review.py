from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.robot.models import TableImport, TableUnit
from .models import Property


class ProjectReviewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = get_user_model().objects.create_user(username='reviewer', password='test', is_staff=True)

    def unit(self, number, value, **changes):
        fields = dict(titulo='Unidade '+number, empreendimento='SETAI Sandro Barros',
            unidade=number, origem_comercial='Pirâmide', cidade='João Pessoa', bairro='Cabo Branco',
            tipo='apartamento', finalidade='venda', status='rascunho', agrupar_publicacao=True,
            descricao='Descrição interna '+number, valor=value, quartos=3, area_privativa='100')
        return Property.objects.create(**{**fields, **changes})

    def unavailable(self, property):
        document = TableImport.objects.create(identity=str(property.pk), content_sha256='a'*64,
            filename='Tabela.pdf', parser_version='test')
        return TableUnit.objects.create(document=document, index=1, imported_property=property,
            warnings=['UNIDADE_NAO_DISPONIVEL'], evidence={'raw': {'situacao': 'Reservado'}})

    def test_eight_drafts_become_one_private_preview_without_publication(self):
        units = [self.unit(str(n), str(1000000+n)) for n in range(1, 9)]
        url = f'/api/admin/imoveis/{units[0].pk}/previa-empreendimento/'
        self.assertIn(self.client.get(url).status_code, (401, 403))
        self.client.force_authenticate(self.staff)
        queue = self.client.get('/api/admin/imoveis/empreendimentos/').data
        self.assertEqual((queue['count'], queue['results'][0]['unidades_cadastradas']), (1, 8))
        preview = self.client.get(url).data
        self.assertTrue(preview['publicacao']['previa_administrativa'])
        self.assertEqual(preview['publicacao']['titulo'], 'Imóvel')
        self.assertEqual(preview['gestao']['unidade_preco_referencia_id'], units[0].pk)
        self.assertEqual(self.client.get('/api/imoveis/').data['count'], 0)
        self.assertEqual(Property.objects.filter(status='rascunho').count(), 8)

    def test_typologies_keep_their_areas_and_price_reference_is_internal(self):
        apt = self.unit('101', '900000', status='publicado', quartos=4, area_privativa='140')
        flat = self.unit('201', '400000', status='publicado', quartos=1, tipo='flat', area_privativa='30')
        data = self.client.get('/api/imoveis/').data['results'][0]
        rows = {r['tipo']: r for r in data['resumo_tipologias']}
        self.assertEqual(rows['flat']['areas_faixas']['area_privativa'], {'min':'30.00','max':'30.00'})
        self.assertEqual(rows['apartamento']['quartos'], 4)
        self.assertEqual(data['id'], apt.pk)
        self.assertEqual(data['valor_exibicao'], '400000.00')
        self.assertNotIn('unidade_preco_referencia_id', data)
        self.assertNotIn('unidade', data)
        self.assertNotIn('Descrição interna', data['descricao'])
        self.client.force_authenticate(self.staff)
        preview = self.client.get(f'/api/admin/imoveis/{apt.pk}/previa-empreendimento/').data
        self.assertEqual(preview['gestao']['unidade_preco_referencia_id'], flat.pk)
        flat.valor = '500000'
        flat.save()
        self.assertEqual(self.client.get('/api/imoveis/').data['results'][0]['id'], apt.pk)
        apt.refresh_from_db()
        self.assertEqual(str(apt.valor), '900000.00')

    def test_latest_source_reservation_is_not_a_public_price_or_offer(self):
        apt = self.unit('101', '900000', status='publicado')
        reserved = self.unit('201', '1', status='publicado', tipo='flat', quartos=1, area_privativa='30')
        self.unavailable(reserved)
        data = self.client.get('/api/imoveis/', {'ordering':'valor'}).data['results'][0]
        self.assertEqual(data['valor_exibicao'], '900000.00')
        self.assertEqual(data['quantidade_unidades'], 1)
        self.assertEqual(data['tipologias_disponiveis'], ['apartamento'])
        self.assertEqual(self.client.get(f'/api/imoveis/{reserved.slug}/').status_code, 404)
        self.assertEqual(Property.objects.filter(status='publicado').count(), 2)
        self.assertEqual(self.client.get('/api/imoveis/resumo-publico/').data['unidades_catalogadas'], 1)

    def test_alias_conflicts_are_reported_without_merging_origins_or_purposes(self):
        self.unit('101', '900000')
        self.unit('102', '800000', empreendimento='Sandro Barros', origem_comercial='Outra origem')
        self.unit('103', '6000', finalidade='aluguel')
        self.client.force_authenticate(self.staff)
        rows = self.client.get('/api/admin/imoveis/empreendimentos/').data['results']
        self.assertEqual(len(rows), 3)
        sales = [r for r in rows if r['finalidade']=='venda']
        self.assertTrue(all(r['grupos_relacionados'] for r in sales))
        self.assertTrue(all('IDENTIDADE_A_CONCILIAR' in r['pendencias'] for r in sales))
        self.assertFalse(next(r for r in rows if r['finalidade']=='aluguel')['grupos_relacionados'])
        self.assertEqual(Property.objects.count(), 3)
