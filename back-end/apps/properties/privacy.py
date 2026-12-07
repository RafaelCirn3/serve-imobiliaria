"""Keep commercial identities out of customer-facing property text."""

import re


# Imported material can name a developer without filling the property's
# developer field. These aliases also cover existing listings.
COMMERCIAL_NAMES = (
    "Alliance", "MGA Construções", "MGA", "Tropical", "Brascon",
    "Lavie Construtora", "Lavie", "Space Incorporadora", "DRX",
    "Icon", "TF Construtora", "Bauten", "Holanda", "Dion",
    "Setai", "Sandro Barros", "Grupo GP Exclusive", "Grupo Pirâmide",
    "Urbana Construções e Empreendimentos", "Construtora Monteiro",
)


def commercial_aliases(properties):
    names = set(COMMERCIAL_NAMES)
    for property in properties:
        for value in (property.construtora, property.origem_comercial):
            names.update(part.strip() for part in re.split(r"\s*/\s*", value or "") if part.strip())
    return sorted(names, key=len, reverse=True)


def public_text(value, aliases):
    if not isinstance(value, str):
        return value
    for name in aliases:
        value = re.sub(r"(?<!\w)" + re.escape(name) + r"(?!\w)", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\(\s*\)", "", value)
    value = re.sub(r"\s+,", ",", value)
    value = re.sub(r",\s*(?=\()", " ", value)
    value = re.sub(r",\s*(?=[,.)]|$)", "", value)
    value = re.sub(r"[ \t]{2,}", " ", value)
    return value.strip(" -–—/·,;: ")
