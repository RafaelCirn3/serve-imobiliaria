"""Scan Drive and extract locally; send reviewed candidates through the admin API."""

import json
import os
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from time import sleep
from django.utils import timezone
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from googleapiclient.http import MediaIoBaseDownload
from googleapiclient.errors import HttpError
import httpx

from apps.robot.drive import drive_service, scan_source
from apps.robot.extraction.document import DocumentExtractor, ExtractionError, MAX_BYTES, MAX_PDF_BYTES
from apps.robot.extraction.service import inspect_table
from apps.robot.profile_defaults import COMPANIES, PROFILES
from apps.robot.sources import DEFAULT_SOURCES
from apps.robot.local_api import RobotApiClient, RobotApiError
from apps.robot.extraction.reporting import audit_result, possible_duplicates, reference_catalog
from apps.robot.extraction.coverage import source_progress, work_queue


BLOCKING_WARNINGS = {"UNIDADE_NAO_DISPONIVEL", "UNIDADE_DUPLICADA_NO_DOCUMENTO",
                     "LAYOUT_REQUER_HOMOLOGACAO", "PRECO_ESCALA_NAO_CONFIRMADA", "PRECO_TOTAL_PENDENTE",
                     "PRECO_TOTAL_INVALIDO", "ASSOCIACAO_ESPACIAL_AMBIGUA", "AREA_COMPOSTA_REQUER_CONFERENCIA",
                     "NATUREZA_AREA_PENDENTE", "VAGA_ROTATIVA_OU_NAO_NUMERICA",
                     "VIGENCIA_EXPIRADA",
                     "VIGENCIA_NAO_CONFIRMADA", "PERMUTA_REQUER_CONFERENCIA",
                     "PLANTA_DIVERGENTE",
                     "CONDICAO_FINANCIAMENTO_REQUER_CONFERENCIA", "OFERTA_CONJUNTA_REQUER_CONFERENCIA",
                     "DRX_REQUER_CONFERENCIA", "DISPONIBILIDADE_PENDENTE", "PROMOCAO_REQUER_CONFERENCIA",
                     "OCR_REQUER_CONFERENCIA", "FORA_DA_AREA_ATENDIDA", "TIPO_NAO_SUPORTADO",
                     "IDENTIDADE_UNIDADE_PENDENTE", "PARSER_GENERICO_REQUER_REVISAO"}


class Command(BaseCommand):
    help = "Extrai tabelas de todas as fontes no computador local e envia candidatos via API administrativa."

    def add_arguments(self, parser):
        parser.add_argument("--source", action="append", default=[], help="Código do perfil ou ID da pasta; repetível")
        parser.add_argument("--max-tabelas", type=int, default=0, help="Limita a inspeção para diagnóstico")
        parser.add_argument("--aplicar", action="store_true", help="Envia resultados para a API de produção")
        parser.add_argument("--importar-rascunhos", action="store_true", help="Importa somente unidades válidas de parsers específicos")
        parser.add_argument("--api-url", default=os.environ.get("SERVE_API_URL", ""))
        parser.add_argument("--auth-file", type=Path, default=settings.BASE_DIR / "reports" / "fontes" / "api-auth.json")
        parser.add_argument("--output", type=Path, default=settings.BASE_DIR / "reports" / "fontes" / "extracao.json")
        parser.add_argument("--cache-dir", type=Path, default=settings.BASE_DIR / "reports" / "fontes" / "input")

    def handle(self, *args, **options):
        if options["importar_rascunhos"] and not options["aplicar"]:
            raise CommandError("--importar-rascunhos exige --aplicar.")
        if options["max_tabelas"] < 0:
            raise CommandError("--max-tabelas não pode ser negativo.")
        selected = [(source, profile) for source, profile in zip(DEFAULT_SOURCES, PROFILES)
                    if not options["source"] or profile["code"] in options["source"] or source[1] in options["source"]]
        if not selected or options["source"] and len(selected) != len(set(options["source"])):
            raise CommandError("Fonte desconhecida. Use o código do perfil ou ID da pasta.")
        client = None
        if options["aplicar"]:
            try:
                client = RobotApiClient(options["api_url"], token=os.environ.get("SERVE_API_TOKEN", ""),
                                        auth_file=options["auth_file"])
            except (RobotApiError, OSError, ValueError) as exc:
                raise CommandError(str(exc)) from None
        service = drive_service()
        company_names = {company.key: company.name for company in COMPANIES}
        report = {"sources": [], "documents": [], "errors": [], "mapped": 0, "staged": 0,
                  "imported": 0, "pending": 0, "mode": "apply" if client else "preview",
                  "started_at": timezone.now().isoformat(), "status": "running"}
        self.write_report(options["output"], report)
        processed = 0
        results = []
        extractor = DocumentExtractor(cache_dir=options["cache_dir"] / "pages", progress=self.stdout.write)
        try:
            for (source_name, source_id), profile in selected:
                source = SimpleNamespace(pk=None, nome=source_name, pasta_id=source_id, perfil={})
                source_report = {"code": profile["code"], "folder_id": source_id, "status": "scanning"}
                report["sources"].append(source_report)
                self.write_report(options["output"], report)
                self.stdout.write(f"Fonte {profile['code']}: {profile['origin']} — https://drive.google.com/drive/folders/{source_id}")
                try:
                    folders, files = scan_source(service, source)
                except Exception as exc:
                    source_report.update(status="failed", error=type(exc).__name__)
                    report["errors"].append({"source": profile["code"], "error": type(exc).__name__})
                    self.write_report(options["output"], report)
                    continue
                tables = [item for item in files if item.get("classification", {}).get("categoria") == "tabela_precos"
                          and not item["classification"].get("excluido")]
                source_report.update(files=len(files), tables=len(tables), status="extracting")
                self.write_report(options["output"], report)
                for item in tables:
                    if options["max_tabelas"] and processed >= options["max_tabelas"]:
                        break
                    processed += 1
                    row = {"source": profile["code"], "file_id": item["id"], "filename": item["name"],
                           "project": item.get("project_identity", {}).get("name", ""),
                           "mime_type": item["mime_type"], "size": item.get("size")}
                    report["documents"].append(row)
                    self.stdout.write(f"  Tabela {processed}: {item['name']}")
                    try:
                        content = self.download(service, item, options["cache_dir"])
                        identity = item.get("project_identity", {})
                        context = {"origem_comercial": profile["origin"]}
                        if identity.get("name"):
                            context["empreendimento"] = identity["name"]
                        developers = identity.get("developers", [])
                        if len(developers) == 1 and not identity.get("developer_confidence", {}).get("revisao", True):
                            context["construtora"] = company_names.get(developers[0], developers[0])
                        filename = item["name"]
                        if item["mime_type"] in ("application/vnd.google-apps.spreadsheet",
                                                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") and not Path(filename).suffix:
                            filename += ".xlsx"
                        result = inspect_table(content, filename, context, source_folder_id=source_id, extractor=extractor)
                        row.update(parser=result["parser_version"], units=len(result["units"]),
                                   warnings=result["warnings"], drive_url=item["url"])
                        evidence_path = options["output"].parent / (options["output"].stem + "-documents") / f"{item['id']}.json"
                        self.write_report(evidence_path, result)
                        row["evidence_file"] = str(evidence_path)
                        row.update(self.audit_result(result))
                        results.append((profile["code"], item["id"], {key: result[key] for key in
                            ("reference", "filename", "content_sha256", "parser_version", "units", "warnings")}))
                        report["mapped"] += len(result["units"])
                        if client and result["units"]:
                            self.send(client, source_id, item, result, row, report, options["importar_rascunhos"])
                        elif not result["units"]:
                            report["pending"] += 1
                    except Exception as exc:
                        row["error"] = type(exc).__name__
                        report["errors"].append({"source": profile["code"], "file_id": item["id"], "error": type(exc).__name__})
                    self.write_report(options["output"], report)
                documents = [row for row in report["documents"] if row["source"] == profile["code"]]
                source_report.update(
                    processed=len(documents), units=sum(row.get("units", 0) for row in documents),
                    pending_units=sum(row.get("pending_units", 0) for row in documents),
                    failed_documents=sum("error" in row for row in documents),
                    zero_unit_documents=sum(row.get("zero_units", False) for row in documents),
                    status="partial" if len(documents) < len(tables) or any("error" in row for row in documents) else "complete",
                )
                source_report["progress"] = source_progress(source_report, documents)
                if options["max_tabelas"] and processed >= options["max_tabelas"]:
                    break
        finally:
            if client: client.close()
        report["status"] = "partial" if report["errors"] or len(report["sources"]) < len(selected) or any(source["status"] != "complete" for source in report["sources"]) else "complete"
        report["finished_at"] = timezone.now().isoformat()
        report["references"] = reference_catalog(results)
        report["possible_duplicates"] = possible_duplicates(results)
        report["work_queue"] = work_queue(report["sources"])
        self.write_report(options["output"], report)
        self.stdout.write(f"{report['mapped']} unidades mapeadas; {report['staged']} documentos enviados; "
                          f"{report['imported']} rascunhos importados; {len(report['errors'])} falhas. Relatório: {options['output']}")

    audit_result = staticmethod(audit_result)

    @staticmethod
    def download(service, item, cache_dir):
        mime = item["mime_type"]
        extensions = {"application/pdf": ".pdf",
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
                      "application/vnd.google-apps.spreadsheet": ".xlsx",
                      "text/csv": ".csv", "application/csv": ".csv"}
        if mime not in extensions:
            raise ExtractionError("Formato de tabela ainda não suportado nesta fonte.")
        byte_limit = MAX_PDF_BYTES if mime == "application/pdf" else MAX_BYTES
        if item.get("size") and item["size"] > byte_limit:
            raise ExtractionError("Tabela acima do limite de bytes do formato.")
        cache_dir.mkdir(parents=True, exist_ok=True)
        version = item.get("md5_checksum") or item.get("modified_time", "").replace(":", "-") or "sem-versao"
        path = cache_dir / f"{item['id']}-{version}{extensions[mime]}"
        if path.exists() and 0 < path.stat().st_size <= byte_limit:
            return path.read_bytes()
        stream = BytesIO()
        request = (service.files().export_media(fileId=item["id"],
                   mimeType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                   if mime == "application/vnd.google-apps.spreadsheet" else
                   service.files().get_media(fileId=item["id"], supportsAllDrives=True))
        downloader = MediaIoBaseDownload(stream, request, chunksize=1024 * 1024)
        done = False
        try:
            while not done:
                _, done = downloader.next_chunk(num_retries=2)
                if stream.tell() > byte_limit: raise ExtractionError("Tabela acima do limite de bytes do formato.")
            content = stream.getvalue()
        except HttpError as exc:
            if exc.resp.status != 403:
                raise
            # A chave pública permite listar algumas pastas, mas o Drive pode
            # negar files.get(alt=media). O link público não usa a chave.
            public_url = (f"https://docs.google.com/spreadsheets/d/{item['id']}/export?format=xlsx"
                          if mime == "application/vnd.google-apps.spreadsheet" else
                          f"https://drive.google.com/uc?export=download&id={item['id']}")
            chunks = []
            size = 0
            with httpx.stream("GET", public_url, follow_redirects=True, timeout=45) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > byte_limit: raise ExtractionError("Tabela acima do limite de bytes do formato.")
                    chunks.append(chunk)
            content = b"".join(chunks)
        if mime == "application/pdf" and not content.startswith(b"%PDF-"):
            raise ExtractionError("Download público não retornou um PDF válido.")
        if mime in ("application/vnd.google-apps.spreadsheet",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") and not content.startswith(b"PK"):
            raise ExtractionError("Download público não retornou uma planilha válida.")
        path.write_bytes(content)
        return content

    @staticmethod
    def send(client, source_id, item, result, row, report, import_drafts):
        payload_result = {**result, "pages": [{key: page[key] for key in
                          ("number", "method", "text", "width", "height")} for page in result["pages"]]}
        response = client.post("/api/admin/robot/extracoes/resultado-local/",
                               json={"source_folder_id": source_id, "drive_file_id": item["id"], "result": payload_result})
        if response.status_code not in (200, 201):
            raise ValueError(f"API de produção retornou HTTP {response.status_code} ao receber a extração.")
        document = response.json()
        row["document_id"] = document["id"]
        report["staged"] += 1
        if not import_drafts: return
        for unit in document["units"]:
            warnings = set(unit["warnings"])
            if unit["validation_issues"] or any(w in BLOCKING_WARNINGS or w.startswith(("CAMPO_PENDENTE:", "COMPLEMENTO_CONFLITANTE:", "VALOR_DESTINO_INVALIDO:")) for w in warnings):
                report["pending"] += 1
                continue
            imported = client.post(f"/api/admin/robot/unidades/{unit['id']}/importar/")
            if imported.status_code not in (200, 201):
                report["pending"] += 1
                continue
            if imported.json().get("criado"):
                report["imported"] += 1

    @staticmethod
    def write_report(path, report):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(6):
            try:
                temporary.replace(path)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                sleep(0.1 * (attempt + 1))
