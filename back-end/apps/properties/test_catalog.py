import base64
import hashlib
import tempfile
from datetime import timedelta
from io import BytesIO
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken
from .models import Property, PropertyImage, PublicationContent, CatalogOperation


class CatalogTests(APITestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username='catalog', is_staff=True)
        self.client.force_authenticate(self.admin)
        self.url = '/api/admin/robot/imoveis/'
        self.fields = dict(titulo='Projeto unidade 101', descricao='Descrição', tipo='apartamento',
                           finalidade='venda', cidade='Cabedelo', bairro='Intermares', uf='PB',
                           empreendimento='Projeto', unidade='101', construtora='Fornecedor',
                           agrupar_publicacao=True, valor='500000', area_privativa='60', logradouro='Rua A')
        self.temp = tempfile.TemporaryDirectory()
        self.media = override_settings(MEDIA_ROOT=self.temp.name)
        self.media.enable()
        self.addCleanup(self.media.disable)
        self.addCleanup(self.temp.cleanup)

    def operate(self, op, key='one', **kwargs):
        return self.client.post(self.url+'operar/', dict(operacao=op, chave_idempotencia=key, **kwargs), format='json')

    def create(self):
        result = self.operate('criar', campos=self.fields)
        self.assertEqual(result.status_code, 200, result.data)
        return Property.objects.get(pk=result.data['imovel']['id'])

    def test_permissions(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.operate('criar', campos=self.fields).status_code, 401)
        user = get_user_model().objects.create_user(username='ordinary')
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.operate('criar', campos=self.fields).status_code, 403)

    def test_real_jwt_and_inactive_user(self):
        self.client.force_authenticate(None)
        token = str(RefreshToken.for_user(self.admin).access_token)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+token)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.admin.is_active = False
        self.admin.save()
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.operate('criar', campos=self.fields).status_code, 401)

    def test_invalid_requests_are_rejected_without_audit(self):
        for data in ({}, [], {'operacao':'editar','chave_idempotencia':'bad','imovel_id':'abc'}):
            response = self.client.post(self.url+'operar/', data, format='json')
            self.assertEqual(response.status_code, 400)
        self.assertEqual(CatalogOperation.objects.count(), 0)

    def test_create_idempotency_duplicate_and_audit(self):
        instance = self.create()
        self.assertEqual(instance.status, 'rascunho')
        self.assertTrue(instance.grupo_publicacao)
        self.assertEqual(self.operate('criar', campos=self.fields).status_code, 200)
        self.assertEqual(Property.objects.count(), 1)
        self.assertEqual(self.operate('criar', key='duplicate', campos=self.fields).status_code, 409)
        self.assertEqual(self.operate('criar', campos={**self.fields, 'valor': '7'}).status_code, 409)
        audit = CatalogOperation.objects.get()
        self.assertEqual(audit.user, self.admin)
        self.assertEqual(audit.after['id'], instance.pk)
        self.assertEqual(audit.before, {})

    def test_edit_validation_status_and_audit(self):
        instance = self.create()
        self.assertEqual(self.operate('editar', key='bad', imovel_id=instance.pk, campos={'valor': '-1'}).status_code, 400)
        self.assertEqual(self.operate('editar', key='status', imovel_id=instance.pk, campos={'status': 'publicado'}).status_code, 400)
        self.assertEqual(self.operate('editar', key='unknown', imovel_id=instance.pk, campos={'surprise': True}).status_code, 400)
        response = self.operate('editar', key='edit', imovel_id=instance.pk, campos={'valor': '600000'})
        self.assertEqual(response.status_code, 200)
        audit = CatalogOperation.objects.get(key='edit')
        self.assertEqual(audit.before['valor'], '500000.00')
        self.assertEqual(audit.after['valor'], '600000.00')

    def test_images_normalize_deduplicate_and_require_review(self):
        instance = self.create()
        stream = BytesIO()
        Image.new('RGB', (20, 20)).save(stream, 'PNG')
        encoded = base64.b64encode(stream.getvalue()).decode()
        for key in ('image', 'image', 'same-bytes'):
            response = self.operate('imagem', key=key, imovel_id=instance.pk, arquivo_base64=encoded)
            self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(instance.imagens.count(), 1)
        self.assertTrue(instance.imagens.get().vistoria_pendente)
        self.assertEqual(self.operate('imagem', key='invalid', imovel_id=instance.pk, arquivo_base64='!!').status_code, 400)

    def ready(self, instance):
        now = timezone.now()
        PublicationContent.objects.create(grupo_publicacao=instance.grupo_publicacao, descricao='Descrição',
            descricao_aprovada=True, descricao_fonte={'arquivo_id':'book','sha256':'a'*64,'paginas':[1]},
            estoque_aprovado=True, unidades_disponiveis=1, estoque_fonte_sha256='b'*64,
            estoque_conferido_em=now-timedelta(hours=1), estoque_valido_ate=now+timedelta(hours=1))
        for n in range(6):
            stream = BytesIO()
            Image.new('RGB', (20, 20), (n*30, 0, 0)).save(stream, 'JPEG')
            raw = stream.getvalue()
            PropertyImage.objects.create(imovel=instance, imagem=ContentFile(raw, name=f'{n}.jpg'),
                categoria='fachada' if n == 0 else 'lazer', ordem=n, imagem_capa=n == 0,
                conteudo_sha256=hashlib.sha256(raw).hexdigest())

    def test_publication_rechecks_and_unpublishes(self):
        instance = self.create()
        self.assertEqual(self.operate('publicar', key='publish', imovel_id=instance.pk).status_code, 400)
        self.ready(instance)
        check = self.client.get(f'{self.url}{instance.pk}/validar-publicacao/')
        self.assertTrue(check.data['valido'], check.data)
        content = PublicationContent.objects.get()
        content.estoque_valido_ate = timezone.now()-timedelta(seconds=1)
        content.save()
        self.assertEqual(self.operate('publicar', key='publish', imovel_id=instance.pk).status_code, 400)
        content.estoque_valido_ate = timezone.now()+timedelta(hours=1)
        content.save()
        self.assertEqual(self.operate('publicar', key='publish', imovel_id=instance.pk).status_code, 200)
        self.assertEqual(self.operate('editar', key='edit-live', imovel_id=instance.pk, campos={'valor':'1'}).status_code, 400)
        self.assertEqual(self.operate('despublicar', key='unpublish', imovel_id=instance.pk).status_code, 200)
        instance.refresh_from_db()
        self.assertEqual(instance.status, 'rascunho')

    def test_list_detail_and_duplicates(self):
        instance = self.create()
        self.assertEqual(self.client.get(self.url, {'status':'rascunho'}).data['count'], 1)
        self.assertEqual(self.client.get(f'{self.url}{instance.pk}/').data['id'], instance.pk)
        result = self.client.get(self.url+'duplicidades/', self.fields)
        self.assertEqual(result.data['count'], 1)
        result = self.client.get(self.url+'duplicidades/', {'empreendimento':'Projeto'})
        self.assertEqual(result.data['count'], 1)

    def test_duplicate_edit_is_rejected(self):
        first = self.create()
        second = self.operate('criar', key='second', campos={**self.fields, 'unidade':'102'})
        response = self.operate('editar', key='merge', imovel_id=second.data['imovel']['id'], campos={'unidade':'101'})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Property.objects.get(pk=first.pk).unidade, '101')

    def test_current_image_bytes_and_pending_review_block_publication(self):
        instance = self.create()
        self.ready(instance)
        image = instance.imagens.first()
        image.vistoria_pendente = True
        image.save()
        result = self.operate('publicar', key='pending', imovel_id=instance.pk)
        self.assertEqual(result.status_code, 400)
        self.assertIn('VISTORIA_DE_IMAGEM_PENDENTE', result.data['pendencias'])
        image.vistoria_pendente = False
        image.conteudo_sha256 = 'f'*64
        image.save()
        result = self.operate('publicar', key='tampered', imovel_id=instance.pk)
        self.assertEqual(result.status_code, 400)
        self.assertIn('CONTEUDO_DE_IMAGEM_DIVERGENTE', result.data['pendencias'])

    def test_public_response_does_not_expose_developer(self):
        instance = self.create()
        self.ready(instance)
        result = self.operate('publicar', key='publish', imovel_id=instance.pk)
        self.assertEqual(result.status_code, 200)
        public = self.client.get('/api/imoveis/')
        self.assertEqual(public.status_code, 200)
        self.assertNotIn('Fornecedor', str(public.data))
        self.assertNotIn('construtora', str(public.data))
