"""Provider-independent submissions; external AI never authorizes publication."""
import base64
import binascii
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import JSONParser

from apps.common.images import prepare_images
from apps.properties.models import PropertyImage
from .api import MGAImportViewSet, MGAUnitViewSet, TableImportSerializer, TableUnitSerializer
from .extraction.service import EDITABLE_FIELDS, stage_table
from .models import TableImport


def decode_file(value, limit=32*1024*1024):
    if not isinstance(value,str) or len(value)>4*((limit+2)//3):
        raise serializers.ValidationError('Arquivo excede o limite.')
    try:
        content=base64.b64decode(value,validate=True)
    except (ValueError,binascii.Error):
        raise serializers.ValidationError('Base64 inválido.') from None
    if not content or len(content)>limit:
        raise serializers.ValidationError('Arquivo vazio ou acima do limite.')
    return content


def private_storage():
    return FileSystemStorage(location=settings.ROBOT_DOCUMENTS_ROOT)


def store_blob(content):
    digest=hashlib.sha256(content).hexdigest()
    storage=private_storage()
    if not storage.exists(digest):
        # Immutable, content-addressed objects; never an external path or URL.
        storage.save(digest,ContentFile(content))
    return digest


class ExternalUnitSerializer(serializers.Serializer):
    fields=serializers.DictField()
    page=serializers.IntegerField(min_value=1,max_value=200)
    excerpt=serializers.CharField(max_length=5000)

    def validate_fields(self,value):
        if set(value)-(EDITABLE_FIELDS|{'origem_comercial'}):
            raise serializers.ValidationError('Campo desconhecido ou publicação/status não permitido.')
        if not all(v is None or type(v) in (str,int,float,bool) for v in value.values()):
            raise serializers.ValidationError('Campos devem conter valores simples.')
        if any(isinstance(v,str) and len(v)>5000 for v in value.values()):
            raise serializers.ValidationError('Texto de campo muito longo.')
        from apps.properties.models import Property
        from django.core.exceptions import FieldDoesNotExist
        import math
        for key,item in value.items():
            if isinstance(item,float) and not math.isfinite(item):
                raise serializers.ValidationError('Números devem ser finitos.')
            try:kind=Property._meta.get_field(key).get_internal_type()
            except FieldDoesNotExist:kind='CharField'
            if kind in ('CharField','TextField','URLField') and item is not None and not isinstance(item,str):
                raise serializers.ValidationError({key:'Campo textual exige texto.'})
        return value


class ExternalSubmissionSerializer(serializers.Serializer):
    nome=serializers.CharField(max_length=255)
    arquivo_base64=serializers.CharField(trim_whitespace=False)
    origem=serializers.CharField(max_length=255)
    agente=serializers.CharField(max_length=120)
    unidades=ExternalUnitSerializer(many=True,allow_empty=False,max_length=1500)
    referencia_externa=serializers.CharField(max_length=255,required=False,default='')


class AttachmentSerializer(serializers.Serializer):
    nome=serializers.CharField(max_length=255)
    arquivo_base64=serializers.CharField(trim_whitespace=False)
    escopo=serializers.ChoiceField(choices=['documento','empreendimento','unidade'],default='documento')
    unidade_id=serializers.IntegerField(min_value=1,required=False,allow_null=True)
    legenda=serializers.CharField(max_length=180,required=False,default='')


class RobotImportViewSet(MGAImportViewSet):
    @action(detail=False,methods=['get'],url_path='contrato')
    def contract(self,request):
        from apps.properties.models import Property
        from apps.properties.catalog_domain import WRITE_OPERATIONS, READ_OPERATIONS
        return Response({'version':'external-ai-1','fields':sorted(EDITABLE_FIELDS|{'origem_comercial'}),
            'types':dict(Property.Tipo.choices),'purposes':['venda','aluguel'],
            'source_required':True,'publication_automatic':False,
            'unit_format':{'fields':{'empreendimento':'Nome','unidade':'101','valor':'500000.12','area_privativa':'55.20','cidade':'Natal','uf':'RN','bairro':'Tirol','tipo':'apartamento','finalidade':'venda'},'page':1,'excerpt':'Trecho literal da fonte'},
            'image_scopes':['documento','empreendimento','unidade'],'image_review_required':True,
            'catalog': {'version': 'admin-catalog-2', 'endpoint': '/api/admin/robot/imoveis/',
                'serializer': 'AdminPropertySerializer', 'permission': 'active_staff_jwt',
                'operations': sorted({'criar','editar','imagem','publicar','despublicar'} | WRITE_OPERATIONS),
                'read_operations': sorted(READ_OPERATIONS), 'read_endpoint': 'administracao/?acao=<operation>',
                'policy_approval': 'human_superuser_django_admin', 'queue_concurrency': 1,
                'idempotency_key_required': True, 'creation_status': 'rascunho',
                'publication_revalidated': True, 'audit_persistent': True}})

    @action(detail=False,methods=['post'],url_path='resultado-externo',parser_classes=[JSONParser])
    def external_result(self,request):
        serializer=ExternalSubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data=serializer.validated_data
        content=decode_file(data['arquivo_base64'])
        if not data['nome'].lower().endswith(('.pdf','.png','.jpg','.jpeg','.webp','.xlsx','.csv','.txt')):
            raise serializers.ValidationError('Formato de documento não suportado.')
        source_hash=store_blob(content)
        pages={}
        units=[]
        for row in data['unidades']:
            fields=dict(row['fields'])
            if fields.get('origem_comercial',data['origem'])!=data['origem']:
                raise serializers.ValidationError('A origem da unidade deve corresponder à submissão.')
            fields['origem_comercial']=data['origem']
            warnings=['IA_EXTERNA_REQUER_REVISAO','DISPONIBILIDADE_PENDENTE']
            for field in ('empreendimento','unidade','tipo','finalidade','cidade','bairro','uf'):
                if not fields.get(field):warnings.append('CAMPO_PENDENTE:'+field)
            units.append({'fields':fields,'page':row['page'],'row':len(units)+1,'method':'ia-externa',
                'warnings':warnings,'raw':{'excerpt':row['excerpt'],'agent':data['agente'],
                'source_sha256':source_hash,'assistance':'ai-assisted','source_verification':'submitted-not-independently-verified'}})
            pages.setdefault(row['page'],[]).append(row['excerpt'])
        result={'filename':data['nome'],'content_sha256':source_hash,'parser_version':'external-ai-1',
            'developer_profile':'external-ai','context':{'origem_comercial':data['origem']},
            'reference':{'id':'external:'+source_hash,'canonical_name':'','source_code':'external'},
            'pages':[{'number':n,'method':'ia-externa','text':'\n'.join(text),'width':0,'height':0} for n,text in pages.items()],
            'units':units,'warnings':['IA_EXTERNA_REQUER_REVISAO'],
            'submission_digest':hashlib.sha256(json.dumps(units,sort_keys=True,allow_nan=False).encode()).hexdigest()}
        document,created=stage_table(result)
        with transaction.atomic():
            document=TableImport.objects.select_for_update().get(pk=document.pk)
            submissions=document.extraction.get('external_submissions',[])
            submission={'agent':data['agente'],'reference':data['referencia_externa'],'source_sha256':source_hash,
                'submitted_by':request.user.pk}
            if submission not in submissions:submissions.append(submission)
            document.extraction={**document.extraction,'external_submissions':submissions,'source_blob':source_hash}
            document.save(update_fields=['extraction'])
        return Response(TableImportSerializer(document).data,status=201 if created else 200)

    @action(detail=True,methods=['get','post'],url_path='anexos',parser_classes=[JSONParser])
    def attach(self,request,pk=None):
        if request.method=='GET':
            return Response(self.get_object().extraction.get('attachments',[]))
        serializer=AttachmentSerializer(data=request.data);serializer.is_valid(raise_exception=True)
        data=serializer.validated_data
        document=self.get_object()
        unit_id=data.get('unidade_id')
        if unit_id and not document.units.filter(pk=unit_id).exists():
            raise serializers.ValidationError('Unidade não pertence à extração.')
        if data['escopo']=='unidade' and not unit_id:
            raise serializers.ValidationError('Imagem de unidade exige unidade_id.')
        content=decode_file(data['arquivo_base64'],10*1024*1024)
        original_hash=store_blob(content)
        picture=prepare_images([ContentFile(content,name=data['nome'])])[0]
        normalized=picture.read();image_hash=store_blob(normalized)
        attachment={'sha256':image_hash,'original_sha256':original_hash,'nome':data['nome'],
            'escopo':data['escopo'],'unidade_id':unit_id,'legenda':data['legenda'],'mime_type':'image/jpeg',
            'submitted_by':request.user.pk,'reviewed':False}
        with transaction.atomic():
            document=TableImport.objects.select_for_update().get(pk=document.pk)
            attachments=document.extraction.get('attachments',[])
            existing=next((a for a in attachments if (a['sha256'],a['escopo'],a.get('unidade_id'))==(image_hash,data['escopo'],unit_id)),None)
            if existing:return Response(existing)
            document.extraction={**document.extraction,'attachments':[*attachments,attachment]}
            document.save(update_fields=['extraction'])
        return Response(attachment,status=201)

    @action(detail=True,methods=['get'],url_path=r'anexos/(?P<sha256>[a-f0-9]{64})')
    def attachment_image(self,request,pk=None,sha256=None):
        document=self.get_object()
        item=next((a for a in document.extraction.get('attachments',[]) if a['sha256']==sha256),None)
        if not item:return Response({'detail':'Anexo não encontrado.'},status=404)
        with private_storage().open(sha256,'rb') as stream:content=stream.read()
        return Response({**item,'arquivo_base64':base64.b64encode(content).decode()})


class RobotUnitViewSet(MGAUnitViewSet):
    @action(detail=True,methods=['post'],url_path='anexar-imagem',parser_classes=[JSONParser])
    def attach_image(self,request,pk=None):
        unit=self.get_object()
        digest=request.data.get('sha256')
        if request.data.get('confirmar_vinculo') is not True:
            raise serializers.ValidationError('Confirme explicitamente o vínculo da foto com o imóvel.')
        item=next((a for a in unit.document.extraction.get('attachments',[]) if a['sha256']==digest and a['escopo']!='documento'),None)
        if not item or item.get('unidade_id') not in (None,unit.pk):
            raise serializers.ValidationError('Anexo sem vínculo compatível com esta unidade.')
        if item['escopo']=='empreendimento':
            projects=set(unit.document.units.values_list('fields__empreendimento',flat=True))
            if len(projects)!=1 or not unit.fields.get('empreendimento'):
                raise serializers.ValidationError('Acervo comum exige extração de um único empreendimento.')
        if not unit.imported_property_id:
            raise serializers.ValidationError('Importe primeiro o rascunho.')
        from apps.properties.models import Property
        with transaction.atomic():
            property=Property.objects.select_for_update().get(pk=unit.imported_property_id)
            if property.status!='rascunho':
                raise serializers.ValidationError('Este fluxo anexa fotos somente a rascunhos.')
            old=property.imagens.filter(conteudo_sha256=digest).first()
            if old:return Response({'id':old.pk,'created':False})
            if property.imagens.count()>=10:
                raise serializers.ValidationError('Galeria já possui dez imagens; revise antes de acrescentar.')
            with private_storage().open(digest,'rb') as stream:content=stream.read()
            photo=PropertyImage(imovel=property,imagem=ContentFile(content,name=digest+'.jpg'),
                legenda=item['legenda'],conteudo_sha256=digest,vistoria_pendente=True,
                ordem=property.imagens.count(),imagem_capa=not property.imagens.exists())
            photo.save()
            unit.evidence={**unit.evidence,'external_images':[*unit.evidence.get('external_images',[]),
                {'id':photo.pk,'sha256':digest,'original_sha256':item['original_sha256'],'scope':item['escopo'],'attached_by':request.user.pk}]}
            unit.save(update_fields=['evidence'])
        return Response({'id':photo.pk,'created':True,'vistoria_pendente':True},status=201)
