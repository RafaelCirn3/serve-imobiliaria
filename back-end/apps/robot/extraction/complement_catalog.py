"""Project complements transcribed from inspected original document excerpts.

These are scoped to an exact source/reference. They do not inherit corporate
headquarters or location from a folder name. Conflicts always require review.
"""

from apps.robot.profiles import normalize


CATALOG = {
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
        for field, value in entry["fields"].items():
            current = unit.fields.get(field)
            if not current:
                unit.fields[field] = value
            elif normalize(current, metadata=True) != normalize(value, metadata=True):
                unit.warnings.append(f"COMPLEMENTO_CONFLITANTE:{field}")
        unit.raw["complemento_referencia"] = entry
        unit.warnings = sorted({warning for warning in unit.warnings if not
            (warning.startswith("CAMPO_PENDENTE:") and unit.fields.get(warning.split(":", 1)[1]))})
    return units
