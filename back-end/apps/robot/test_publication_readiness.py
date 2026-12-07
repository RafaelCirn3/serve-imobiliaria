import copy
import importlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO
from unittest.mock import patch

import httpx
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase

from .local_api import RobotApiClient, RobotApiError
from .publication_readiness import evaluate


class PublicationReadinessTests(SimpleTestCase):
    def setUp(self):
        fields = {"empreendimento": "MOSS", "unidade": "1010", "tipo": "flat", "finalidade": "venda",
                  "cidade": "João Pessoa", "bairro": "Cabo Branco", "valor": "612740.63",
                  "area_privativa": "27.88", "area_total": "27.88", "quartos": 1, "suites": 1,
                  "construtora": "ICON", "origem_comercial": "ICON"}
        self.unit = {"fields": fields, "raw": {"situacao": "Disponível"}, "warnings": ["VIGENCIA_NAO_CONFIRMADA"]}
        self.remote = {**fields, "id": 295, "status": "rascunho", "logradouro": "Avenida Monsenhor Odilon Coutinho",
                       "imagens": [{"id": index+1, "imagem": f"https://serve.test/media/{index}.jpg",
                                    "categoria": category, "ordem": index, "imagem_capa": index == 0}
                                   for index, category in enumerate(("fachada", "fachada", "lazer", "lazer", "internos", "internos"))]}
        self.review = {str(p["id"]): {"approved": True, "url": p["imagem"], "sha256": "a"*64} for p in self.remote["imagens"]}

    def audit(self, **kwargs):
        return evaluate(self.unit, kwargs.pop("remote", self.remote), source_verified=kwargs.pop("source_verified", True),
                        current_admin=kwargs.pop("current_admin", True), media_review=kwargs.pop("media_review", self.review), **kwargs)

    def test_current_source_current_draft_and_reviewed_media_can_pass(self):
        result = self.audit()
        self.assertTrue(result["eligible"], result)
        self.assertNotIn("ICON", result["public_copy"]["descricao"])
        self.assertNotIn("1010", result["public_copy"]["titulo"])
        self.assertIn("Imagens ilustrativas", result["public_copy"]["descricao"])

    def test_snapshot_source_or_unreviewed_media_can_never_authorize_publication(self):
        self.assertFalse(self.audit(current_admin=False)["eligible"])
        self.assertFalse(self.audit(source_verified=False)["eligible"])
        self.assertFalse(self.audit(media_review={})["eligible"])
        changed = copy.deepcopy(self.review)
        changed["1"]["url"] = "https://serve.test/media/different.jpg"
        self.assertFalse(self.audit(media_review=changed)["eligible"])

    def test_changed_price_unavailable_and_manual_withdrawal_are_preserved(self):
        record = copy.deepcopy(self.remote)
        record["valor"] = "700000.00"
        self.assertIn("DADO_DIVERGENTE:valor", self.audit(remote=record)["issues"])
        record["status"] = "inativo"
        self.assertIn("STATUS_PRESERVADO", self.audit(remote=record)["issues"])
        self.unit["raw"]["situacao"] = "Reservado"
        self.assertFalse(self.audit()["eligible"])
        self.unit["raw"]["situacao"] = "Disponível"
        self.unit["warnings"] = ["VIGENCIA_EXPIRADA"]
        self.assertFalse(self.audit()["eligible"])

    def test_cli_rejects_apply_from_historical_snapshot_before_reading_files(self):
        with self.assertRaises(CommandError):
            call_command("publicar-prontos", input_report=Path("absent.json"), snapshot_admin=Path("historical.json"), aplicar=True)

    def test_pagination_cannot_forward_token_to_other_origin(self):
        command = importlib.import_module("apps.robot.management.commands.publicar-prontos").Command
        class Client:
            def get(self, path):
                return httpx.Response(200, json={"results": [], "next": "https://elsewhere.test/api/admin/imoveis/?page=2"})
        with self.assertRaises(RobotApiError):
            command.read_admin(Client(), "https://serve.test")

    def test_authenticated_get_refreshes_and_rejects_external_urls(self):
        calls = []
        def handler(request):
            calls.append((request.method, request.url.path, request.headers.get("Authorization")))
            if request.url.path == "/api/auth/refresh/":
                return httpx.Response(200, json={"access": "new-test-token"})
            return httpx.Response(200 if request.headers.get("Authorization") == "Bearer new-test-token" else 401, json={})
        client = RobotApiClient("https://serve.test", token="old-test-token", transport=httpx.MockTransport(handler))
        client.tokens["refresh"] = "test-refresh"
        self.assertEqual(client.get("/api/admin/imoveis/").status_code, 200)
        self.assertEqual([method for method, _, _ in calls], ["GET", "POST", "GET"])
        with self.assertRaises(RobotApiError):
            client.get("https://elsewhere.test/")
        with self.assertRaises(RobotApiError):
            client.get("//elsewhere.test/")
        self.assertEqual(len(calls), 3)
        client.close()

    def test_apply_publishes_only_current_draft_and_rolls_back_failed_public_check(self):
        module = importlib.import_module("apps.robot.management.commands.publicar-prontos")
        command = module.Command
        for public_ok in (True, False, "timeout"):
            with self.subTest(public_ok=public_ok), TemporaryDirectory() as directory:
                root = Path(directory)
                evidence = root / "document.json"
                evidence.write_text(json.dumps({"filename": "MOSS.pdf", "content_sha256": "a"*64,
                                                "units": [self.unit]}), encoding="utf-8")
                baseline = root / "baseline.json"
                baseline.write_text(json.dumps({"sources": [{"code": "05", "folder_id": "folder"}],
                    "documents": [{"source": "05", "file_id": "file", "evidence_file": str(evidence)}]}), encoding="utf-8")
                record = copy.deepcopy(self.remote)
                patches = []
                class Client:
                    def get(self, path):
                        return httpx.Response(200, json=copy.deepcopy(record))
                    def patch(self, path, **kwargs):
                        patches.append(kwargs["json"])
                        record.update(kwargs["json"])
                        return httpx.Response(200, json=record)
                    def close(self):
                        pass
                with patch.object(module, "RobotApiClient", return_value=Client()), patch.object(module, "drive_service"), patch.object(module, "scan_source", return_value=([], [])), patch.object(command, "read_admin", return_value=[self.remote]), patch.object(command, "verify_source", return_value=True), patch.object(command, "verify_media", return_value=self.review), patch.object(command, "verify_public", return_value=public_ok, side_effect=httpx.ReadTimeout("test timeout") if public_ok == "timeout" else None):
                    if public_ok is True:
                        call_command("publicar-prontos", input_report=baseline, output=root/"result.json", aplicar=True, media_review=self.write_review(root), stdout=StringIO())
                    else:
                        with self.assertRaises(CommandError):
                            call_command("publicar-prontos", input_report=baseline, output=root/"result.json", aplicar=True, media_review=self.write_review(root), stdout=StringIO())
                result = json.loads((root/"result.json").read_text(encoding="utf-8"))
                self.assertEqual(result["published"], int(public_ok is True))
                self.assertEqual(record["status"], "publicado" if public_ok is True else "rascunho")
                self.assertEqual(record["valor"], self.remote["valor"])
                self.assertTrue(all("valor" not in payload for payload in patches))
                self.assertEqual(len(patches), 1 if public_ok is True else 2)

    def write_review(self, root):
        path = root / "review.json"
        path.write_text(json.dumps(self.review), encoding="utf-8")
        return path
