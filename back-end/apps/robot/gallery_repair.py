"""Keep reviewed common areas and replace only unsuitable robot-imported images."""

import hashlib
import random


def category(photo):
    return photo.get("categoria") or {"Fachada": "fachada", "Área de lazer": "lazer", "Ambientes internos": "internos"}.get(photo.get("legenda"), "")


def signature(record):
    return sorted(tuple(str(photo.get(key, "")) for key in ("id", "imagem", "legenda", "ordem", "imagem_capa", "categoria"))
                  for photo in record.get("imagens", []))


def plan_common_gallery(record, review):
    photos = sorted(record.get("imagens", []), key=lambda p: (p.get("ordem", 0), p["id"]))
    if any(photo.get("categoria") for photo in photos):
        return {"eligible": False, "reason": "GALERIA_COM_CATEGORIAS_EXIGE_REVISAO_ESPECIFICA"}
    def approved(photo):
        item = review.get(str(photo["id"]), {})
        return item.get("approved") is True and item.get("url") == photo["imagem"] and item.get("scope") == "project-common-areas" and item.get("project") == record.get("empreendimento")
    facades = [photo for photo in photos if category(photo) == "fachada" and approved(photo)][:2]
    if len(facades) != 2:
        return {"eligible": False, "reason": "FACHADAS_PENDENTES"}
    selected, hashes = facades[:], {review[str(photo["id"])]["sha256"] for photo in facades}
    for photo in photos:
        if category(photo) == "lazer" and approved(photo) and review[str(photo["id"])]["sha256"] not in hashes and len(selected) < 6:
            selected.append(photo)
            hashes.add(review[str(photo["id"])]["sha256"])
    spare = [photo for photo in photos if photo["id"] not in {p["id"] for p in selected}]
    pool = list({item["sha256"]: item for item in review.values() if item.get("approved") is True
                 and item.get("scope") == "project-common-areas" and item.get("project") == record.get("empreendimento") and item.get("caption") == "Área de lazer"}.values())
    random.Random(int(hashlib.sha256(str(record["id"]).encode()).hexdigest()[:16], 16)).shuffle(pool)
    replacements = []
    for asset in pool:
        if len(selected) == 6:
            break
        if asset["sha256"] in hashes or not spare:
            continue
        photo = spare.pop(0)
        replacements.append({"photo_id": photo["id"], "asset": asset})
        selected.append(photo)
        hashes.add(asset["sha256"])
    if len(selected) != 6:
        return {"eligible": False, "reason": "ACERVO_COMUM_INSUFICIENTE"}
    return {"eligible": True, "selected": [photo["id"] for photo in selected],
            "replacements": replacements, "remove": [photo["id"] for photo in spare]}
