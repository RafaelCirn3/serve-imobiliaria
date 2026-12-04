"""Stable internal references. Folder origin never proves a project's developer."""

import re
from apps.robot.profile_defaults import PROFILES
from apps.robot.profiles import normalize
from apps.robot.sources import DEFAULT_SOURCES


# Exact aliases only; these names identify a project, not a responsible company.
ALIASES = {
    "04": {"vita monteiro": "Vita Manaíra"},
    "07": {"tf conect": "TF Connect Residence", "tf connect": "TF Connect Residence",
           "tf breezy 3 ruas": "TF Breezy 3 Ruas", "tf essenza": "TF Essenza Residence",
           "tf ville design": "TF Ville Design Residence", "tf jardins 3 ruas": "TF Jardins 3 Ruas",
           "tf jardins": "TF Jardins 3 Ruas",
           "tf vivant 2": "TF Vivant 2 Residence"},
    "10": {"flow": "Flow One", "ceety": "Ceety Miramar", "tekoa": "Tekoá"},
    "13": {"gold hotel tambau": "Gold Hotel Tambaú"},
    "14": {"gold hotel bessa": "Gold Hotel Bessa"},
}

SOURCE_LAYOUTS = {
    "BASE-01": "alliance", "BASE-02": "mga", "01": "arc-pending",
    "02": "drx", "03": "urban-prime", "04": "piramide",
    "05": "moss-dwv", "06": "shared", "07": "tf",
    "08": "brascon-avulsos", "09": "elevare", "10": "bauten",
    "11": "media-only", "12": "holanda-avulsos", "13": "holanda-hotel",
    "14": "holanda-hotel",
}


def reference_for(source_folder_id, filename, context):
    profile = next((p for (_, folder), p in zip(DEFAULT_SOURCES, PROFILES)
                    if folder == source_folder_id), None)
    code = profile["code"] if profile else "BASE-02"
    original = context.get("empreendimento", "")
    canonical = ALIASES.get(code, {}).get(normalize(original, metadata=True), original)
    filename_key = normalize(filename, metadata=True)
    filename_names = {
        "terreno praia bela pdf": "Terreno Praia Bela",
        "imoveis intermares venda pdf": "Pirâmide Intermares",
        "imoveis intermares aluguel pdf": "Pirâmide Intermares",
    }
    matched_by = "context" if canonical else "unresolved"
    if code == "04" and not canonical and filename_key in filename_names:
        canonical, matched_by = filename_names[filename_key], "exact-filename"
    name = normalize(canonical, metadata=True).replace(" ", "-") or "nao-identificado"
    variant = "comercial"
    if code == "10" and normalize(canonical, metadata=True) == "tekoa":
        variant = "casas" if "casas" in filename_key else "apartamentos"
    if code == "04" and "intermares" in filename_key:
        variant = "locacao" if "aluguel" in filename_key else "venda"
    if code == "06" and "torre" in filename_key and name == "eloy-residence":
        # Keep financing tables distinct from the graphical sales map.
        tower = re.search(r"torre\s+([a-z])\b", filename_key)
        variant = "financiamento-torre-" + tower.group(1) if tower else "financiamento-torre-pendente"
    elif code == "06" and name == "get-like":
        variant = "lojas" if "lojas" in filename_key else "torres-a-b"
    layout = SOURCE_LAYOUTS[code]
    if code == "06" and normalize(canonical, metadata=True) == "raveo":
        layout = "raveo-map"
    elif code in ("06", "09") and normalize(canonical, metadata=True) == "elevare":
        layout = "elevare"
    elif code == "06" and name == "eloy-residence" and variant.startswith("financiamento"):
        layout = "eloy-financing"
    elif code == "06" and name == "avulsos-construtora-tropical":
        layout = "tropical-avulsos"
    elif code == "04":
        layout = "piramide-" + name
    elif code == "02" and "sonatto" in name:
        layout = "drx-sonatto-promotion"
    return {"id": f"{code}:{name}:{variant}", "source_code": code,
            "source_folder_id": source_folder_id, "original_name": original,
            "canonical_name": canonical, "layout": layout, "variant": variant,
            "identity_pending": not bool(canonical), "matched_by": matched_by,
            "developer_rule": "evidence-per-project", "media_rule":
            "manual" if code == "11" else "none" if code == "12" else "project-and-unit"}
