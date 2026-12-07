"""Completion regressions: complete input census is independent of parser output."""

import copy
from django.test import SimpleTestCase
from .extraction.document import ExtractedPage
from .extraction.moss import MossTableParser
from .extraction.other_sources import HolandaAvulsoParser
from .extraction.coverage import document_progress, source_progress, CENSUSES
from .extraction.complement_catalog import apply_catalog


class SourceCompletionTests(SimpleTestCase):
    def test_moss_cross_page_card_preserves_total_area_status_and_not_financing(self):
        first = ExtractedPage(1, "texto", "MOSS - 3° ANDAR - SUL\n"
            "R$ 85.214,68 R$ 2.582,26 R$ 22.723,91 R$ 284.048,93\n301", [], [], 100, 100)
        second = ExtractedPage(2, "texto", "Área privativa 33.38m² Área total 33.38m² R$ 568.097,85\n"
            "Disponível\n1Dormitóriosendo1Suíte\nMOSS - 3° ANDAR - NASC / SUL\n305 Reservado", [], [], 100, 100)
        units = MossTableParser().parse([first, second], {})
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0].fields["valor"], "568097.85")
        self.assertEqual(units[0].fields["area_privativa"], "33.38")
        self.assertEqual(units[0].fields["quartos"], 1)
        self.assertEqual(units[0].fields["andar"], "3")
        self.assertEqual(units[0].raw["linhas"][1]["page"], 2)
        self.assertIsNone(units[1].fields["valor"])
        self.assertIn("UNIDADE_NAO_DISPONIVEL", units[1].warnings)
        self.assertIn("VIGENCIA_NAO_CONFIRMADA", units[0].warnings)

    def test_project_complement_is_scoped_and_conflicts_do_not_overwrite(self):
        page = ExtractedPage(1, "texto", "103\nÁrea privativa 27.59m² Área total 27.59m² R$ 458.933,24\nDisponível", [], [], 100, 100)
        units = MossTableParser().parse([page], {"bairro": "Outro bairro"})
        apply_catalog(units, {"id": "03:outra-referencia:comercial"})
        self.assertNotIn("cidade", units[0].fields)
        apply_catalog(units, {"id": "05:moss:comercial"})
        self.assertEqual(units[0].fields["cidade"], "João Pessoa")
        self.assertEqual(units[0].fields["bairro"], "Outro bairro")
        self.assertIn("COMPLEMENTO_CONFLITANTE:bairro", units[0].warnings)
        self.assertEqual(units[0].raw["complemento_referencia"]["excerpts"][0]["page"], 9)

    def test_urban_plan_requires_exact_unit_and_area_without_inventing_builder(self):
        from .extraction.layouts import UrbanPrimeParser
        page = ExtractedPage(1, "texto", "UNIDADE SINAL\n107 SUL 25,66 R$ 350.000,00\n"
            "207 SUL 19,57 R$ 350.000,00\n999 SUL 25,66 R$ 350.000,00", [], [], 100, 100)
        units = UrbanPrimeParser().parse([page], {})
        apply_catalog(units, {"id": "03:urban-prime:comercial"})
        self.assertEqual(units[0].fields["tipo"], "flat")
        self.assertEqual(units[0].fields["quartos"], 1)
        self.assertEqual(units[0].fields["bairro"], "Jardim Oceania")
        self.assertEqual(units[0].raw["planta_vinculada"]["page"], 20)
        self.assertFalse(units[0].fields.get("construtora"))
        self.assertFalse(units[0].fields.get("area_privativa"))
        self.assertIn("DISPONIBILIDADE_PENDENTE", units[0].warnings)
        self.assertIn("PLANTA_DIVERGENTE", units[1].warnings)
        self.assertNotIn("planta_vinculada", units[1].raw)
        self.assertNotIn("planta_vinculada", units[2].raw)
        self.assertFalse(units[1].fields.get("tipo"))
        self.assertFalse(units[2].fields.get("tipo"))

    def test_exchange_only_land_is_not_omitted_or_given_an_invented_unit_or_price(self):
        table = [["ALTIPLANO\nSÓ PERMUTA 22% SENDO PARTE EM ESPÉCIE",
                  "Área no Altiplano/Cabo Branco, com área total 5.000,37m², próxima ao Colégio Motiva."]]
        page = ExtractedPage(1, "texto", "TERRENOS", [], [table], 100, 100)
        units = HolandaAvulsoParser().parse([page], {})
        self.assertEqual(len(units), 1)
        self.assertEqual(units[0].fields["area_total"], "5000.37")
        self.assertIsNone(units[0].fields["valor"])
        self.assertEqual(units[0].fields["unidade"], "")
        self.assertEqual(units[0].raw["census_identity"], "permuta-area-5000.37")
        self.assertIn("PERMUTA_REQUER_CONFERENCIA", units[0].warnings)

    def urban_result(self):
        digest = next(key for key, value in CENSUSES.items() if value["source"] == "03")
        return {"content_sha256": digest, "reference": {"source_code": "03"}, "pages": [{"number": 1}], "units": [
            {"fields": {"unidade": identity}, "raw": {}, "warnings": []} for identity in CENSUSES[digest]["identities"]]}

    def test_missing_duplicate_unexpected_and_new_revision_cannot_close_source(self):
        result = self.urban_result()
        complete = document_progress(result)
        self.assertTrue(complete["verified"])
        self.assertFalse(complete["commercial_approved"])
        for failure in ("missing", "duplicate", "unexpected", "new-revision", "wrong-source", "missing-page"):
            changed = copy.deepcopy(result)
            if failure == "missing":
                changed["units"].pop()
            elif failure == "duplicate":
                changed["units"].append(changed["units"][0])
            elif failure == "unexpected":
                changed["units"][0]["fields"]["unidade"] = "999"
            elif failure == "new-revision":
                changed["content_sha256"] = "b" * 64
            elif failure == "wrong-source":
                changed["reference"]["source_code"] = "05"
            else:
                changed["pages"] = []
            progress = document_progress(changed)
            self.assertFalse(progress["verified"], failure)
        summary = {"tables": 2, "failed_documents": 0}
        self.assertNotEqual(source_progress(summary, [{"progress": complete}])["mapping_status"], "verified")

    def test_declared_available_totals_are_checked_not_just_number_of_rows(self):
        digest = next(key for key, value in CENSUSES.items() if value["source"] == "05")
        result = {"content_sha256": digest, "reference": {"source_code": "05"}, "pages": [{"number": n} for n in range(1, 5)], "units": [
            {"fields": {"unidade": identity}, "raw": {"situacao": "Disponível"}, "warnings": []}
            for identity in CENSUSES[digest]["identities"]]}
        self.assertFalse(document_progress(result)["verified"])
        next(unit for unit in result["units"] if unit["fields"]["unidade"] == "205")["raw"]["situacao"] = "Reservado"
        self.assertTrue(document_progress(result)["verified"])
