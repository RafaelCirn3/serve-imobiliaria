"""Serviço compartilhado por CLI, API e MCP; inserção apenas como rascunho."""

from dataclasses import asdict
import hashlib
import json
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.properties.serializers import AdminPropertySerializer
from apps.robot.models import ImportedUnitIdentity, TableImport, TableUnit
from apps.robot.profiles import normalize
from .document import DocumentExtractor, ExtractionError
from .mga import MGATableParser
from .registry import get_parser
from .other_sources import AllianceTableParser, BrasconAvulsoParser, HolandaAvulsoParser, GenericTableParser, DRXTableParser
from .defaults import CommercialDefaults
from .layouts import TFTableParser, BautenTableParser, HolandaHotelParser, UrbanPrimeParser, PiramideTableParser, SharedTableParser
from .references import reference_for
from .reference_facts import complement_units
from .moss import MossTableParser
from .arc import ArcSpaceParser
from .complement_catalog import apply_catalog
from .property_values import map_values
from apps.robot.sources import DEFAULT_SOURCES
from apps.robot.profile_defaults import PROFILES


CONTEXT_FIELDS = {"empreendimento", "cidade", "bairro", "uf", "tipo", "finalidade", "construtora", "endereco", "natureza_area", "origem_comercial"}
EDITABLE_FIELDS = {"empreendimento", "unidade", "torre", "andar", "tipologia", "valor", "area_informada", "medidas", "cidade", "bairro", "uf", "endereco", "tipo", "finalidade", "descricao", "construtora", "quartos", "suites", "vagas", "mobiliado"}
EDITABLE_FIELDS |= {"previsao_entrega", "registro_incorporacao"}
EDITABLE_FIELDS |= {"area_total", "area_privativa", "logradouro", "numero", "complemento", "cep"}
EDITABLE_FIELDS.add("banheiros")


SOURCE_PARSERS = {
    DEFAULT_SOURCES[2][1]: (ArcSpaceParser, "arc-space"),
    DEFAULT_SOURCES[6][1]: (MossTableParser, "icon"),
    DEFAULT_SOURCES[4][1]: (UrbanPrimeParser, "source-03"),
    DEFAULT_SOURCES[5][1]: (PiramideTableParser, "source-04"),
    DEFAULT_SOURCES[7][1]: (SharedTableParser, "source-06"),
    DEFAULT_SOURCES[8][1]: (TFTableParser, "tf"),
    DEFAULT_SOURCES[10][1]: (SharedTableParser, "source-09"),
    DEFAULT_SOURCES[11][1]: (BautenTableParser, "bauten"),
    DEFAULT_SOURCES[14][1]: (HolandaHotelParser, "holanda-hotel"),
    DEFAULT_SOURCES[15][1]: (HolandaHotelParser, "holanda-hotel"),
    DEFAULT_SOURCES[3][1]: (DRXTableParser, "drx"),
    DEFAULT_SOURCES[0][1]: (AllianceTableParser, "alliance"),
    DEFAULT_SOURCES[9][1]: (BrasconAvulsoParser, "brascon"),
    DEFAULT_SOURCES[13][1]: (HolandaAvulsoParser, "holanda"),
}


def parser_for_source(source_folder_id):
    if not source_folder_id or source_folder_id == DEFAULT_SOURCES[1][1]:
        return MGATableParser, "mga"
    if source_folder_id in SOURCE_PARSERS:
        return SOURCE_PARSERS[source_folder_id]
    for (_, folder_id), profile in zip(DEFAULT_SOURCES, PROFILES):
        if folder_id == source_folder_id:
            return GenericTableParser, f"source-{profile['code']}"
    raise ExtractionError("Fonte do Drive desconhecida.")


def inspect_table(content, filename, context=None, allow_ocr=True, extractor=None, source_folder_id="", developer_profile=None):
    context = context or {}
    if set(context) - CONTEXT_FIELDS:
        raise ExtractionError("Contexto contém campos desconhecidos.")
    if any(not isinstance(value, str) or len(value) > 255 for value in context.values()):
        raise ExtractionError("Contexto deve conter textos de até 255 caracteres.")
    if context.get("natureza_area") not in (None, "total", "privativa"):
        raise ExtractionError("Natureza da área deve ser total ou privativa.")
    parser_class, developer = (type(get_parser(developer_profile)),developer_profile) if developer_profile is not None else parser_for_source(source_folder_id)
    if source_folder_id and parser_class is GenericTableParser:
        profile = next((profile for (_, folder_id), profile in zip(DEFAULT_SOURCES, PROFILES) if folder_id == source_folder_id),None)
        if profile:
            context = {"origem_comercial": profile["origin"], **context}
    pages = (extractor or DocumentExtractor()).extract(content, filename, allow_ocr=allow_ocr,
                                                       prefer_native=parser_class is not MGATableParser)
    return inspect_pages(pages, filename, context, source_folder_id, hashlib.sha256(content).hexdigest(), developer_profile=developer_profile)


def inspect_pages(pages, filename, context, source_folder_id, content_sha256, developer_profile=None):
    """Replay immutable extracted evidence through the current source parser."""
    parser_class, developer = (type(get_parser(developer_profile)),developer_profile) if developer_profile is not None else parser_for_source(source_folder_id)
    reference = reference_for(source_folder_id, filename, context)
    if developer_profile=='generico' and source_folder_id not in {folder for _,folder in DEFAULT_SOURCES}:
        reference={**reference,'id':'external:'+hashlib.sha256((context.get('origem_comercial','')+'|'+context.get('empreendimento','')).encode()).hexdigest(),
            'source_code':'external','source_folder_id':source_folder_id,'layout':'generic','identity_pending':not bool(context.get('empreendimento'))}
    parse_context = {**context, "empreendimento": reference["canonical_name"],
                     "avulso": "avulsos" in normalize(filename, metadata=True)}
    units = parser_class().parse(pages, parse_context)
    units = apply_catalog(units, reference)
    if parser_class in (TFTableParser, BautenTableParser, HolandaHotelParser, UrbanPrimeParser, PiramideTableParser, SharedTableParser, MossTableParser, DRXTableParser):
        # Unrelated card catalogs must not inherit the address of a different item.
        if not (reference["source_code"] == "04" and reference["canonical_name"] in ("", "Terreno Praia Bela", "Pirâmide Intermares")) and "avulsos" not in normalize(reference["canonical_name"], metadata=True):
            units = complement_units(units, pages)
    for unit in units:
        for resolution in unit.raw.get('resolucoes_localidade', []):
            resolution.update(source_sha256=content_sha256, reference=reference['id'])
        unit.fields, mapping_warnings, decisions = map_values(unit.fields, area_kind=context.get('natureza_area'))
        unit.warnings = sorted(set(unit.warnings + mapping_warnings))
        if decisions:
            unit.raw['direcionamento_campos'] = decisions
        unit.raw["reference_id"] = reference["id"]
        unit.raw.setdefault("layout_parser", parser_class.version)
    return {"parser_version": parser_class.version, "developer_profile": developer, 'location_policy_version':'document-locality-2',
            "reference": reference,
            "content_sha256": content_sha256,
            "filename": filename, "context": context, "pages": [asdict(page) for page in pages],
            "units": [unit.as_dict() for unit in units], "warnings": [] if units else ["LAYOUT_NAO_RECONHECIDO_OU_SEM_UNIDADES"]}


@transaction.atomic
def stage_table(result, source_folder_id="", drive_file_id=""):
    identity = hashlib.sha256(json.dumps([result["content_sha256"], result["parser_version"], result["context"], result.get('location_policy_version','legacy'), result.get('submission_digest')], sort_keys=True).encode()).hexdigest()
    document, created = TableImport.objects.get_or_create(identity=identity, defaults={
        "content_sha256": result["content_sha256"], "filename": result["filename"][:255], "source_folder_id": source_folder_id,
        "drive_file_id": drive_file_id, "developer_profile": result.get("developer_profile", "mga"),
        "parser_version": result["parser_version"], "context": result["context"],
        "extraction": {'location_policy_version':result.get('location_policy_version','legacy'), "reference": result.get('reference') or reference_for(source_folder_id, result["filename"], result["context"]),
                       "pages": [{key: page[key] for key in ("number", "method", "text", "width", "height")} for page in result["pages"]], "warnings": result["warnings"]},
    })
    if created:
        TableUnit.objects.bulk_create([TableUnit(document=document, index=index, fields=unit["fields"], warnings=unit["warnings"],
            evidence={key: value for key, value in unit.items() if key != "fields"}) for index, unit in enumerate(result["units"], start=1)])
    origin = {"filename": result["filename"], "source_folder_id": source_folder_id, "drive_file_id": drive_file_id}
    document = TableImport.objects.select_for_update().get(pk=document.pk)
    origins = document.extraction.get("origins", [])
    if origin not in origins:
        document.extraction = {**document.extraction, "origins": [*origins, origin]}
        document.save(update_fields=["extraction"])
    return document, created


def property_payload(unit):
    mapped, _, _ = map_values(unit.fields, area_kind=getattr(unit.document, 'context', {}).get('natureza_area'))
    data = {key: value for key, value in mapped.items() if key in EDITABLE_FIELDS | {"origem_comercial"}}
    if not data.get("valor"):
        data["valor"] = None
    name, number = data.get("empreendimento", ""), data.get("unidade", "")
    data["titulo"] = f"{name} — unidade {number}"[:180]
    data["descricao"] = data.get("descricao") or f"{name}, unidade {number}. Dados extraídos da tabela comercial; cadastro em revisão."
    data["status"] = "rascunho"
    data, _ = CommercialDefaults.apply(data, avulso="avulsos" in normalize(unit.document.filename, metadata=True))
    if not data.get("finalidade") and data["valor"] is None:
        data["finalidade"] = "venda"
    from apps.locations.addressing import AddressNormalizer
    data.update(AddressNormalizer.parse(data))
    return data


def validation_issues(unit):
    serializer = AdminPropertySerializer(data=property_payload(unit), context=draft_context(unit))
    serializer.is_valid()
    errors = dict(serializer.errors)
    _, mapping_warnings, _ = map_values(unit.fields, area_kind=getattr(unit.document, 'context', {}).get('natureza_area'))
    for warning in mapping_warnings:
        errors[warning.split(':', 1)[-1]] = ['Valor ou natureza conflitante na origem; confira a evidência.']
    for key in ("empreendimento", "unidade"):
        if not unit.fields.get(key):
            errors[key] = ["Campo obrigatório para identificar a unidade."]
    if unit.fields.get("valor") not in (None, ""):
        try:
            value = Decimal(str(unit.fields["valor"]))
            valid_value = value.is_finite() and value > 0
        except (InvalidOperation, ValueError, TypeError):
            valid_value = False
        if not valid_value:
            errors["valor"] = ["Se informado, o preço total deve ser positivo."]
    return errors


def draft_context(unit):
    return {"robot_draft": "avulsos" not in normalize(unit.document.filename, metadata=True)}


@transaction.atomic
def review_unit(unit_id, changes, approve=False):
    if set(changes) - EDITABLE_FIELDS:
        raise ValidationError("Campos de revisão não permitidos.")
    unit = TableUnit.objects.select_for_update().get(pk=unit_id)
    if unit.imported_property_id and approve and not changes:
        if unit.imported_property.status != "rascunho":
            raise ValidationError("Somente rascunhos importados podem receber revisão da tabela.")
        if validation_issues(unit):
            raise ValidationError(validation_issues(unit))
        unit.reviewed = True
        unit.evidence = {**unit.evidence, "reviews": [*unit.evidence.get("reviews", []),
                         {"before": unit.fields, "changes": {}, "approved": True, "at": timezone.now().isoformat()}]}
        unit.save(update_fields=["reviewed", "evidence"])
        return unit
    if unit.imported_property_id:
        raise ValidationError("Unidade já importada. Revise o imóvel pelo cadastro administrativo.")
    before = dict(unit.fields)
    unit.fields = {**unit.fields, **changes}
    if approve and validation_issues(unit):
        raise ValidationError(validation_issues(unit))
    unit.reviewed = approve
    unit.evidence = {**unit.evidence, "reviews": [*unit.evidence.get("reviews", []),
                     {"before": before, "changes": changes, "approved": approve, "at": timezone.now().isoformat()}]}
    unit.save(update_fields=["fields", "reviewed", "evidence"])
    return unit


def commercial_unit_key(fields):
    supplier = fields.get("origem_comercial") or fields.get("construtora") or ""
    identity = [supplier] + [fields.get(field, "") or "" for field in
                            ("empreendimento", "cidade", "tipo", "finalidade", "torre", "unidade")]
    if fields.get('uf') and fields['uf'].upper() != 'PB':
        identity.append(fields['uf'].upper())
    return hashlib.sha256("|".join(normalize(value) for value in identity).encode()).hexdigest()


@transaction.atomic
def commit_unit(unit_id, with_images=True):
    unit = TableUnit.objects.select_for_update().select_related("document").get(pk=unit_id)
    if unit.imported_property_id:
        schedule_location(unit.pk)
        if with_images:
            schedule_images(unit.pk)
        return unit.imported_property, False
    errors = validation_issues(unit)
    if errors:
        raise ValidationError(errors)
    # Warnings remain on the draft; publication requires their review.
    # Sem condomínio/cidade/tipo/torre/unidade completos não há identidade segura.
    fields = property_payload(unit)
    key = commercial_unit_key(fields)
    previous = ImportedUnitIdentity.objects.filter(key=key).first()
    if previous:
        # Versões posteriores ficam para revisão; nunca sobrescrever preço ou
        # disponibilidade de um imóvel já existente por uma tabela mais antiga.
        unit.imported_property = previous.property
        unit.imported_at = timezone.now()
        unit.evidence = {**unit.evidence, "import_decision": {"created": False,
                         "existing_price": str(previous.property.valor) if previous.property.valor is not None else None,
                         "table_price": str(fields["valor"]) if fields["valor"] is not None else None,
                         "existing_data_changed": False}}
        unit.save(update_fields=["imported_property", "imported_at", "evidence"])
        schedule_location(unit.pk)
        if with_images:
            schedule_images(unit.pk)
        return previous.property, False
    serializer = AdminPropertySerializer(data=property_payload(unit), context=draft_context(unit))
    serializer.is_valid(raise_exception=True)
    created = True
    try:
        with transaction.atomic():
            avulso = "avulsos" in normalize(unit.document.filename, metadata=True)
            property = serializer.save(status="rascunho", agrupar_publicacao=not avulso)
            ImportedUnitIdentity.objects.create(key=key, property=property)
    except IntegrityError:
        previous = ImportedUnitIdentity.objects.filter(key=key).first()
        if previous is None:
            raise ValidationError("Conflito de importação concorrente; repita a operação.") from None
        property, created = previous.property, False
    unit.imported_property = property
    unit.imported_at = timezone.now()
    unit.save(update_fields=["imported_property", "imported_at"])
    schedule_location(unit.pk)
    if with_images:
        schedule_images(unit.pk)
    return property, created


def schedule_images(unit_id):
    from apps.robot.gallery import attach_after_commit

    transaction.on_commit(lambda: attach_after_commit(unit_id))


def schedule_location(unit_id):
    transaction.on_commit(lambda: resolve_location(unit_id))


def resolve_location(unit_id):
    from apps.locations.resolution import AddressResolver

    unit = TableUnit.objects.select_related("imported_property").get(pk=unit_id)
    if not unit.imported_property_id:
        return
    try:
        result = AddressResolver().apply(unit.imported_property)
    except Exception as exc:
        result = {"warnings": ["LOCALIZACAO_PENDENTE"], "error": type(exc).__name__}
    with transaction.atomic():
        unit = TableUnit.objects.select_for_update().get(pk=unit_id)
        unit.evidence = {**unit.evidence, "location_resolution": result}
        unit.save(update_fields=["evidence"])
