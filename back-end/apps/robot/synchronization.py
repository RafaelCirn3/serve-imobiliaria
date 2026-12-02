"""MGA end-to-end sync, shared by the application command and integrations."""

from collections import Counter
from dataclasses import asdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .drive import drive_service, scan_source
from .extraction.document import DocumentExtractor, ExtractionError, MAX_BYTES
from .extraction.service import inspect_table, stage_table, commit_unit, validation_issues, commercial_unit_key
from .gallery import index_inventories, attach_images
from .models import DriveSource, TableImport, TableUnit
from .profile_defaults import COMPANIES
from .profiles import normalize
from .sources import DEFAULT_SOURCES
from .project_context import canonical_project, verified_context


class MGASynchronizer:
    def __init__(self, progress=None):
        self.progress = progress or (lambda message: None)
        self.service = None

    def inventory(self, checkpoint):
        self.service = drive_service()
        snapshot = {"started_at": timezone.now().isoformat(), "inventories": [], "errors": []}
        sources = [s for s in DriveSource.objects.filter(ativa=True) if "mga" in s.perfil.get("related_companies", [])]
        sources.sort(key=lambda s: s.pasta_id != DEFAULT_SOURCES[1][1])
        for source in sources:
            self.progress(f"Consultando fonte: {source.nome}")
            try:
                folders, files = scan_source(self.service, source, progress=self.progress)
                snapshot["inventories"].append({"source": {key:getattr(source,key) for key in ("pk","nome","pasta_id","perfil")},
                                                "folders":folders,"files":files})
                source.ultima_consulta_em = timezone.now()
                source.save(update_fields=["ultima_consulta_em"])
            except Exception as exc:
                snapshot["errors"].append({"source":source.pasta_id,"error":type(exc).__name__})
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2),encoding="utf-8")
        return snapshot

    def content(self, file):
        path = settings.BASE_DIR / f"reports/mga/input/{file['id']}.pdf"
        expected = file.get("md5_checksum")
        if path.exists() and expected and hashlib.md5(path.read_bytes()).hexdigest() == expected:
            return path.read_bytes()
        if (file.get("size") or 0) > MAX_BYTES:
            raise ExtractionError("Tabela excede 15 MB.")
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaIoBaseDownload
        self.service = self.service or drive_service()
        buffer = BytesIO()
        downloader = MediaIoBaseDownload(buffer,self.service.files().get_media(fileId=file["id"],supportsAllDrives=True),chunksize=1024*1024)
        done = False
        try:
            while not done:
                _, done = downloader.next_chunk(num_retries=2)
                if buffer.tell() > MAX_BYTES:
                    raise ExtractionError("Tabela excede 15 MB.")
            content = buffer.getvalue()
        except HttpError:
            # Public source files can still be downloaded when the API media
            # endpoint temporarily rejects automated requests.
            if not expected:
                raise
            url = "https://drive.google.com/uc?" + urlencode({"export": "download", "id": file["id"]})
            with urlopen(url, timeout=30) as response:
                content = response.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES or not content.startswith(b"%PDF"):
                raise ExtractionError("Download público não retornou um PDF válido.")
        if expected and hashlib.md5(content).hexdigest() != expected:
            raise ExtractionError("Tabela mudou durante o download; tente novamente.")
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content)
        return content

    def refresh(self, result, source_id, file_id):
        document = TableImport.objects.filter(drive_file_id=file_id, content_sha256=result["content_sha256"]).order_by("created_at").first()
        if document and result["context"].get("origem_comercial"):
            supplier = normalize(result["context"]["origem_comercial"])
            prior_supplier = normalize(document.context.get("origem_comercial") or
                                       (document.units.first().fields.get("origem_comercial", "") if document.units.exists() else ""))
            if supplier != prior_supplier:
                document = None
        if not document:
            return stage_table(result,source_folder_id=source_id,drive_file_id=file_id)[0]
        def key(fields):
            return (normalize(canonical_project(fields.get("empreendimento",""))),
                    normalize(fields.get("torre","")),normalize(fields.get("unidade","")))
        fresh = {}
        for row in result["units"]:
            fresh.setdefault(key(row["fields"]),[]).append(row)
        with transaction.atomic():
            for unit in document.units.select_for_update():
                matches = fresh.get(key(unit.fields),[])
                if unit.reviewed or len(matches) != 1:
                    continue
                row = matches[0]
                if unit.fields == row["fields"] and unit.warnings == row["warnings"]:
                    continue
                previous = unit.fields
                from .extraction.service import property_payload, EDITABLE_FIELDS
                previous_payload = property_payload(unit)
                unit.fields,unit.warnings = row["fields"],row["warnings"]
                unit.evidence = {**unit.evidence,**{k:v for k,v in row.items() if k!="fields"},
                    "sync_history":[*unit.evidence.get("sync_history",[]),{"at":timezone.now().isoformat(),"parser":result["parser_version"],"before":previous}]}
                unit.save(update_fields=["fields","warnings","evidence"])
                if unit.imported_property_id:
                    from .models import ImportedUnitIdentity
                    property=unit.imported_property
                    payload=property_payload(unit)
                    for field in EDITABLE_FIELDS - {"valor"}:
                        value=payload.get(field)
                        current=getattr(property,field)
                        if value is not None and value!="" and (current in (None,"") or str(current)==str(previous_payload.get(field))):
                            setattr(property,field,value)
                    property.save()
                    stable= commercial_unit_key({field: getattr(property, field) for field in ("origem_comercial","construtora","empreendimento","cidade","tipo","finalidade","torre","unidade")})
                    ImportedUnitIdentity.objects.filter(property=property).update(key=stable)
            document.extraction = {**document.extraction,"last_sync":{"at":timezone.now().isoformat(),"parser":result["parser_version"],"context":result["context"]}}
            document.save(update_fields=["extraction"])
        return document

    @staticmethod
    @transaction.atomic
    def reconcile_offer(unit_id, modified_time):
        """Only newer, verified observations from the same file may change an offer."""
        from decimal import Decimal, InvalidOperation
        from django.utils.dateparse import parse_datetime
        from apps.properties.models import Property
        unit = TableUnit.objects.select_related("document").get(pk=unit_id)
        if not unit.imported_property_id or not unit.document.drive_file_id or not modified_time:
            return "sem_versao_verificavel"
        try:
            stamp = parse_datetime(modified_time)
        except (ValueError, TypeError):
            return "sem_versao_verificavel"
        if not stamp or timezone.is_naive(stamp):
            return "sem_versao_verificavel"
        prop = Property.objects.select_for_update().get(pk=unit.imported_property_id)
        unit = TableUnit.objects.select_for_update().select_related("document").get(pk=unit_id)
        unsafe = {"OCR_REQUER_CONFERENCIA", "BAIXA_CONFIANCA_OCR", "PRECO_SUSPEITO",
                  "UNIDADE_DUPLICADA_NO_DOCUMENTO", "CONFLITO_FINALIDADE", "CONFLITO_TIPOLOGIA"}
        if unit.reviewed or unsafe.intersection(unit.warnings):
            return "revisao_necessaria"
        unavailable = "UNIDADE_NAO_DISPONIVEL" in unit.warnings
        try:
            price = Decimal(str(unit.fields.get("valor")))
            if not price.is_finite() or price <= 0:
                price = None
        except (InvalidOperation, ValueError, TypeError):
            price = None
        if not unavailable and (price is None or validation_issues(unit)):
            return "dados_insuficientes"
        observations = []
        for prior in prop.table_origins.select_related("document"):
            observation = prior.evidence.get("commercial_observation")
            if observation:
                when = parse_datetime(observation["modified_time"])
                if when and timezone.is_aware(when):
                    observations.append((when, prior.document.drive_file_id, observation))
        latest = max(observations, key=lambda item: item[0]) if observations else None
        if latest and stamp <= latest[0]:
            return "versao_repetida_ou_antiga"
        decision = "referencia_registrada"
        if latest and latest[1] == unit.document.drive_file_id:
            prior = latest[2]
            previous_price = Decimal(prior["price"]) if prior.get("price") else None
            if prop.status not in (Property.Status.PUBLICADO, Property.Status.RASCUNHO):
                return "status_manual_preservado"
            elif prop.valor != previous_price:
                return "preco_manual_preservado"
            elif unavailable:
                if prop.status == Property.Status.PUBLICADO:
                    prop.status = Property.Status.INATIVO
                    prop.save(update_fields=["status", "atualizado_em"])
                    decision = "retirado_por_indisponibilidade"
                else:
                    decision = "indisponivel_em_revisao"
            elif prop.valor != price:
                prop.valor = price
                prop.save(update_fields=["valor", "atualizado_em"])
                decision = "preco_atualizado"
            else:
                decision = "sem_alteracao"
        elif latest:
            decision = "outra_tabela_requer_revisao"
            return decision
        unit.evidence = {**unit.evidence, "commercial_observation": {
            "modified_time": modified_time, "price": str(price) if price is not None else None,
            "unavailable": unavailable, "decision": decision},
            "commercial_history": [*unit.evidence.get("commercial_history", []),
                                   {"at": timezone.now().isoformat(), "decision": decision}]}
        unit.save(update_fields=["evidence"])
        return decision

    def run(self, snapshot, output, *, apply=False):
        inventories = [(SimpleNamespace(**row["source"]),row["folders"],row["files"]) for row in snapshot["inventories"]]
        report={"started_at":timezone.now().isoformat(),"applied":apply,"source_errors":snapshot.get("errors",[]),
                "documents":[],"duplicates":[],"units":[],"errors":[],"created":0,"existing":0,"pending":0,
                "published":0,"publication_pending":0}
        if apply:
            report["indexed_images"] = index_inventories(inventories)
        items=[]
        for source,folders,files in inventories:
            for file in files:
                classification,identity=file.get("classification",{}),file.get("project_identity",{})
                if classification.get("categoria")=="tabela_precos" and not classification.get("excluido") and (source.pasta_id==DEFAULT_SOURCES[1][1] or "mga" in identity.get("companies",[])):
                    items.append((source,file))
        extractor=DocumentExtractor(settings.BASE_DIR/"reports/mga/cache",self.progress)
        seen={}
        project_facts={}
        names={company.key:company.name for company in COMPANIES}
        for index,(source,file) in enumerate(items,1):
            self.progress(f"Tabela {index}/{len(items)}: {file['name']}")
            try:
                content=self.content(file)
                identity=file.get("project_identity",{})
                project=canonical_project(identity.get("name",""))
                supplier = "Grupo Pirâmide" if source.perfil.get("origin") == "Grupo Pirâmide" else "MGA Construções"
                fingerprint=(hashlib.sha256(content).hexdigest(),normalize(project),normalize(supplier))
                if fingerprint in seen:
                    report["duplicates"].append({"file_id":file["id"],"same_as":seen[fingerprint]})
                    continue
                seen[fingerprint]=file["id"]
                context={"empreendimento":project} if project else {}
                context.update(verified_context(project))
                context["origem_comercial"] = supplier
                shared=project_facts.get((normalize(project), normalize(supplier)),{})
                for key,value in shared.get("fields",{}).items():
                    context.setdefault(key,value)
                if identity.get("companies"):
                    context["construtora"]=" / ".join(names[k] for k in identity["companies"] if k in names)
                # Resolve known neighborhoods without making city guesses for unknown projects.
                if normalize(project)=="elevare":
                    context.update(cidade="João Pessoa",natureza_area="total")
                result=inspect_table(content,file["name"],context,extractor=extractor)
                if shared:
                    for row in result["units"]:
                        row["raw"]["project_context_source"]=shared["file_id"]
                if project:
                    facts={}
                    for key in ("endereco","previsao_entrega","registro_incorporacao"):
                        values={row["fields"].get(key) for row in result["units"] if row["fields"].get(key)}
                        if len(values)==1 and key=="endereco":
                            facts[key]=values.pop()
                    if facts:
                        project_facts[(normalize(project), normalize(supplier))]={"fields":facts,"file_id":file["id"]}
                report["documents"].append({"file_id":file["id"],"source_id":source.pasta_id,"filename":file["name"],"units":len(result["units"]),"project":project})
                if apply:
                    document=self.refresh(result,source.pasta_id,file["id"])
                    for unit in document.units.order_by("index"):
                        row={"candidate_id":unit.pk,"project":unit.fields.get("empreendimento"),"unit":unit.fields.get("unidade")}
                        try:
                            property,created=commit_unit(unit.pk,with_images=False)
                            report["created" if created else "existing"]+=1
                            row["commercial_sync"] = self.reconcile_offer(unit.pk, file.get("modified_time"))
                            property.refresh_from_db()
                            row.update(property_id=property.pk,status=property.status)
                            row["gallery"]=attach_images(unit.pk,progress=self.progress)
                            from .publication import MGAPublicationPolicy
                            row["publication"] = MGAPublicationPolicy().apply(property.pk)
                            row["status"] = row["publication"]["status"]
                            if row["publication"].get("published"):
                                report["published"] += 1
                            elif row["status"] == "rascunho":
                                report["publication_pending"] += 1
                        except ValidationError as exc:
                            report["pending"]+=1
                            row["issues"]=exc.detail
                        except Exception as exc:
                            row["gallery_error"]=type(exc).__name__
                            report["errors"].append({"candidate_id":unit.pk,"error":type(exc).__name__})
                        report["units"].append(row)
                        self.checkpoint(output,report)
                        self.progress(f"Unidade {unit.pk}: {row.get('status','pendente')}, galeria {row.get('gallery',{}).get('total',0)} fotos")
            except Exception as exc:
                report["errors"].append({"file_id":file["id"],"error":type(exc).__name__})
                self.progress(f"Falha nesta tabela: {type(exc).__name__}")
            self.checkpoint(output,report)
        report["finished_at"]=timezone.now().isoformat()
        self.checkpoint(output,report)
        return report

    @staticmethod
    def checkpoint(output,report):
        output.parent.mkdir(parents=True,exist_ok=True)
        temporary=output.with_suffix(output.suffix+".tmp")
        temporary.write_text(json.dumps(report,ensure_ascii=False,indent=2,default=str),encoding="utf-8")
        for attempt in range(6):
            try:
                temporary.replace(output)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                sleep(0.1 * (attempt + 1))
