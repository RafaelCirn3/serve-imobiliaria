from django.test import SimpleTestCase
from .gallery_repair import plan_common_gallery


class GalleryRepairTests(SimpleTestCase):
    def example(self):
        photos = [{"id": i, "imagem": f"https://serve.test/media/{i}.jpg", "legenda": "Fachada" if i < 3 else "Área de lazer" if i < 5 else "Ambientes internos", "categoria": "", "ordem": i-1, "imagem_capa": i == 1} for i in range(1, 10)]
        review = {str(i): {"id": i, "url": f"https://serve.test/media/{i}.jpg", "caption": "Fachada" if i < 3 else "Área de lazer", "sha256": f"{i:064x}", "scope": "project-common-areas", "project": "MOSS", "approved": i < 5 or i > 9} for i in range(1, 13)}
        return {"id": 275, "empreendimento": "MOSS", "imagens": photos}, review

    def test_keep_facades_replace_only_missing_common_images_and_limit_six(self):
        record, review = self.example()
        plan = plan_common_gallery(record, review)
        self.assertTrue(plan["eligible"])
        self.assertEqual(plan["selected"][:4], [1, 2, 3, 4])
        self.assertEqual(len(plan["selected"]), 6)
        self.assertEqual(len(plan["replacements"]), 2)
        self.assertEqual(len(plan["remove"]), 3)
        self.assertTrue(all(r["asset"]["id"] > 9 for r in plan["replacements"]))

    def test_different_project_missing_approved_facades_and_typed_galleries_stay_pending(self):
        record, review = self.example()
        record["empreendimento"] = "Outro empreendimento"
        self.assertFalse(plan_common_gallery(record, review)["eligible"])
        record["empreendimento"] = "MOSS"
        review["1"]["approved"] = False
        self.assertFalse(plan_common_gallery(record, review)["eligible"])
        review["1"]["approved"] = True
        record["imagens"][0]["categoria"] = "fachada"
        self.assertFalse(plan_common_gallery(record, review)["eligible"])
