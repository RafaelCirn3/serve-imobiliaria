"""Regression cases for the observed layouts and offline replay boundaries."""

import importlib
import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase

from .extraction.document import ExtractedPage
from .extraction.layouts import (TFTableParser, BautenTableParser, HolandaHotelParser,
                                UrbanPrimeParser, PiramideTableParser, RaveoMapParser, money_cell)
from .extraction.layouts import EloyFinancingParser, TropicalAvulsoParser, status_warnings
from .extraction.layouts import MiraiTableParser
from .extraction.reference_facts import document_complements, complement_units, parse_date
from .extraction.references import reference_for
from .extraction.service import inspect_pages
from .sources import DEFAULT_SOURCES


def page(table=None, body="", words=None):
    return ExtractedPage(1, "texto", body, words or [], [table] if table else [], 200, 200)


class ReferenceLayoutTests(SimpleTestCase):
    def test_mirai_keeps_blocks_sale_rent_and_does_not_use_price_per_square_meter(self):
        table = [["", "N° Apto", "ANDAR", "Posição", "Área", "Vaga privativa", "DESCRIÇÃO", "ALUGUEL", "Valor m2", "Valor m2 2025", "VALOR"],
                 ["1", "103", "TERREO", "Norte", "54,02", "1", "2 Quartos, sendo uma suíte", "R$ 3.000,00", "R$ 6.849,32", "R$ 7.589,78", "R$ 410.000,00"],
                 ["2", "408", "VENDIDO", None, None, None, None, None, None, None, None]]
        units = MiraiTableParser().parse([page(table, "BLOCO C\nRUA X - ALTIPLANO JOÃO PESSOA")], {"empreendimento": "Mirai"})
        self.assertEqual(len(units), 3)
        self.assertEqual([(u.fields["finalidade"], u.fields["valor"]) for u in units[:2]], [("venda", "410000.00"), ("aluguel", "3000.00")])
        self.assertTrue(all(u.fields["torre"] == "C" for u in units))
        self.assertIsNone(units[2].fields["valor"])
        self.assertIn("UNIDADE_NAO_DISPONIVEL", units[2].warnings)
        self.assertNotIn("area_privativa", units[0].fields)

    def test_price_cell_is_complete_and_does_not_repair_malformed_prices(self):
        self.assertEqual(money_cell("R$ 410.858"), "410858.00")
        self.assertEqual(money_cell("-R$ 469.900,00-"), "469900.00")
        for invalid in ("459.00,00", "349,000,00", "R$ 10,00 R$ 20,00", "R$ -10,00"):
            self.assertIsNone(money_cell(invalid), invalid)

    def test_tf_continuations_duplicates_sold_and_invalid_price_are_preserved(self):
        table = [["APT.", "ANDAR", "POSIÇÃO", "ÁREA m2", "TOTAL R$", ""],
                 ["004", "Térreo", "Nascente", "1 quarto com 33 m2", "349.000,00", ""],
                 [None, None, None, "- SEM VAGA", None, None],
                 ["004", "VENDIDO", "VENDIDO", "VENDIDO", "VENDIDO", ""],
                 ["101", "1 ANDAR", "Sul", "2 QTS, COM SUITE, 54 m²", "459.00,00", ""]]
        units = TFTableParser().parse([page(table)], {"empreendimento": "TF Ville Design Residence"})
        self.assertEqual(len(units), 3)
        self.assertEqual(units[0].fields["quartos"], 1)
        self.assertEqual(units[0].fields["vagas"], 0)
        self.assertTrue(all("UNIDADE_DUPLICADA_NO_DOCUMENTO" in u.warnings for u in units[:2]))
        self.assertIn("UNIDADE_NAO_DISPONIVEL", units[1].warnings)
        self.assertIsNone(units[2].fields["valor"])
        self.assertIn("PRECO_TOTAL_INVALIDO", units[2].warnings)

    def test_tf_jardins_number_header_and_company_office_are_distinct(self):
        grid = [["N.º", "ANDAR", "POSIÇÃO", "ÁREA m2", "VALOR R$", ""],
                ["202", "2 andar", "SUL", "2 qts, com 52 m2", "499.000,00", ""]]
        self.assertEqual(len(TFTableParser().parse([page(grid)], {})), 1)
        body = "Cnpj, com sede na Av. Expedicionário, 264\nIMÓVEIS AVULSOS - VENDA\nQuartz Flat - Apt. 106\nValor: R$ 399.000,00"
        unit = TFTableParser().parse([page(body=body)], {})[0]
        self.assertEqual(unit.fields["endereco"], "")
        self.assertEqual(unit.fields["unidade"], "106")

    def test_bauten_separates_tower_keeps_rotative_parking_and_ignores_footer(self):
        table = [["Unidade", "Área Privativa", "Vagas Garagem", "Tipologia", "Status", "Preço", "Entrada"],
                 ["107 A", "28,99 m²", "Rotativa", "1 Quarto", "Disponível", "-R$ 469.900,00-", "R$ 46.990,00"],
                 ["107 B", "28,99 m²", "1", "2 Suítes", "Disponível", "R$ 410.858", "R$ 32.869"],
                 ["REGISTRO DE INCORPORAÇÃO", "", "", "", "", "", ""]]
        units = BautenTableParser().parse([page(table)], {"empreendimento": "Tekoá"})
        self.assertEqual(len(units), 2)
        self.assertEqual([(u.fields["unidade"], u.fields["torre"]) for u in units], [("107", "A"), ("107", "B")])
        self.assertEqual(units[0].fields["valor"], "469900.00")
        self.assertNotIn("vagas", units[0].fields)
        self.assertEqual(units[1].fields["suites"], 2)
        self.assertEqual(units[1].fields["valor"], "410858.00")
        self.assertEqual(units[0].fields["area_privativa"], "28.99")

    def test_hotel_reads_total_after_financing_and_does_not_guess_blank_status(self):
        table = [["Tipo", "Unidade", "Categoria", "Área Privativa Total", "Situação", "Sinal", "Valor Total"],
                 ["STUDIO", "1", "L", "24,95", "", "1 08.889,14", "725.927,60"],
                 ["STUDIO", "2", "L", "24,21", "Vendido", "", ""]]
        first, sold = HolandaHotelParser().parse([page(table)], {})
        self.assertEqual(first.fields["valor"], "725927.60")
        self.assertIn("DISPONIBILIDADE_PENDENTE", first.warnings)
        self.assertNotIn("area_privativa", first.fields)
        self.assertIsNone(sold.fields["valor"])
        self.assertIn("UNIDADE_NAO_DISPONIVEL", sold.warnings)

    def test_urban_prime_uses_native_lines_instead_of_merged_cells(self):
        body = "UNIDADE POSIÇÃO ÁREA M² VALOR SINAL\n407 NASC SUL 25,66 R$ 375.782,24 R$ 37.578,22\n408 NASC NORTE 19,57 R$ 288.672,98 R$ 28.867,30"
        units = UrbanPrimeParser().parse([page(body=body)], {})
        self.assertEqual([u.fields["unidade"] for u in units], ["407", "408"])
        self.assertEqual(units[1].fields["valor"], "288672.98")

    def test_piramide_card_rental_excludes_condominium_package(self):
        table = [["IMOVEIS", "PIRAMIDE INTERMARES APT 203"], ["CARACTERISTICA", "02 quartos"],
                 ["ALUGUEL", "R$ 2.530,00"], ["CONDOMINIO", "R$ 4 56,91"], ["VALOR TOTAL", "R$ 2.986,91"]]
        unit = PiramideTableParser().parse([page(table)], {})[0]
        self.assertEqual((unit.fields["valor"], unit.fields["finalidade"]), ("2530.00", "aluguel"))
        self.assertEqual(unit.raw["pacote_original"], "R$ 2.986,91")

    def test_raveo_coordinates_never_multiply_an_unproven_price_scale(self):
        def word(value, x, top, width=8):
            return {"text": value, "x0": x, "x1": x+width, "top": top, "bottom": top+5, "score": 1.0}
        words = [word("A01", 20, 10), word("A02", 60, 10),
                 word("$", 20, 25), word("2.365", 28, 25), word("VENDIDO", 58, 25)]
        units = RaveoMapParser().parse([page(words=words)], {"empreendimento": "Raveo"})
        self.assertEqual(len(units), 2)
        self.assertTrue(all(u.fields["valor"] is None for u in units))
        self.assertIn("2.365", units[0].raw["trecho_original"])
        self.assertIn("PRECO_ESCALA_NAO_CONFIRMADA", units[0].warnings)

    def test_document_complements_keep_conflicts_and_parse_explicit_dates(self):
        self.assertEqual(parse_date("30 de Junho de 2030"), "2030-06-30")
        pages = [page(body="Endereço do Empreendimento: Rua X, 171 - Tambaú, João Pessoa / PB.\nPrevisão de Entrega: 30/06/2027\nTabela válida até 30/11/2026")]
        facts, evidence, conflicts = document_complements(pages)
        self.assertEqual(facts["cidade"], "João Pessoa")
        self.assertEqual(facts["previsao_entrega"], "2027-06")
        self.assertEqual(facts["valid_until"], "2026-11-30")
        self.assertTrue(evidence)
        self.assertEqual(conflicts, [])
        unit = TFTableParser().parse([page([["APT.", "ANDAR", "POSIÇÃO", "ÁREA m2", "TOTAL R$"],
                                          ["101", "1", "Sul", "54 m2", "499.000,00"]])], {"cidade": "Cabedelo"})[0]
        complement_units([unit], pages)
        self.assertEqual(unit.fields["cidade"], "Cabedelo")
        self.assertIn("COMPLEMENTO_CONFLITANTE:cidade", unit.warnings)

    def test_reference_names_are_exact_and_variants_do_not_depend_on_date(self):
        a = reference_for(DEFAULT_SOURCES[8][1], "Tabela.pdf", {"empreendimento": "TF CONECT"})
        self.assertEqual(a["canonical_name"], "TF Connect Residence")
        self.assertEqual(a["id"], "07:tf-connect-residence:comercial")
        a = reference_for(DEFAULT_SOURCES[7][1], "Eloy 2026.12 TORRE D.pdf", {"empreendimento": "Eloy Residence"})
        b = reference_for(DEFAULT_SOURCES[7][1], "Eloy 2027.01 TORRE D.pdf", {"empreendimento": "Eloy Residence"})
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(a["variant"], "financiamento-torre-d")
        tambau = reference_for(DEFAULT_SOURCES[14][1], "hotel.pdf", {"empreendimento": "Gold Hotel Tambaú"})
        bessa = reference_for(DEFAULT_SOURCES[15][1], "hotel.pdf", {"empreendimento": "Gold Hotel Bessa"})
        self.assertNotEqual(tambau["id"], bessa["id"])

    def test_eloy_keeps_header_across_pages_and_never_sums_composite_area(self):
        first = page([["TORRE D", "Unidade", "Área", "TIPOLOGIA", "Valor da unidade", "SINAL"],
                      ["", "001 - D", "54,61", "2 quartos", "R$ 343.400,00", "R$ 34.340,00"]])
        second = page([["", "604 - D", "55,50 + 9,52", "2 quartos", "R$ 412.700,00", "R$ 41.270,00"]])
        second.number = 2
        units = EloyFinancingParser().parse([first, second], {"empreendimento": "Eloy Residence"})
        self.assertEqual(len(units), 2)
        self.assertEqual((units[1].fields["unidade"], units[1].fields["torre"]), ("604", "D"))
        self.assertNotIn("area_informada", units[1].fields)
        self.assertIn("AREA_COMPOSTA_REQUER_CONFERENCIA", units[1].warnings)
        self.assertEqual(units[1].fields["valor"], "412700.00")

    def test_avulsos_group_price_and_project_name_do_not_prove_city(self):
        table = [["IMÓVEL", "BAIRRO", "SITUAÇÃO", "VALOR DE VENDA"],
                 ["Lote 08 da quadra 20A, Cond. Campos do Conde, Campina Grande", "Campina Grande", "Disponível", "R$ 1 30.000,00"],
                 ["Lotes 07 e 18, Quadra J-21, Praia de Jacumã", "Jacumã", "Disponível", "R$ 1 60.000,00"]]
        units = TropicalAvulsoParser().parse([page(table)], {})
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0].fields["cidade"], "Campina Grande")
        self.assertEqual(units[1].fields["valor"], "160000.00")
        self.assertIn("OFERTA_CONJUNTA_REQUER_CONFERENCIA", units[1].warnings)
        self.assertIn("DISPONIBILIDADE_PENDENTE", status_warnings("Em construção"))

    def test_piramide_reference_uses_explicit_name_and_preserves_scanner_name(self):
        reference = reference_for(DEFAULT_SOURCES[5][1], "VITA MONTEIRO.pdf", {"empreendimento": "Vita Monteiro"})
        self.assertEqual(reference["canonical_name"], "Vita Manaíra")
        self.assertEqual(reference["original_name"], "Vita Monteiro")


class ReplayTests(SimpleTestCase):
    def test_replay_preserves_input_and_uses_no_drive_or_production_client(self):
        scanner = importlib.import_module("apps.robot.management.commands.extrair-fontes")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = DEFAULT_SOURCES[4][1]
            result = inspect_pages([page(body="UNIDADE SINAL\n107 NASC SUL 25,66 R$ 354.108,00 R$ 35.410,80")],
                                   "Urban.pdf", {"empreendimento": "Urban Prime"}, source, "a" * 64)
            original_evidence = root / "baseline-documents" / "urban.json"
            original_evidence.parent.mkdir()
            original_evidence.write_text(json.dumps(result), encoding="utf-8")
            original = root / "baseline.json"
            baseline = {"sources": [{"code": "03", "folder_id": source, "files": 1, "tables": 1}],
                        "documents": [{"source": "03", "file_id": "urban", "filename": "Urban.pdf", "evidence_file": str(original_evidence)}]}
            original.write_text(json.dumps(baseline), encoding="utf-8")
            before = original.read_bytes(), original_evidence.read_bytes()
            with patch.object(scanner, "drive_service") as drive, patch.object(scanner, "RobotApiClient") as api:
                call_command("reprocessar-fontes", input_report=original, output=root / "replay.json", stdout=StringIO())
            drive.assert_not_called()
            api.assert_not_called()
            replay = json.loads((root / "replay.json").read_text(encoding="utf-8"))
            self.assertEqual(replay["mapped"], 1)
            self.assertEqual(replay["imported"], 0)
            self.assertEqual((original.read_bytes(), original_evidence.read_bytes()), before)
            with self.assertRaises(CommandError):
                call_command("reprocessar-fontes", input_report=original, output=original, stdout=StringIO())
