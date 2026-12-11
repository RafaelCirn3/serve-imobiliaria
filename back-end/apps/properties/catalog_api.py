"""Authenticated catalog operations shared by remote MCP and administrative clients."""
import base64
import binascii
import hashlib
import json
from collections import Counter
from copy import copy

from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer

from apps.common.images import prepare_images
from apps.common.permissions import IsAdminUserOnly
from .filters import PropertyFilter
from .models import CatalogMutex, CatalogOperation, Property, PropertyImage, PublicationContent
from .publications import PublicationGroups
from .serializers import AdminPropertySerializer


def plain(value):
    return json.loads(JSONRenderer().render(value))


def duplicates(fields, exclude=None):
    # Exact unit identity is distinct from a related project. No name-only merges.
    keys = ('empreendimento', 'unidade', 'torre', 'finalidade', 'cidade', 'uf')
    rows = Property.objects.exclude(pk=exclude).order_by('pk')
    if not fields.get('empreendimento') or not fields.get('unidade'):
        return rows.filter(titulo__iexact=fields.get('titulo', ''), cidade__iexact=fields.get('cidade', ''),
                           endereco__iexact=fields.get('endereco', ''), finalidade=fields.get('finalidade', ''))
    for key in keys:
        rows = rows.filter(**{key + '__iexact': str(fields.get(key) or '').strip()})
    return rows


def publication_check(instance, context):
    serializer = AdminPropertySerializer(instance, data={'status': 'publicado'}, partial=True, context=context)
    issues = []
    if instance.status not in ('rascunho', 'publicado'):
        issues.append('STATUS_NAO_ELEGIVEL')
    if not serializer.is_valid():
        issues.append({'campos': serializer.errors})
    if not instance.valor or instance.valor <= 0:
        issues.append('PRECO_INVALIDO')
    if not (instance.area_total or instance.area_privativa):
        issues.append('NATUREZA_E_VALOR_DA_AREA_NAO_CONFIRMADOS')
    if not instance.logradouro:
        issues.append('ENDERECO_INCOMPLETO')
    if duplicates(AdminPropertySerializer(instance).data, instance.pk).exists():
        issues.append('DUPLICIDADE_DE_UNIDADE')
    images = list(instance.imagens.all())
    if not 6 <= len(images) <= 10:
        issues.append('QUANTIDADE_DE_FOTOS')
    if sum(i.imagem_capa for i in images) != 1:
        issues.append('CAPA_INVALIDA')
    if images and (not images[0].imagem_capa or images[0].categoria != 'fachada'):
        issues.append('CAPA_INVALIDA')
    from apps.robot.publication_readiness import CAPS
    categories = Counter(i.categoria for i in images)
    if any(categories[k] > limit for k, limit in CAPS.items()):
        issues.append('LIMITES_DA_GALERIA')
    order = {'fachada': 0, 'lazer': 1, 'internos': 2}
    positions = [order.get(i.categoria, 9) for i in images]
    if positions != sorted(positions) or 9 in positions:
        issues.append('CATEGORIAS_OU_ORDEM_INVALIDAS')
    if len({i.conteudo_sha256 for i in images}) != len(images):
        issues.append('IMAGENS_DUPLICADAS')
    for image in images:
        if image.vistoria_pendente or not image.categoria or not image.conteudo_sha256:
            issues.append('VISTORIA_DE_IMAGEM_PENDENTE')
        try:
            with image.imagem.open('rb') as stream:
                if hashlib.sha256(stream.read()).hexdigest() != image.conteudo_sha256:
                    issues.append('CONTEUDO_DE_IMAGEM_DIVERGENTE')
        except (OSError, ValueError):
            issues.append('ARQUIVO_DE_IMAGEM_AUSENTE')
    if PublicationGroups.explicitly_unavailable(instance):
        issues.append('UNIDADE_NAO_DISPONIVEL')
    origin = PublicationGroups.latest_origin(instance)
    if origin and (not origin.reviewed or origin.warnings):
        issues.append('REVISAO_DA_FONTE_PENDENTE')
    if instance.grupo_publicacao:
        content = PublicationContent.objects.filter(grupo_publicacao=instance.grupo_publicacao).first()
        if not content or not content.descricao_aprovada or not content.confirmed_stock():
            issues.append('CONTEUDO_OU_ESTOQUE_NAO_APROVADO')
    else:
        # Stock must have an existing reviewed evidence path; MCP cannot assert it implicitly.
        issues.append('ESTOQUE_SEM_COMPROVACAO_VIGENTE')
    return {'valido': not issues, 'pendencias': issues, 'imovel_id': instance.pk}


class CatalogViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAdminUserOnly]
    serializer_class = AdminPropertySerializer
    queryset = Property.objects.prefetch_related('imagens').all()
    filterset_class = PropertyFilter
    search_fields = ['titulo', 'empreendimento', 'unidade', 'cidade', 'bairro']
    ordering_fields = ['id', 'valor', 'criado_em', 'atualizado_em']

    def list(self, request):
        rows = self.filter_queryset(self.get_queryset()).order_by('pk')
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def retrieve(self, request, pk=None):
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=False, methods=['get'], url_path='duplicidades')
    def find_duplicates(self, request):
        if not request.query_params.get('empreendimento') and not request.query_params.get('titulo'):
            raise ValidationError('Informe empreendimento ou título e cidade.')
        if request.query_params.get('empreendimento') and not request.query_params.get('unidade'):
            rows = self.get_queryset().filter(empreendimento__iexact=request.query_params['empreendimento']).order_by('pk')
        else:
            rows = duplicates(request.query_params)
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=['get'], url_path='validar-publicacao')
    def validate_publication(self, request, pk=None):
        return Response(publication_check(self.get_object(), self.get_serializer_context()))

    @action(detail=False, methods=['post'], url_path='operar')
    def operate(self, request):
        payload = request.data
        if not isinstance(payload, dict):
            raise ValidationError('Informe um objeto JSON.')
        key = payload.get('chave_idempotencia')
        operation = payload.get('operacao')
        if not isinstance(key, str) or not 1 <= len(key) <= 128:
            raise ValidationError('Informe chave_idempotencia de 1 a 128 caracteres.')
        if operation not in ('criar', 'editar', 'imagem', 'publicar', 'despublicar'):
            raise ValidationError('Operação inválida.')
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
        with transaction.atomic():
            CatalogMutex.objects.get_or_create(name='catalog')
            CatalogMutex.objects.select_for_update().get(name='catalog')
            receipt = CatalogOperation.objects.filter(user=request.user, key=key).first()
            if receipt:
                if receipt.fingerprint != digest:
                    return Response({'detail': 'Chave reutilizada com outro conteúdo.'}, status=409)
                return Response(receipt.response)
            if operation != 'criar' and (type(payload.get('imovel_id')) is not int or payload['imovel_id'] < 1):
                raise ValidationError('imovel_id deve ser um inteiro positivo.')
            instance = None if operation == 'criar' else get_object_or_404(Property.objects.select_for_update(), pk=payload['imovel_id'])
            before = plain(self.get_serializer(instance).data) if instance else {}
            fields = payload.get('campos', {})
            if not isinstance(fields, dict):
                raise ValidationError('campos deve ser um objeto.')
            if operation in ('criar', 'editar'):
                if 'status' in fields:
                    raise ValidationError('Use as operações explícitas de publicação/despublicação.')
                unknown = set(fields) - {k for k, v in self.get_serializer().fields.items() if not v.read_only}
                if unknown:
                    raise ValidationError({'campos_desconhecidos': sorted(unknown)})
                if instance is None:
                    fields = {**fields, 'status': 'rascunho'}
                serializer = self.get_serializer(instance, data=fields, partial=instance is not None)
                serializer.is_valid(raise_exception=True)
                candidate = copy(instance) if instance else Property()
                for name, value in serializer.validated_data.items():
                    setattr(candidate, name, value)
                if duplicates(vars(candidate), instance.pk if instance else None).exists():
                    return Response({'detail': 'Unidade já cadastrada; consulte duplicidades.'}, status=409)
                if instance and instance.status == 'publicado':
                    raise ValidationError('Despublique antes de editar pelo MCP.')
                instance = serializer.save()
            elif operation == 'imagem':
                if instance.status != 'rascunho':
                    raise ValidationError('Anexe imagens somente a rascunhos.')
                encoded = payload.get('arquivo_base64', '')
                if not isinstance(encoded, str) or len(encoded) > 14 * 1024 * 1024:
                    raise ValidationError('Imagem excede 10 MB.')
                try:
                    raw = base64.b64decode(encoded, validate=True)
                except (ValueError, binascii.Error):
                    raise ValidationError('Base64 inválido.')
                image = prepare_images([ContentFile(raw, name='upload')])[0]
                sha = hashlib.sha256(image.read()).hexdigest()
                image.seek(0)
                if not instance.imagens.filter(conteudo_sha256=sha).exists():
                    if instance.imagens.count() >= 10:
                        raise ValidationError('Limite de dez imagens.')
                    instance.imagens.create(imagem=image, conteudo_sha256=sha, vistoria_pendente=True,
                                           legenda=str(payload.get('legenda', ''))[:180])
            else:
                if operation == 'publicar':
                    validation = publication_check(instance, self.get_serializer_context())
                    if not validation['valido']:
                        return Response(validation, status=400)
                serializer = self.get_serializer(instance, data={'status': 'publicado' if operation == 'publicar' else 'rascunho'}, partial=True)
                serializer.is_valid(raise_exception=True)
                serializer.save()
            instance.refresh_from_db()
            after = plain(self.get_serializer(instance).data)
            result = {'operacao': operation, 'imovel': after}
            CatalogOperation.objects.create(user=request.user, key=key, operation=operation, fingerprint=digest,
                                            property_id=instance.pk, before=before, after=after, response=result)
            return Response(result)
