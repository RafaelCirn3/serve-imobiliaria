"""Project complements transcribed from inspected original document excerpts.

These are scoped to an exact source/reference. They do not inherit corporate
headquarters or location from a folder name. Conflicts always require review.
"""

from apps.robot.profiles import normalize
from decimal import Decimal, InvalidOperation


URBAN_PLANS = {}
for final, floors, area, page, bedroom in ((1, 8, "22.32", 17, "integrado"), (7, 7, "25.66", 20, "separado"),
                                          (8, 7, "19.57", 21, "integrado"), (9, 7, "16.32", 22, "integrado"),
                                          (10, 7, "16.74", 22, "integrado")):
    for floor in range(1, floors+1):
        URBAN_PLANS[str(floor*100+final)] = {"page": page, "expected_area": area,
            "fields": {"tipo": "flat", "quartos": 1, "tipologia": f"Flat com quarto {bedroom}"},
            "excerpt": f"FLAT {100+final} ao {floors*100+final}; {area} m²; quarto {bedroom}"}


CATALOG = {
    "04:sandro-barros:comercial": {
        "fields": {"cidade": "João Pessoa"},
        "file_id": "1gxhEebYP9FVOlcIOs5-lhaKRT7i8DFFf", "filename": "Book SETAI Sandro Barros.pdf",
        "content_sha256": "35450793195b4529e0ef03e297850a7d8fcf72c32b1cb83d0326d2e025ab1e06",
        "verification_method": "rendered-page-visual-review",
        "excerpts": [{"page": 10, "text": "O SETAI SANDRO BARROS, na orla do bairro do Cabo Branco, em João Pessoa"}],
    },
    "03:urban-prime:comercial": {
        "fields": {"cidade": "João Pessoa", "bairro": "Jardim Oceania"},
        "file_id": "1hMigMzGpNrs01YT7uLPg7aEDAI65T3ai", "filename": "Urban Prime - Book de Vendas.pdf",
        "content_sha256": "e7de5149710861d598bcce1211727765862fe73c00db5231e05d8e58d48ecb19",
        "verification_method": "rendered-page-visual-review",
        "excerpts": [{"page": 4, "text": "No coração do Jardim Oceania. Uma das regiões mais valorizadas e dinâmicas de João Pessoa."},
                     {"page": 23, "text": "Mais um empreendimento: Urbana Construções e Empreendimentos. Empresa do grupo da Construtora Monteiro."}],
        "company_relationships": [{"name": "Urbana Construções e Empreendimentos", "role": "empreendedor"},
                                  {"name": "Construtora Monteiro", "role": "grupo empresarial; não comprova construtora direta"}],
        "unit_rules": URBAN_PLANS,
    },
    "05:moss:comercial": {
        "fields": {"cidade": "João Pessoa", "bairro": "Cabo Branco", "endereco": "Av. Monsenhor Odilon Coutinho"},
        "file_id": "1SgD0mYllMftdiUiTA5CTQIkV15rslMR7", "filename": "[MOSS] icon BOOK.pdf",
        "content_sha256": "ee1315a1a12c97c8a4f28f4a746aaa64dc5cd3bd914dd1d53344b80f0faca52e",
        "excerpts": [
            {"page": 9, "text": "João Pessoa é a cidade onde o sol nasce primeiro [...] no coração de Cabo Branco, que o moss floresce."},
            {"page": 10, "text": "O melhor do Cabo Branco. Localização: Av. Monsenhor Odilon Coutinho"},
            {"page": 12, "text": "Unidades: Studios de 16 a 42 m². Localização: Av. Monsenhor Odilon Coutinho, Cabo Branco"},
        ],
    },
}


def apply_catalog(units, reference):
    entry = CATALOG.get(reference["id"])
    if entry is None:
        return units
    for unit in units:
        additions = dict(entry["fields"])
        plan = entry.get("unit_rules", {}).get(unit.fields.get("unidade", ""))
        if plan:
            try:
                matches = Decimal(str(unit.fields.get("area_informada"))) == Decimal(plan["expected_area"])
            except (ValueError, TypeError, InvalidOperation):
                matches = False
            if matches:
                additions.update(plan["fields"])
                unit.raw["planta_vinculada"] = {**plan, "file_id": entry["file_id"], "content_sha256": entry["content_sha256"]}
            else:
                unit.warnings.append("PLANTA_DIVERGENTE")
        for field, value in additions.items():
            current = unit.fields.get(field)
            if not current:
                unit.fields[field] = value
            elif normalize(current, metadata=True) != normalize(value, metadata=True):
                unit.warnings.append(f"COMPLEMENTO_CONFLITANTE:{field}")
        unit.raw["complemento_referencia"] = {key: value for key, value in entry.items() if key != "unit_rules"}
        unit.warnings = sorted({warning for warning in unit.warnings if not
            (warning.startswith("CAMPO_PENDENTE:") and unit.fields.get(warning.split(":", 1)[1]))})
    return units
