from django.db.models import Q, Max, Count, OuterRef, Subquery, Case, When, F, DecimalField
from rest_framework import status, viewsets, serializers
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser, JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.common.permissions import IsAdminUserOnly

from .filters import PropertyFilter
from apps.common.images import prepare_images
from django.db import transaction

from .models import Property, PropertyImage
from .serializers import AdminPropertySerializer, PropertyImageSerializer, PublicPropertySerializer
from .serializers import MapPropertySerializer, PublicUnitSerializer
from django.conf import settings


class PublicPropertyViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PublicPropertySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
    filterset_class = PropertyFilter
    search_fields = ["titulo", "descricao", "bairro", "cidade", "logradouro"]
    ordering_fields = ["valor", "publicado_em", "destaque"]

    @action(detail=False, methods=['get'], url_path='resumo-publico')
    def public_summary(self, request):
        from .models import PublicationContent
        publications = self.filter_queryset(self.get_queryset())
        units = super().filter_queryset(self.get_queryset())
        keys = list(publications.exclude(grupo_publicacao='').values_list('grupo_publicacao', flat=True))
        profiles = [p for p in PublicationContent.objects.filter(grupo_publicacao__in=keys) if p.confirmed_stock()]
        return Response({'anuncios': publications.count(), 'empreendimentos': len(keys),
            'unidades_catalogadas': units.count(),
            'unidades_disponiveis_confirmadas': sum(p.unidades_disponiveis for p in profiles) if profiles else None,
            'empreendimentos_com_estoque_conferido': len(profiles)})

    def get_queryset(self):
        from apps.robot.models import TableUnit
        from .publications import PublicationGroups
        if not hasattr(self, '_source_unavailable_ids'):
            seen, blocked = set(), []
            origins = TableUnit.objects.filter(imported_property__status=Property.Status.PUBLICADO).select_related('document').order_by('imported_property_id', '-document__created_at', '-pk')
            for origin in origins:
                if origin.imported_property_id in seen:
                    continue
                seen.add(origin.imported_property_id)
                if PublicationGroups.origin_unavailable(origin):
                    blocked.append(origin.imported_property_id)
            self._source_unavailable_ids = blocked
        return Property.objects.prefetch_related("imagens").filter(status=Property.Status.PUBLICADO).exclude(
            pk__in=self._source_unavailable_ids).exclude(commercial_review__availability='indisponivel').exclude(
            commercial_review__situation__in=('vendida','alugada','reservada'))

    def filter_queryset(self, queryset):
        # Filter units first, so a matching unit never disappears just because
        # another unit represents its tower. Then emit only one card per group.
        queryset = super().filter_queryset(queryset)
        representative = queryset.filter(grupo_publicacao=OuterRef("grupo_publicacao")).order_by("id").values("pk")[:1]
        queryset = queryset.filter(Q(grupo_publicacao="") | Q(pk=Subquery(representative)))
        ordering = queryset.query.order_by
        if any(field.lstrip("-") == "valor" for field in ordering):
            minimum = self.get_queryset().filter(
                grupo_publicacao=OuterRef("grupo_publicacao"), valor__gt=0).order_by("valor").values("valor")[:1]
            queryset = queryset.annotate(publication_price=Case(
                When(grupo_publicacao="", then=F("valor")), default=Subquery(minimum),
                output_field=DecimalField(max_digits=14, decimal_places=2)))
            queryset = queryset.order_by(*(field.replace("valor", "publication_price") if field.lstrip("-") == "valor" else field for field in ordering), "pk")
        return queryset

    def retrieve(self, request, *args, **kwargs):
        property = self.public_property(kwargs["slug"])
        if property.grupo_publicacao:
            property = self.get_queryset().filter(grupo_publicacao=property.grupo_publicacao).order_by("id").first()
        return Response(self.get_serializer(property).data)

    def public_property(self, slug):
        from django.shortcuts import get_object_or_404
        import re

        opaque = re.fullmatch(r"imovel-publico-([0-9]+)", slug)
        if opaque:
            return get_object_or_404(self.get_queryset(), pk=int(opaque.group(1)))
        suffix = slug.rsplit("-", 1)[-1]
        if re.fullmatch(r"[a-f0-9]{64}", suffix):
            current = self.get_queryset().filter(grupo_publicacao=suffix).order_by("id").first()
            if current:
                return current
            # Preserve public links generated by the previous grouping policy.
            from hashlib import sha256
            from apps.locations.normalization import normalized
            for candidate in self.get_queryset().filter(agrupar_publicacao=True).order_by("id"):
                fields = ("construtora", "empreendimento", "cidade", "torre", "finalidade", "tipo")
                legacy = sha256("|".join(normalized(getattr(candidate, f)) for f in fields).encode()).hexdigest()
                if legacy == suffix:
                    return candidate
            from django.http import Http404
            raise Http404
        return get_object_or_404(self.get_queryset(), slug=slug)

    @action(detail=True, methods=["get"], url_path="unidades", permission_classes=[IsAdminUserOnly])
    def units(self, request, slug=None):
        from django.shortcuts import get_object_or_404

        property = self.public_property(slug)
        queryset = self.get_queryset().filter(grupo_publicacao=property.grupo_publicacao) if property.grupo_publicacao else self.get_queryset().filter(pk=property.pk)
        # Detailed prices remain restricted to administrative users.
        rows = PublicUnitSerializer(queryset.order_by("valor"), many=True).data
        seen, options = set(), []
        for row in rows:
            signature = tuple(row.items())
            if signature not in seen:
                seen.add(signature)
                options.append(row)
        return Response(options)

    @action(detail=False, methods=["get"], url_path="mapa")
    def map_properties(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        total = queryset.count()
        located = queryset.filter(latitude__isnull=False, longitude__isnull=False)
        located_count = located.count()
        limit = settings.MAP_RESULT_LIMIT
        data = MapPropertySerializer(located[:limit], many=True, context={"request": request}).data
        return Response({"count": total, "geolocalizados": located_count,
                         "sem_coordenadas": total - located_count, "limite": limit,
                         "truncado": located_count > limit, "results": data})

    @action(detail=False, methods=["get"], url_path="destaques")
    def destaques(self, request):
        queryset = self.filter_queryset(self.get_queryset().filter(destaque=True).order_by("-valor"))
        return Response({"count": queryset.count(), "next": None, "previous": None,
                         "results": self.get_serializer(queryset, many=True).data})

    @action(detail=False, methods=["get"], url_path="busca")
    def busca(self, request):
        termo = request.query_params.get("q", "")
        queryset = self.filter_queryset(self.get_queryset())
        if termo:
            queryset = queryset.filter(
                Q(titulo__icontains=termo)
                | Q(descricao__icontains=termo)
                | Q(bairro__icontains=termo)
                | Q(cidade__icontains=termo)
                | Q(logradouro__icontains=termo)
            )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        return Response(self.get_serializer(queryset, many=True).data)


class AdminPropertyViewSet(viewsets.ModelViewSet):
    serializer_class = AdminPropertySerializer
    permission_classes = [IsAdminUserOnly]
    queryset = Property.objects.prefetch_related("imagens").all()
    filterset_class = PropertyFilter
    search_fields = ["titulo", "descricao", "bairro", "cidade"]
    ordering_fields = ["valor", "publicado_em", "destaque", "criado_em"]

    @action(detail=False, methods=['get'], url_path='empreendimentos')
    def projects(self, request):
        from .project_review import project_queue
        properties = self.filter_queryset(self.get_queryset()).prefetch_related('table_origins__document').order_by('id')
        rows = project_queue(properties)
        page = self.paginate_queryset(rows)
        return self.get_paginated_response(page) if page is not None else Response(rows)

    @action(detail=True, methods=['get'], url_path='previa-empreendimento')
    def project_preview(self, request, pk=None):
        from .publications import PublicationGroups
        property = self.get_object()
        members = (self.get_queryset().filter(grupo_publicacao=property.grupo_publicacao)
                   if property.grupo_publicacao else self.get_queryset().filter(pk=property.pk))
        members = list(members.filter(status__in=('rascunho', 'publicado')).prefetch_related('table_origins__document').order_by('id'))
        if not members:
            return Response({'detail': 'Não há unidades ativas para esta prévia.'}, status=400)
        representative = members[0]
        context = {**self.get_serializer_context(), 'publication_preview_members': members}
        policy = PublicationGroups(members, context)
        context['publication_groups'] = policy
        reference = policy.reference_price(members)
        from .serializers import PublicPropertySerializer
        public = PublicPropertySerializer(representative, context=context).data
        public['previa_administrativa'] = True
        return Response({'publicacao': public, 'gestao': {
            'somente_cadastros_salvos': True, 'unidades_cadastradas': len(members),
            'unidade_preco_referencia_id': reference.pk if reference else None,
            'unidade_preco_referencia': reference.unidade if reference else None,
            'publicacao_automatica': False}})

    @action(detail=True, methods=['get', 'patch'], url_path='conteudo-empreendimento')
    def project_content(self, request, pk=None):
        from .models import PublicationContent
        from .serializers import PublicationContentSerializer
        property = self.get_object()
        if not property.grupo_publicacao:
            return Response({'detail': 'Ative e salve o agrupamento por empreendimento primeiro.'}, status=400)
        content = PublicationContent.objects.filter(grupo_publicacao=property.grupo_publicacao).first()
        content = content or PublicationContent(grupo_publicacao=property.grupo_publicacao)
        if request.method == 'PATCH':
            payload = request.data.copy()
            if any(k in payload for k in ('descricao', 'descricao_fonte')) and 'descricao_aprovada' not in payload:
                payload['descricao_aprovada'] = False
            if any(k in payload for k in ('unidades_disponiveis', 'estoque_fonte_sha256', 'estoque_conferido_em', 'estoque_valido_ate')) and 'estoque_aprovado' not in payload:
                payload['estoque_aprovado'] = False
            serializer = PublicationContentSerializer(content, data=payload, partial=True)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data)
        return Response(PublicationContentSerializer(content).data)

    @action(detail=True, methods=['post'], url_path='extrair-book', parser_classes=[MultiPartParser, FormParser])
    def extract_book(self, request, pk=None):
        import hashlib
        from pathlib import Path
        from apps.robot.extraction.document import DocumentExtractor, ExtractionError
        property = self.get_object()
        upload = request.FILES.get('book')
        if not property.grupo_publicacao or not upload or upload.size > 32*1024*1024:
            return Response({'detail': 'Informe um empreendimento agrupado e um PDF de até 32 MB.'}, status=400)
        try:
            selected = sorted({int(value.strip()) for value in request.data.get('paginas', '').split(',')})
            if not selected or len(selected) > 5 or min(selected) < 1:
                raise ValueError
        except ValueError:
            return Response({'detail': 'Informe até cinco páginas, separadas por vírgula.'}, status=400)
        content = upload.read()
        if not content.startswith(b'%PDF-'):
            return Response({'detail': 'O arquivo precisa ser um PDF.'}, status=400)
        try:
            pages = DocumentExtractor().extract(content, upload.name, prefer_native=True)
        except ExtractionError as error:
            return Response({'detail': str(error)}, status=400)
        chosen = [p for p in pages if p.number in selected]
        if len(chosen) != len(selected) or not all(p.text.strip() for p in chosen):
            return Response({'detail': 'Páginas inexistentes ou sem texto legível. Confira a seleção.'}, status=400)
        digest = hashlib.sha256(content).hexdigest()
        archive = Path(settings.BASE_DIR)/'reports'/'robot-books'
        archive.mkdir(parents=True, exist_ok=True)
        (archive/(digest+'.pdf')).write_bytes(content)
        # Return a reviewable proposal. Uploading never approves or publishes text.
        return Response({'descricao': '\n\n'.join(p.text.strip() for p in chosen),
            'descricao_aprovada': False, 'descricao_fonte': {'arquivo_id': 'upload:'+digest,
                'sha256': digest, 'paginas': selected, 'metodos': [p.method for p in chosen]}})

    @action(detail=False, methods=["get"], url_path="resumo")
    def summary(self, request):
        from apps.leads.models import Lead
        counts = self.get_queryset().aggregate(
            total=Count('id', distinct=True),
            publicados=Count('id', filter=Q(status='publicado'), distinct=True),
            rascunhos=Count('id', filter=Q(status='rascunho'), distinct=True),
            sem_fotos=Count('id', filter=Q(imagens__isnull=True), distinct=True),
        )
        return Response({**counts, 'leads': Lead.objects.count()})

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.status = Property.Status.INATIVO
        instance.save(update_fields=["status", "atualizado_em"])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True,
        methods=["post"],
        url_path="imagens",
        parser_classes=[MultiPartParser, FormParser],
    )
    def upload_images(self, request, pk=None):
        imovel = self.get_object()
        files = request.FILES.getlist("imagens") or request.FILES.getlist("imagem")
        if not files:
            return Response({"detail": "Envie um ou mais arquivos no campo imagens."}, status=status.HTTP_400_BAD_REQUEST)

        files = prepare_images(files)
        created = []
        capa_requested = str(request.data.get("imagem_capa", "")).lower() in {"1", "true", "sim"}
        metadata = serializers.Serializer(data=request.data)
        metadata.fields['legenda'] = serializers.CharField(max_length=180, required=False, allow_blank=True, default='')
        metadata.fields['ordem'] = serializers.IntegerField(min_value=0, required=False)
        metadata.is_valid(raise_exception=True)
        start = metadata.validated_data.get('ordem', (imovel.imagens.aggregate(last=Max('ordem'))['last'] or 0) + 1)
        stored = []
        try:
            with transaction.atomic():
                for index, file in enumerate(files):
                    image = PropertyImage(imovel=imovel, legenda=metadata.validated_data['legenda'],
                                          ordem=start + index, imagem_capa=capa_requested and index == 0)
                    image.imagem.save(file.name, file, save=False)
                    stored.append(image.imagem)
                    image.save()
                    created.append(image)
        except Exception:
            for image in stored:
                image.delete(save=False)
            raise

        return Response(PropertyImageSerializer(created, many=True, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=["patch", "delete"],
        url_path=r"imagens/(?P<image_pk>[^/.]+)",
        parser_classes=[MultiPartParser, FormParser, JSONParser],
    )
    def image_detail(self, request, pk=None, image_pk=None):
        imovel = self.get_object()
        image = PropertyImage.objects.filter(imovel=imovel, pk=image_pk).first()
        if image is None:
            return Response({"detail": "Imagem não encontrada."}, status=status.HTTP_404_NOT_FOUND)

        if request.method == "DELETE":
            image.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        serializer = PropertyImageSerializer(image, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
