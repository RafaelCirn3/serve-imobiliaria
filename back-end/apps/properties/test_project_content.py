from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Property, PropertyImage, PublicationContent


class ProjectContentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.p = Property.objects.create(titulo='Prédio 101', empreendimento='Prédio', origem_comercial='Fornecedor',
            cidade='João Pessoa', bairro='Bessa', unidade='101', tipo='apartamento', finalidade='venda',
            status='publicado', agrupar_publicacao=True, descricao='Descrição da unidade', valor='527286.81')
        self.url = f'/api/admin/imoveis/{self.p.pk}/conteudo-empreendimento/'
        self.proof = {'arquivo_id': 'book', 'sha256': 'a'*64, 'paginas': [4]}
        self.staff = get_user_model().objects.create_user(username='editor', password='test', is_staff=True)

    def detail(self):
        return self.client.get(f'/api/imoveis/{self.p.slug}/').data

    def test_description_requires_review_and_preserves_unit_price(self):
        self.assertIn(self.client.patch(self.url, {}, format='json').status_code, (401, 403))
        self.client.force_authenticate(self.staff)
        bad = self.client.patch(self.url, {'descricao': 'Texto', 'descricao_aprovada': True}, format='json')
        self.assertEqual(bad.status_code, 400)
        result = self.client.patch(self.url, {'descricao': 'Apresentação do prédio, com espaços de convivência.',
            'descricao_aprovada': True, 'descricao_fonte': self.proof}, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertIn('espaços de convivência', self.detail()['descricao'])
        self.assertEqual(self.detail()['valor'], '527286.81')
        self.client.patch(self.url, {'descricao': 'Novo texto a conferir'}, format='json')
        self.assertEqual(self.detail()['descricao_empreendimento'], '')
        self.assertNotIn('Novo texto', self.detail()['descricao'])

    def test_stock_expires_and_is_distinct_from_published_units(self):
        now = timezone.now()
        content = PublicationContent.objects.create(grupo_publicacao=self.p.grupo_publicacao,
            unidades_disponiveis=12, estoque_aprovado=True, estoque_fonte_sha256='a'*64,
            estoque_conferido_em=now-timedelta(hours=1), estoque_valido_ate=now+timedelta(hours=1))
        data = self.detail()
        self.assertEqual((data['quantidade_unidades'], data['unidades_disponiveis']), (1, 12))
        summary = self.client.get('/api/imoveis/resumo-publico/').data
        self.assertEqual((summary['anuncios'], summary['unidades_catalogadas'], summary['unidades_disponiveis_confirmadas']), (1, 1, 12))
        content.estoque_valido_ate = now-timedelta(minutes=1)
        content.save()
        self.assertIsNone(self.detail()['unidades_disponiveis'])
        self.assertIsNone(self.client.get('/api/imoveis/resumo-publico/').data['unidades_disponiveis_confirmadas'])

    def test_gallery_returns_ten_without_duplicate_content(self):
        for number in range(12):
            PropertyImage.objects.create(imovel=self.p, imagem=f'photo-{number}.jpg', categoria='lazer',
                conteudo_sha256=f'{number:064x}', ordem=number)
        PropertyImage.objects.create(imovel=self.p, imagem='photo-0.jpg', categoria='fachada')
        self.assertEqual(len(self.detail()['imagens']), 10)
        images = [p['imagem'] for p in self.detail()['imagens']]
        self.assertEqual(len(images), len(set(images)))

    def test_book_upload_returns_traceable_unapproved_proposal(self):
        from apps.robot.extraction.document import ExtractedPage
        self.client.force_authenticate(self.staff)
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=directory), patch(
                'apps.robot.extraction.document.DocumentExtractor.extract',
                return_value=[ExtractedPage(4, 'texto', 'Descrição original do book', [], [], 10, 10)]):
            response = self.client.post(f'/api/admin/imoveis/{self.p.pk}/extrair-book/',
                {'book': SimpleUploadedFile('book.pdf', b'%PDF-fixture'), 'paginas': '4'}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data['descricao_aprovada'])
        self.assertEqual(response.data['descricao_fonte']['paginas'], [4])
        self.assertFalse(PublicationContent.objects.exists())
