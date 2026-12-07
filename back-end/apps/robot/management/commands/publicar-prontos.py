"""Preview first; publish only current, matched drafts with reviewed remote media."""

import hashlib
import importlib
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse, urljoin

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.robot.drive import drive_service, scan_source, DriveAccessError
from apps.robot.extraction.coverage import document_progress
from apps.robot.local_api import RobotApiClient, RobotApiError
from apps.robot.publication_readiness import evaluate, identity, public_copy
from apps.properties.privacy import COMMERCIAL_NAMES, public_text


class Command(BaseCommand):
    help = "Confere rascunhos atuais contra a fonte e publica somente os elegíveis; padrão é prévia."

    def add_arguments(self, parser):
        parser.add_argument("--input-report", required=True, type=Path)
        parser.add_argument("--source", default="05")
        parser.add_argument("--snapshot-admin", type=Path, help="Referência histórica, somente para prévia")
        parser.add_argument("--media-review", type=Path, help="Objeto por ID da foto: approved, url e sha256 dos bytes vistoriados")
        parser.add_argument("--api-url", default=os.environ.get("SERVE_API_URL", "https://servenegociosimobiliarios.com.br"))
        parser.add_argument("--auth-file", type=Path, default=settings.BASE_DIR / "reports/fontes/api-auth.json")
        parser.add_argument("--cache-dir", type=Path, default=settings.BASE_DIR / "reports/fontes/input")
        parser.add_argument("--output", type=Path, default=settings.BASE_DIR / "reports/fontes/publicacao-prontos.json")
        parser.add_argument("--aplicar", action="store_true")

    def handle(self, *args, **options):
        if options["aplicar"] and options["snapshot_admin"]:
            raise CommandError("Publicação exige leitura administrativa atual; snapshot serve apenas para prévia.")
        inputs = [options[key].resolve() for key in ("input_report", "snapshot_admin", "media_review") if options[key]]
        if options["output"].resolve() in inputs:
            raise CommandError("A saída não pode substituir os arquivos de conferência.")
        baseline = json.loads(options["input_report"].read_text(encoding="utf-8"))
        source = next((s for s in baseline["sources"] if s["code"] == options["source"]), None)
        if not source:
            raise CommandError("Fonte ausente do relatório.")
        writer = importlib.import_module("apps.robot.management.commands.extrair-fontes").Command.write_report
        resolve = importlib.import_module("apps.robot.management.commands.reprocessar-fontes").evidence_path
        media = json.loads(options["media_review"].read_text(encoding="utf-8")) if options["media_review"] else {}
        report = {"started_at": timezone.now().isoformat(), "mode": "apply" if options["aplicar"] else "preview",
                  "source": source["code"], "current_admin": False,
                  "items": [], "errors": [], "published": 0, "rolled_back": 0, "eligible": 0}
        writer(options["output"], report)
        client = None
        try:
            if options["snapshot_admin"]:
                snapshot = json.loads(options["snapshot_admin"].read_text(encoding="utf-8"))
                remote = snapshot.get("after", snapshot.get("results", [])) if isinstance(snapshot, dict) else snapshot
            else:
                client = RobotApiClient(options["api_url"], token=os.environ.get("SERVE_API_TOKEN", ""), auth_file=options["auth_file"])
                remote = self.read_admin(client, options["api_url"])
                report["current_admin"] = True
            service = drive_service()
            _, files = scan_source(service, SimpleNamespace(pk=None, nome=source["code"], pasta_id=source["folder_id"], perfil={}))
            tables = {f["id"]: f for f in files if f.get("classification", {}).get("categoria") == "tabela_precos"
                      and not f["classification"].get("excluido")}
            lookup = {}
            for row in remote:
                lookup.setdefault(identity(row), []).append(row)
            for document in (d for d in baseline["documents"] if d["source"] == source["code"] and d.get("evidence_file")):
                result = json.loads(resolve(document["evidence_file"], options["input_report"].resolve()).read_text(encoding="utf-8"))
                verified = self.verify_source(document, result, tables, options["cache_dir"])
                report.setdefault("source_checks", []).append({"file_id": document["file_id"], "verified": verified,
                    "checked_at": timezone.now().isoformat(), "content_sha256": result["content_sha256"],
                    "rule": "selected-source-file-and-checksum-and-independent-census"})
                for unit in result["units"]:
                    matches = lookup.get(identity(unit["fields"]), [])
                    record = matches[0] if len(matches) == 1 else None
                    if record and client:
                        response = client.get(f"/api/admin/imoveis/{record['id']}/")
                        if response.status_code != 200:
                            raise RobotApiError(f"API administrativa retornou HTTP {response.status_code}.")
                        record = response.json()
                    reviewed = self.verify_media(record, media, options["api_url"]) if record and media else {}
                    audit = evaluate(unit, record, source_verified=verified, media_review=reviewed, current_admin=bool(client))
                    item = {"unit": unit["fields"].get("unidade"), **audit, "published": False}
                    if len(matches) > 1:
                        item["issues"].append("DUPLICIDADE_ADMINISTRATIVA")
                        item["eligible"] = False
                    report["items"].append(item)
                    report["eligible"] += bool(item["eligible"])
                    writer(options["output"], report)
                    if options["aplicar"] and item["eligible"]:
                        fresh = client.get(f"/api/admin/imoveis/{record['id']}/")
                        if fresh.status_code != 200 or fresh.json() != record:
                            item.update(eligible=False, issues=["CADASTRO_ALTERADO_DURANTE_CONFERENCIA"])
                            report["eligible"] -= 1
                            writer(options["output"], report)
                            continue
                        # Save the exact pre-change values before the first write.
                        item["before"] = {key: record.get(key) for key in ("id", "status", "titulo", "descricao", "atualizado_em")}
                        writer(options["output"], report)
                        patch = {"status": "publicado", **public_copy(unit["fields"])}
                        response = client.patch(f"/api/admin/imoveis/{record['id']}/", json=patch)
                        if response.status_code != 200:
                            raise RobotApiError(f"Publicação retornou HTTP {response.status_code}.")
                        if response.json().get("status") != "publicado":
                            raise RobotApiError("A API não confirmou o status publicado.")
                        try:
                            public_ok = self.verify_public(record["id"], options["api_url"], media)
                        except (httpx.HTTPError, ValueError):
                            public_ok = False
                        if not public_ok:
                            current = client.get(f"/api/admin/imoveis/{record['id']}/")
                            same_change = current.status_code == 200 and all(current.json().get(key) == value for key, value in patch.items())
                            rollback = client.patch(f"/api/admin/imoveis/{record['id']}/", json={"status": "rascunho"}) if same_change else None
                            item.update(rolled_back=rollback is not None and rollback.status_code == 200, issues=["VERIFICACAO_PUBLICA_FALHOU"])
                            report["rolled_back"] += bool(item["rolled_back"])
                            writer(options["output"], report)
                            raise RobotApiError("Publicação interrompida após falha de verificação pública.")
                        item["published"] = True
                        report["published"] += 1
                        writer(options["output"], report)
        except (RobotApiError, OSError, ValueError, httpx.HTTPError, DriveAccessError, RuntimeError) as exc:
            report["errors"].append({"type": type(exc).__name__})
            writer(options["output"], report)
            raise CommandError("Execução interrompida; consulte o relatório sem credenciais.") from None
        finally:
            if client:
                client.close()
            report["finished_at"] = timezone.now().isoformat()
            writer(options["output"], report)
        self.stdout.write(f"{report['eligible']} elegíveis; {report['published']} publicados. {options['output']}")

    @staticmethod
    def read_admin(client, base_url):
        rows, seen = [], set()
        path = "/api/admin/imoveis/?page_size=100"
        origin = urlparse(base_url)
        while path:
            absolute = urlparse(urljoin(base_url, path))
            if (absolute.scheme, absolute.netloc) != (origin.scheme, origin.netloc) or not absolute.path.startswith("/api/admin/imoveis/"):
                raise RobotApiError("Paginação fora da API configurada.")
            path = absolute.path + ("?" + absolute.query if absolute.query else "")
            if path in seen:
                raise RobotApiError("Paginação repetida.")
            seen.add(path)
            response = client.get(path)
            if response.status_code != 200:
                raise RobotApiError(f"Consulta administrativa retornou HTTP {response.status_code}.")
            data = response.json()
            rows.extend(data["results"])
            path = data.get("next")
        return rows

    @staticmethod
    def verify_source(document, result, tables, cache_dir):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", document["file_id"]):
            return False
        metadata = tables.get(document["file_id"])
        if not metadata or not document_progress(result)["verified"]:
            return False
        # Only independently censused, single-table sources are homologated here.
        # Mixed/historical versions remain blocked until their version policy exists.
        if (result.get("reference", {}).get("source_code") not in ("05", "03", "08", "12")
                or result['reference']['source_code'] != document.get('source') or len(tables) != 1):
            return False
        for path in cache_dir.glob(document["file_id"] + "-*.pdf"):
            content = path.read_bytes()
            if hashlib.sha256(content).hexdigest() == result["content_sha256"]:
                return hashlib.md5(content).hexdigest() == metadata.get("md5_checksum")
        return False

    @staticmethod
    def verify_media(record, review, base_url):
        approved = {}
        origin = urlparse(base_url)
        for photo in record.get("imagens", []):
            item = review.get(str(photo["id"]), {})
            url = urlparse(photo.get("imagem", ""))
            if item.get("approved") is not True or (url.scheme, url.netloc) != (origin.scheme, origin.netloc) or not url.path.startswith("/media/"):
                continue
            response = httpx.get(photo["imagem"], timeout=30, follow_redirects=False)
            if response.status_code == 200 and hashlib.sha256(response.content).hexdigest() == item.get("sha256"):
                approved[str(photo["id"])] = item
        return approved

    @staticmethod
    def verify_public(identifier, base_url, review):
        response = httpx.get(base_url.rstrip("/") + f"/api/imoveis/imovel-publico-{identifier}/", timeout=30, follow_redirects=False)
        if response.status_code != 200:
            return False
        data = response.json()
        if any(key in data for key in ("construtora", "origem_comercial", "unidade", "andar")):
            return False
        for key in ("titulo", "descricao", "empreendimento", "titulo_seo", "descricao_seo"):
            if key in data and public_text(data[key], COMMERCIAL_NAMES) != str(data[key]).strip(" -–—/·,;: "):
                return False
        approved = {entry["url"]: entry for entry in review.values() if entry.get("approved") is True}
        if not data.get("imagens"):
            return False
        for photo in data["imagens"]:
            entry = approved.get(photo.get("imagem"))
            if not entry:
                return False
            image = httpx.get(photo["imagem"], timeout=30, follow_redirects=False)
            if image.status_code != 200 or hashlib.sha256(image.content).hexdigest() != entry["sha256"]:
                return False
        return True
