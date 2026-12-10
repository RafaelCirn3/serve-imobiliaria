"""Regression cases taken from the layouts of the linked commercial tables."""

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient
from io import BytesIO, StringIO
import importlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.management import call_command
from openpyxl import Workbook

from .extraction.document import DocumentExtractor, ExtractedPage
from .extraction.other_sources import AllianceTableParser, BrasconAvulsoParser, HolandaAvulsoParser, DRXTableParser
from .sources import DEFAULT_SOURCES
from .models import TableImport


class SourceParserTests(SimpleTestCase):
    def test_drx_document_location_completes_fields_without_changing_total_or_area(self):
        from .extraction.service import inspect_pages
        table = [['UNIDADE', 'ÁREA PRIVATIVA', 'TIPOLOGIA', 'VALOR TOTAL', 'SINAL'],
                 ['101', '55,43 m²', 'Studio', 'R$ 1.212.072,78', 'R$ 242.414,56']]
        page = ExtractedPage(1, 'texto', 'Endereço do Imóvel: Rua X, Jardim Oceania, João Pessoa - PB.', [], [table], 100, 100)
        result = inspect_pages([page], 'Hyde.pdf', {'empreendimento': 'HYDE PARK'}, DEFAULT_SOURCES[3][1], 'a'*64)
        fields = result['units'][0]['fields']
        self.assertEqual((fields['cidade'], fields['bairro']), ('João Pessoa', 'Jardim Oceania'))
        self.assertEqual((fields['valor'], fields['area_privativa']), ('1212072.78', '55.43'))
        self.assertTrue(result['units'][0]['raw']['complementos_documento']['evidence'])

    def test_drx_maps_explicit_rooms_and_parking_without_guessing_status(self):
        table = [['UNIDADE', 'TIPOLOGIA', 'GARAGEM', 'SITUACAO', 'VALOR TOTAL'],
                 ['101', '3 Qts / 2 Suites', '2', 'Consultar', 'R$ 500.000,00'],
                 ['102', 'Studio', 'VGR', 'Vendido', 'R$ 510.000,00']]
        units = DRXTableParser().parse([ExtractedPage(1, 'texto', '', [], [table], 100, 100)], {})
        self.assertEqual((units[0].fields['quartos'], units[0].fields['suites'], units[0].fields['vagas']), (3, 2, 2))
        self.assertIn('DISPONIBILIDADE_PENDENTE', units[0].warnings)
        self.assertNotIn('UNIDADE_NAO_DISPONIVEL', units[0].warnings)
        self.assertNotIn('vagas', units[1].fields)
        self.assertNotIn('quartos', units[1].fields)
        self.assertIn('VAGA_ROTATIVA_OU_NAO_NUMERICA', units[1].warnings)
        self.assertIn('UNIDADE_NAO_DISPONIVEL', units[1].warnings)

    def test_preview_records_scan_failure_and_continues_to_empty_source(self):
        module = importlib.import_module("apps.robot.management.commands.extrair-fontes")
        with TemporaryDirectory() as directory, patch.object(module, "drive_service"), patch.object(
            module, "scan_source", side_effect=[RuntimeError("private detail"), ([], [])]
        ):
            output = Path(directory) / "report.json"
            call_command("extrair-fontes", source=["01", "02"], output=output, stdout=StringIO())
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "partial")
        self.assertEqual([row["status"] for row in report["sources"]], ["failed", "complete"])
        self.assertNotIn("private detail", json.dumps(report))

    def test_drx_preserves_alphanumeric_unit_and_explicit_total(self):
        table = [["UNIDADE", "ÁREA PRIVATIVA", "TIPOLOGIA", "SITUAÇÃO", "VALOR TOTAL", "SINAL"],
                 ["HYDE 09", "55,43 m²", "Studio", "Disponível", "R$ 1.212.072,78", "R$ 242.414,56"]]
        page = ExtractedPage(1, "texto", "", [], [table], 100, 100)
        unit = DRXTableParser().parse([page], {"empreendimento": "HYDE PARK"})[0]
        self.assertEqual((unit.fields["unidade"], unit.fields["valor"], unit.fields["area_privativa"]),
                         ("HYDE 09", "1212072.78", "55.43"))
        self.assertIn("DRX_REQUER_CONFERENCIA", unit.warnings)

    def test_drx_promotion_preserves_both_prices_and_requires_review(self):
        table = [["Unidade", "Tipologia", "Área Total", "Tabela", "TABELA ZERO -10 %", "Sinal 10%"],
                 ["L01", "LOJA", "44,34", "R$ 1.128.207,57", "R$ 1.015.386,81", "R$ 101.538,68"]]
        page = ExtractedPage(1, "texto", "", [], [table], 100, 100)
        unit = DRXTableParser().parse([page], {"empreendimento": "PARK SONATTO"})[0]
        self.assertEqual(unit.fields["valor"], "1015386.81")
        self.assertEqual(unit.fields["tipo"], "comercial")
        self.assertIn("R$ 1.128.207,57", unit.raw["celulas"])
        self.assertIn("DISPONIBILIDADE_PENDENTE", unit.warnings)
        self.assertIn("PROMOCAO_REQUER_CONFERENCIA", unit.warnings)

    def test_xlsx_grid_is_available_to_shared_parser(self):
        book = Workbook()
        sheet = book.active
        sheet.append(["Unidade", "Área", "Valor"])
        sheet.append(["101", "45,00", "R$ 350.000,00"])
        output = BytesIO()
        book.save(output)
        page = DocumentExtractor().extract(output.getvalue(), "tabela.xlsx")[0]
        self.assertEqual(page.method, "planilha")
        self.assertEqual(page.tables[0][1], ["101", "45,00", "R$ 350.000,00"])

    def test_alliance_uses_total_price_and_keeps_lot_identity(self):
        page = ExtractedPage(1, "texto", "\n".join([
            "Previsão de Entrega:30/01/2030",
            "Endereço do Empreendimento: RUA JOSE DOMINGUES FILHO, S/N - GRAMAME, JOAO PESSOA-PB - 58060035",
            "TERRENO 0016-B 0 S 230,00 Disponível 44.120,67 3.063,94 22.060,34 0,00 147.068,90 367.672,26",
        ]), [], [], 100, 100)
        units = AllianceTableParser().parse([page], {"empreendimento": "Alameda dos Ventos"})
        self.assertEqual(len(units), 1)
        fields = units[0].fields
        self.assertEqual((fields["unidade"], fields["valor"], fields["area_total"]),
                         ("0016-B", "367672.26", "230.00"))
        self.assertEqual((fields["cidade"], fields["bairro"]), ("João Pessoa", "Gramame"))
        self.assertEqual(fields["previsao_entrega"], "2030-01")
        self.assertEqual(units[0].raw["valores_financiamento"][-1], "147.068,90")

    def test_alliance_outside_pb_preserves_documented_location(self):
        page = ExtractedPage(1, "texto", "Endereço do Empreendimento: RUA X - TIROL, NATAL-RN\n"
            "APTO 501 3Q+1S+DCE 2 104,97 Disponível 252.035,07 0,00 588.081,83 840.116,90",
            [], [], 100, 100)
        unit = AllianceTableParser().parse([page], {"empreendimento": "Terraço das Dunas"})[0]
        self.assertEqual(unit.fields["cidade"], "Natal")
        self.assertNotIn("FORA_DA_AREA_ATENDIDA", unit.warnings)
        self.assertEqual(unit.fields['uf'], 'RN')

    def test_brascon_splits_two_suites_and_ignores_condominium_as_sale_price(self):
        table = [
            ["SALAS COMERCIAIS", None, None, "CABEDELO", "6º ANDAR"],
            ["", "", "", "BR 230, Rod. Gov. Antônio Mariz, 11034. Cabedelo - PB.\nSalas 601 e 603", None],
            ["Área Privativa: 64,80m²", None, None, "Condomínio: R$ 726,60", "R$ 370.000,00"],
        ]
        page = ExtractedPage(1, "texto", "SALAS COMERCIAIS CABEDELO", [], [table], 100, 100)
        units = BrasconAvulsoParser().parse([page], {})
        self.assertEqual([unit.fields["unidade"] for unit in units], ["601", "603"])
        self.assertEqual([unit.fields["valor"] for unit in units], ["370000.00", "370000.00"])
        self.assertTrue(all("CAMPO_PENDENTE:bairro" in unit.warnings for unit in units))

    def test_holanda_preserves_area_and_does_not_import_garage_as_land(self):
        table = [["Vaga de garagem no\nEdf. Holanda's Garden Place\nR$ 45.000,00",
                  "Vaga de garagem no subsolo, garagem 01."],
                 ["CABO BRANCO\nResidencial Pablo Picasso\nR$ 1.500.000,00",
                  "Apartamento: Apto 301, 04 quartos, 04 suítes, área privativa de 194,46m² e 02 vagas.\n"
                  "Rua Juiz Amaro Bezerra, 61 - Cabo Branco"]]
        page = ExtractedPage(1, "texto", "APARTAMENTOS", [], [table], 100, 100)
        garage, apartment = HolandaAvulsoParser().parse([page], {})
        self.assertEqual(garage.fields["tipo"], "")
        self.assertIn("TIPO_NAO_SUPORTADO", garage.warnings)
        self.assertEqual((apartment.fields["unidade"], apartment.fields["area_privativa"]), ("301", "194.46"))


class LocalExtractionAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.defaults["HTTP_X_FORWARDED_PROTO"] = "https"
        self.url = "/api/admin/robot/extracoes/resultado-local/"
        self.result = {
            "filename": "Alameda.pdf", "content_sha256": "a" * 64,
            "parser_version": AllianceTableParser.version, "context": {"empreendimento": "Alameda dos Ventos"},
            "pages": [{"number": 1, "method": "texto", "text": "TERRENO 0016-B", "width": 100, "height": 100}],
            "units": [{"fields": {"empreendimento": "Alameda dos Ventos", "unidade": "0016-B",
                                  "tipo": "terreno", "finalidade": "venda", "valor": "367672.26",
                                  "area_informada": "230.00", "area_total": "230.00",
                                  "cidade": "João Pessoa", "bairro": "Gramame", "uf": "PB",
                                  "origem_comercial": "Alliance", "construtora": "Alliance"},
                       "raw": {"linha_original": "TERRENO 0016-B"}, "page": 1, "row": 1,
                       "method": "texto", "warnings": [], "confidence": 1.0}],
            "warnings": [],
        }
        self.payload = {"source_folder_id": DEFAULT_SOURCES[0][1], "drive_file_id": "file-alliance",
                        "result": self.result}

    def test_staff_stages_idempotently_and_imports_private_draft(self):
        self.assertIn(self.client.post(self.url, self.payload, format="json").status_code, (401, 403))
        self.client.force_authenticate(get_user_model().objects.create_user(username="source-admin", is_staff=True))
        first = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        second = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(TableImport.objects.count(), 1)
        self.assertEqual(TableImport.objects.get().developer_profile, "alliance")
        unit_id = first.data["units"][0]["id"]
        imported = self.client.post(f"/api/admin/robot/unidades/{unit_id}/importar/")
        self.assertEqual(imported.status_code, 201, imported.data)
        self.assertEqual(imported.data["status"], "rascunho")
        self.assertEqual(self.client.post(f"/api/admin/robot/unidades/{unit_id}/importar/").data["criado"], False)

    def test_source_version_must_match(self):
        self.client.force_authenticate(get_user_model().objects.create_user(username="source-admin2", is_staff=True))
        self.payload["result"]["parser_version"] = "mga-1.6.0"
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 400)
