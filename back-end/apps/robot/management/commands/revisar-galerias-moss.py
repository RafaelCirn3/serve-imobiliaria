"""Repair only unchanged robot-imported MOSS draft galleries, with byte backups."""

import hashlib
import importlib
import json
import os
from pathlib import Path

import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.robot.gallery_repair import plan_common_gallery, signature
from apps.robot.local_api import RobotApiClient


class Command(BaseCommand):
    help = "Prepara/corrige galerias MOSS importadas pelo robô, com backup e imagens comuns vistoriadas."

    def add_arguments(self, parser):
        parser.add_argument("--snapshot-importacao", type=Path, required=True)
        parser.add_argument("--media-review", type=Path, required=True)
        parser.add_argument("--auth-file", type=Path, default=settings.BASE_DIR / "reports/fontes/api-auth.json")
        parser.add_argument("--api-url", default="https://servenegociosimobiliarios.com.br")
        parser.add_argument("--output", type=Path, required=True)
        parser.add_argument("--aplicar", action="store_true")

    def handle(self, *args, **options):
        if options["output"].resolve() in (options["snapshot_importacao"].resolve(), options["media_review"].resolve()):
            raise CommandError("A saída não pode substituir as evidências de entrada.")
        publish = importlib.import_module("apps.robot.management.commands.publicar-prontos").Command
        write = importlib.import_module("apps.robot.management.commands.extrair-fontes").Command.write_report
        original = json.loads(options["snapshot_importacao"].read_text(encoding="utf-8"))["after"]
        original = {row["id"]: row for row in original if row.get("empreendimento") == "MOSS"}
        review = json.loads(options["media_review"].read_text(encoding="utf-8"))
        report = {"mode": "apply" if options["aplicar"] else "preview", "items": [], "repaired": 0, "errors": []}
        client = RobotApiClient(options["api_url"], token=os.environ.get("SERVE_API_TOKEN", ""), auth_file=options["auth_file"])
        backup_dir = options["output"].parent / (options["output"].stem + "-backup")
        backup_dir.mkdir(parents=True, exist_ok=True)
        try:
            for remote in publish.read_admin(client, options["api_url"]):
                if remote["id"] not in original or remote.get("status") != "rascunho":
                    continue
                if remote.get("empreendimento") != "MOSS" or remote.get("construtora", "").casefold() != "icon":
                    continue
                item = {"id": remote["id"], "unit": remote.get("unidade"), "repaired": False}
                report["items"].append(item)
                if signature(remote) != signature(original[remote["id"]]):
                    item["reason"] = "GALERIA_ALTERADA_PRESERVADA"
                    continue
                plan = plan_common_gallery(remote, review)
                item["plan"] = {key: value for key, value in plan.items() if key != "replacements"}
                item["replacements"] = [{"photo_id": r["photo_id"], "source_photo_id": r["asset"]["id"], "sha256": r["asset"]["sha256"]} for r in plan.get("replacements", [])]
                write(options["output"], report)
                if not plan["eligible"] or not options["aplicar"]:
                    continue
                # No deletion or replacement before the complete original gallery is backed up.
                write(backup_dir / f"{remote['id']}.json", remote)
                for photo in remote["imagens"]:
                    response = httpx.get(photo["imagem"], timeout=30, follow_redirects=False)
                    response.raise_for_status()
                    known = review.get(str(photo["id"]), {})
                    if hashlib.sha256(response.content).hexdigest() != known.get("sha256"):
                        raise ValueError("Bytes da galeria mudaram; operação interrompida.")
                    (backup_dir / f"{remote['id']}-{photo['id']}.jpg").write_bytes(response.content)
                expected = remote
                def guard():
                    current = client.get(f"/api/admin/imoveis/{remote['id']}/")
                    current.raise_for_status()
                    data = current.json()
                    if data.get("status") != "rascunho" or signature(data) != signature(expected) or any(data.get(k) != expected.get(k) for k in ("valor", "unidade", "empreendimento")):
                        raise ValueError("Cadastro mudou durante a revisão; operação interrompida.")
                for replacement in plan["replacements"]:
                    guard()
                    asset = replacement["asset"]
                    content = Path(asset["path"]).read_bytes()
                    if hashlib.sha256(content).hexdigest() != asset["sha256"]:
                        raise ValueError("Acervo aprovado alterado.")
                    response = client.patch(f"/api/admin/imoveis/{remote['id']}/imagens/{replacement['photo_id']}/",
                        files={"imagem": (f"area-comum-{asset['sha256'][:12]}.jpg", content, "image/jpeg")}, data={"legenda": "Área de lazer"})
                    response.raise_for_status()
                    updated = response.json()
                    fetched = httpx.get(updated["imagem"], timeout=30, follow_redirects=False)
                    fetched.raise_for_status()
                    if hashlib.sha256(fetched.content).hexdigest() != asset["sha256"]:
                        raise ValueError("Upload alterou os bytes aprovados; revisão adicional necessária.")
                    review[str(updated["id"])] = {**asset, "id": updated["id"], "url": updated["imagem"], "approved": True,
                        "caption": "Área de lazer", "source_photo_id": asset["id"]}
                    expected["imagens"] = [updated if p["id"] == updated["id"] else p for p in expected["imagens"]]
                    write(options["media_review"], review)
                    item.setdefault("updated", []).append(updated["id"])
                    write(options["output"], report)
                for photo_id in plan["remove"]:
                    guard()
                    response = client.request("DELETE", f"/api/admin/imoveis/{remote['id']}/imagens/{photo_id}/")
                    if response.status_code != 204:
                        raise ValueError("Remoção de foto não confirmada.")
                    expected["imagens"] = [p for p in expected["imagens"] if p["id"] != photo_id]
                    item.setdefault("removed", []).append(photo_id)
                    write(options["output"], report)
                for order, photo_id in enumerate(plan["selected"]):
                    photo = next(p for p in expected["imagens"] if p["id"] == photo_id)
                    if photo.get("ordem") == order and bool(photo.get("imagem_capa")) == (order == 0):
                        continue
                    guard()
                    response = client.patch(f"/api/admin/imoveis/{remote['id']}/imagens/{photo_id}/", json={"ordem": order, "imagem_capa": order == 0})
                    response.raise_for_status()
                    updated = response.json()
                    expected["imagens"] = [updated if p["id"] == photo_id else p for p in expected["imagens"]]
                item["repaired"] = True
                report["repaired"] += 1
                write(options["output"], report)
        except Exception as exc:
            report["errors"].append({"type": type(exc).__name__})
            raise CommandError("Revisão interrompida; consulte o relatório e os backups.") from None
        finally:
            write(options["output"], report)
            client.close()
        self.stdout.write(f"{report['repaired']} galerias revisadas. {options['output']}")
