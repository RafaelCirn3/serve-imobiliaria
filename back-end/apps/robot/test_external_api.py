import base64
import tempfile
from io import BytesIO
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from PIL import Image
from .models import TableImport
from apps.properties.models import Property


class ExternalRobotTests(TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        settings=override_settings(ROBOT_DOCUMENTS_ROOT=self.directory.name+'/private',MEDIA_ROOT=self.directory.name+'/media')
        settings.enable();self.addCleanup(settings.disable)
        self.client=APIClient();self.user=get_user_model().objects.create_user(username='external-agent',is_staff=True)
        self.client.force_authenticate(self.user)
        self.payload={'nome':'tabela.csv','arquivo_base64':base64.b64encode(b'101,500000.12,55.20').decode(),
            'origem':'Construtora nova','agente':'IA externa de teste','unidades':[{'fields':{
                'empreendimento':'Edifício Teste','unidade':'101','tipo':'apartamento','finalidade':'venda',
                'cidade':'Natal','uf':'RN','bairro':'Tirol','valor':'500000.12','area_privativa':'55.20'},
                'page':1,'excerpt':'101,500000.12,55.20'}]}

    def submit(self):
        response=self.client.post('/api/admin/robot/extracoes/resultado-externo/',self.payload,format='json')
        self.assertEqual(response.status_code,201,response.data)
        return response.data

    def test_external_source_is_not_mga_and_repeat_is_idempotent(self):
        doc=self.submit()
        self.assertEqual(doc['developer_profile'],'external-ai')
        self.assertEqual(doc['units'][0]['fields']['valor'],'500000.12')
        self.assertFalse(doc['units'][0]['reviewed'])
        self.assertIn('IA_EXTERNA_REQUER_REVISAO',doc['units'][0]['warnings'])
        self.assertEqual(self.client.post('/api/admin/robot/extracoes/resultado-externo/',self.payload,format='json').status_code,200)
        self.assertEqual(TableImport.objects.count(),1)
        self.assertEqual(Property.objects.count(),0)
        self.assertTrue(TableImport.objects.get().extraction['reference']['id'].startswith('external:'))
        self.payload['unidades'][0]['fields']['valor']='510000.12'
        self.assertEqual(self.client.post('/api/admin/robot/extracoes/resultado-externo/',self.payload,format='json').status_code,201)
        self.assertEqual(TableImport.objects.count(),2)

    def test_status_injection_auth_and_invalid_bytes_are_rejected(self):
        self.payload['unidades'][0]['fields']['status']='publicado'
        self.assertEqual(self.client.post('/api/admin/robot/extracoes/resultado-externo/',self.payload,format='json').status_code,400)
        self.payload['unidades'][0]['fields'].pop('status');self.payload['arquivo_base64']='%%%'
        self.assertEqual(self.client.post('/api/admin/robot/extracoes/resultado-externo/',self.payload,format='json').status_code,400)
        self.client.force_authenticate(None)
        self.assertIn(self.client.post('/api/admin/robot/extracoes/resultado-externo/',{},format='json').status_code,[401,403])

    def test_generic_native_upload_accepts_unregistered_origin(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        file=SimpleUploadedFile('tabela.csv',b'unidade,valor\n101,500000',content_type='text/csv')
        response=self.client.post('/api/admin/robot/extracoes/',{'arquivo':file,'source_folder_id':'external-new-builder','perfil':'generico','preview':'true'},format='multipart')
        self.assertEqual(response.status_code,200,response.data)
        self.assertEqual(response.data['developer_profile'],'generico')
        self.assertEqual(response.data['reference']['source_code'],'external')

    def test_private_image_analysis_to_draft_gallery_and_published_guard(self):
        doc=self.submit();unit=doc['units'][0]['id']
        image=BytesIO();Image.new('RGB',(20,30),'blue').save(image,format='PNG')
        data={'nome':'foto.png','arquivo_base64':base64.b64encode(image.getvalue()).decode(),'escopo':'unidade','unidade_id':unit,'legenda':'Foto da unidade'}
        url=f"/api/admin/robot/extracoes/{doc['id']}/anexos/"
        attached=self.client.post(url,data,format='json');self.assertEqual(attached.status_code,201,attached.data)
        digest=attached.data['sha256']
        self.assertEqual(len(self.client.get(url).data),1)
        self.assertEqual(self.client.get(url+digest+'/').data['mime_type'],'image/jpeg')
        self.assertEqual(self.client.get('/media/'+digest).status_code,404)
        with patch('apps.robot.extraction.service.schedule_location'):
            imported=self.client.post(f'/api/admin/robot/unidades/{unit}/importar/')
        self.assertEqual(imported.status_code,201,imported.data)
        prop=Property.objects.get();self.assertEqual(prop.status,'rascunho')
        bind=f'/api/admin/robot/unidades/{unit}/anexar-imagem/'
        self.assertEqual(self.client.post(bind,{'sha256':digest},format='json').status_code,400)
        self.assertEqual(self.client.post(bind,{'sha256':digest,'confirmar_vinculo':True},format='json').status_code,201)
        self.assertTrue(prop.imagens.get().vistoria_pendente)
        self.assertEqual(self.client.post(bind,{'sha256':digest,'confirmar_vinculo':True},format='json').status_code,200)
        prop.status='publicado';prop.save()
        self.assertEqual(self.client.post(bind,{'sha256':digest,'confirmar_vinculo':True},format='json').status_code,400)
        self.assertEqual(self.client.get('/api/imoveis/').data['count'],1)

    def test_document_images_never_enter_gallery_and_cross_document_unit_rejected(self):
        doc=self.submit();unit=doc['units'][0]['id']
        image=BytesIO();Image.new('RGB',(10,10)).save(image,format='PNG')
        data={'nome':'tabela.png','arquivo_base64':base64.b64encode(image.getvalue()).decode()}
        url=f"/api/admin/robot/extracoes/{doc['id']}/anexos/"
        digest=self.client.post(url,data,format='json').data['sha256']
        response=self.client.post(f'/api/admin/robot/unidades/{unit}/anexar-imagem/',{'sha256':digest,'confirmar_vinculo':True},format='json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(self.client.post(url,{**data,'unidade_id':9999},format='json').status_code,400)
