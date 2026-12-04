from decimal import Decimal
from datetime import date
from unittest.mock import patch

from django.test import TestCase, SimpleTestCase
from rest_framework.test import APIClient

from .models import Property, PropertyImage
from .publications import PublicationPolicy


class PricePolicyTests(SimpleTestCase):
    def test_exact_positive_price(self):
        for value in ("2122036", "527286.81", "999999.99", "1000000", "2.50"):
            self.assertEqual(PublicationPolicy.starting_price(value), Decimal(value))
        for value in (0, -1, "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                PublicationPolicy.starting_price(value)


class GroupedPublicationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.a1 = self.unit("A", "101", "2600000")
        self.a2 = self.unit("A", "102", "2122036")
        self.b = self.unit("B", "101", "1800000", quartos=2, area_informada="100", vagas=2)
        self.c = self.unit("C", "101", "3400000", quartos=4, area_informada="200", vagas=3)
        self.draft = self.unit("A", "103", "1000000", status="rascunho")

    def unit(self, tower, unit, price, **changes):
        values = dict(titulo=f"Elevare {tower} {unit}", empreendimento="Elevare", construtora="MGA",
                      unidade=unit, torre=tower, valor=price, cidade="João Pessoa", bairro="Altiplano",
                      tipo="apartamento", finalidade="venda", status="publicado", descricao="Unidade específica",
                      agrupar_publicacao=True, quartos=3, suites=3, area_informada="141.41", andar="19", vagas=1)
        return Property.objects.create(**(values | changes))

    def test_consolidates_towers_and_layouts_with_exact_price(self):
        data = self.client.get("/api/imoveis/").data
        self.assertEqual(data["count"], 1)
        group = data["results"][0]
        self.assertEqual(group["titulo"], "Elevare")
        self.assertEqual(group["valor"], "1800000.00")
        self.assertEqual(group["valor_exibicao"], "1800000.00")
        self.assertEqual(group["quantidade_unidades"], 4)
        self.assertEqual(group["quartos_disponiveis"], [2, 3, 4])
        self.assertEqual(group["areas_faixas"]["area_informada"], {"min":"100.00", "max":"200.00"})
        self.assertEqual((group["vagas_min"], group["vagas_max"]), (1, 3))
        self.assertEqual(group["torre"], "")
        self.a2.refresh_from_db()
        self.assertEqual(self.a2.valor, Decimal("2122036"))

    def test_unpriced_and_unavailable_units_do_not_lower_price(self):
        self.unit("A", "105", None)
        self.unit("A", "106", "1", status="vendido")
        group = self.client.get("/api/imoveis/").data["results"][0]
        self.assertEqual(group["quantidade_unidades"], 5)
        self.assertEqual(group["valor"], "1800000.00")

    def test_unpriced_group_is_sob_consulta(self):
        self.unit("D", "101", None, empreendimento="Outro")
        group = next(p for p in self.client.get("/api/imoveis/").data["results"] if p["titulo"] == "Outro")
        self.assertIsNone(group["valor_exibicao"])

    def test_detail_and_slug_resolve_group(self):
        group = self.client.get(f"/api/imoveis/{self.a2.slug}/").data
        self.assertEqual(group["id"], self.a1.pk)
        self.assertEqual(self.client.get(f"/api/imoveis/{group['slug']}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/imoveis/{self.draft.slug}/").status_code, 404)

    def test_filter_matches_any_unit(self):
        result = self.client.get("/api/imoveis/", {"valor_min": 2000000, "valor_max": 2200000, "quartos": 3}).data
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["results"][0]["valor"], "1800000.00")

    def test_suppliers_rental_and_avulsos_remain_separate(self):
        self.unit("", "201", "1200000", origem_comercial="Pirâmide")
        self.unit("A", "202", "6000", finalidade="aluguel")
        avulso = self.unit("A", "203", "1500000", agrupar_publicacao=False)
        self.assertEqual(self.client.get("/api/imoveis/").data["count"], 4)
        self.assertFalse(self.client.get(f"/api/imoveis/{avulso.slug}/").data["agrupado"])

    def test_mixed_flat_and_apartment_and_separate_area_definitions(self):
        self.unit("A", "201", "999999.99", tipo="flat", quartos=0, area_informada=None, area_privativa="30")
        group = self.client.get("/api/imoveis/").data["results"][0]
        self.assertEqual(group["valor_exibicao"], "999999.99")
        self.assertEqual(group["tipologias_disponiveis"], ["apartamento", "flat"])
        self.assertEqual(group["areas_faixas"]["area_privativa"]["min"], "30.00")
        self.assertEqual(group["areas_faixas"]["area_informada"]["min"], "100.00")

    def test_featured_and_map_deduplicate(self):
        self.a2.destaque = True
        self.a2.save()
        result = self.client.get("/api/imoveis/destaques/").data
        self.assertEqual(result["count"], 1)
        self.assertTrue(result["results"][0]["destaque"])
        self.assertEqual(self.client.get("/api/imoveis/mapa/").data["count"], 1)

    def test_unit_table_requires_staff(self):
        from django.contrib.auth import get_user_model
        url = f"/api/imoveis/{self.a1.slug}/unidades/"
        self.assertIn(self.client.get(url).status_code, (401, 403))
        self.client.force_authenticate(get_user_model().objects.create_user(username="regular"))
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(get_user_model().objects.create_user(username="staff", is_staff=True))
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_legacy_group_slug_still_resolves(self):
        from hashlib import sha256
        from apps.locations.normalization import normalized
        fields = ("construtora", "empreendimento", "cidade", "torre", "finalidade", "tipo")
        key = sha256("|".join(normalized(getattr(self.a1, f)) for f in fields).encode()).hexdigest()
        response = self.client.get(f"/api/imoveis/elevare-torre-a-{key}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["titulo"], "Elevare")
        self.assertEqual(response.data["quantidade_unidades"], 4)

    def test_commercial_names_are_private_in_public_api(self):
        from django.contrib.auth import get_user_model
        self.a1.origem_comercial = "Fornecedor Exemplo"
        self.a1.construtora = "Construtora Exemplo"
        self.a1.empreendimento = "Residencial Construtora Exemplo"
        self.a1.save()
        public = self.client.get(f"/api/imoveis/{self.a1.slug}/").data
        self.assertNotIn("construtora", public)
        self.assertNotIn("origem_comercial", public)
        self.assertNotIn("Construtora Exemplo", public["titulo"])
        self.assertEqual(self.client.get(f"/api/imoveis/{public['slug']}/").status_code, 200)
        self.client.force_authenticate(get_user_model().objects.create_user(username="privacy-admin", is_staff=True))
        admin = self.client.get(f"/api/admin/imoveis/{self.a1.pk}/").data
        self.assertEqual(admin["construtora"], "Construtora Exemplo")
        self.assertEqual(admin["origem_comercial"], "Fornecedor Exemplo")

    def test_old_listing_with_names_only_in_public_text_is_redacted_everywhere(self):
        listing = self.unit("", "201", "900000", agrupar_publicacao=False,
            titulo="Cabo Branco BEIRA MAR, SETAI Sandro Barros (ALTO PADRÃO)",
            empreendimento="", construtora="", origem_comercial="",
            latitude="-7.1200000", longitude="-34.8700000",
            descricao="Oferta SETAI Sandro Barros à beira mar.",
            titulo_seo="SETAI Sandro Barros em Cabo Branco",
            descricao_seo="Conheça a SETAI Sandro Barros.")
        PropertyImage.objects.create(imovel=listing, imagem="imoveis/foto.jpg",
                                     legenda="Fachada SETAI Sandro Barros")
        public = self.client.get(f"/api/imoveis/{listing.slug}/").data
        self.assertEqual(public["titulo"], "Cabo Branco BEIRA MAR (ALTO PADRÃO)")
        self.assertEqual(public["slug"], f"imovel-publico-{listing.pk}")
        self.assertEqual(self.client.get(f"/api/imoveis/{public['slug']}/").status_code, 200)
        for field in ("titulo", "descricao", "titulo_seo", "descricao_seo"):
            self.assertNotIn("setai", public[field].lower())
            self.assertNotIn("sandro barros", public[field].lower())
        self.assertEqual(public["imagens"][0]["legenda"], "Fachada")
        catalog = self.client.get("/api/imoveis/").data["results"]
        self.assertEqual(next(row for row in catalog if row["id"] == listing.pk)["titulo"], public["titulo"])
        map_cards = self.client.get("/api/imoveis/mapa/").data["results"]
        self.assertEqual(next(row for row in map_cards if row["id"] == listing.pk)["titulo"], public["titulo"])

    def test_grouped_project_name_cannot_reveal_builder(self):
        self.a1.empreendimento = "Residencial Setai Sandro Barros"
        self.a1.save()
        public = self.client.get(f"/api/imoveis/{self.a1.slug}/").data
        self.assertEqual(public["titulo"], "Residencial")
        self.assertEqual(public["empreendimento"], "Residencial")
        self.assertEqual(public["slug"], f"imovel-publico-{self.a1.pk}")

    def test_private_unit_and_floor_remain_in_admin_api(self):
        from django.contrib.auth import get_user_model
        self.client.force_authenticate(get_user_model().objects.create_user(username="testadmin", is_staff=True))
        data = self.client.get(f"/api/admin/imoveis/{self.a1.pk}/").data
        self.assertEqual(data["unidade"], "101")
        self.assertEqual(data["andar"], "19")

    def test_future_delivery_is_under_construction_but_expired_date_is_not_ready(self):
        self.a1.previsao_entrega = "2031-12"
        self.a1.save()
        with patch("apps.properties.models.timezone.localdate", return_value=date(2026, 11, 25)):
            self.assertEqual(self.a1.situacao_obra, "em_construcao")
        with patch("apps.properties.models.timezone.localdate", return_value=date(2032, 1, 1)):
            self.assertEqual(self.a1.situacao_obra, "entrega_a_confirmar")
