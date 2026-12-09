"""Independent, content-pinned censuses; parser output never defines its own 100%."""

from collections import Counter
from decimal import Decimal, InvalidOperation


# Transcribed from the original commercial PDFs, including unavailable offers.
# A different file version must receive a new census; totals are never inherited.
CENSUSES = {
    "388650267c078956c36e4cef21eb2c29b977f4c68a1210e313713bfba83ebade": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "identities": ["108", "110", "111", "204", "205", "207", "301", "304", "305", "306", "307", "314", "408", "506", "513", "612"],
    },
    "377afda4aad9d6c01410529479fb1d4945c1bd287de8278084486dde005efc09": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "declared_available": 8, "declared_unavailable": 0,
        "identities": ["115", "119", "309", "403", "515", "516", "609", "611"],
    },
    "20a213addd7d4c2a610655b4fa43aca535961b27ea5b02d890caf501a05177f9": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "identities": ["101", "108", "509", "510"],
    },
    "8fc0f86e68a6271fa2e0564dccfd14cbe2b3c095cbfa936b759363f3a2ceac78": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "identities": ["L01", "L02", "L03", "101", "102", "103", "104", "105", "106", "107", "108", "109", "110", "111", "112", "114", "126",
                       "205", "206", "207", "208", "209", "210", "211", "212", "215", "216", "217", "221", "225",
                       "304", "305", "306", "307", "308", "309", "310", "311", "312", "314", "315", "317", "318", "319", "320", "325",
                       "407", "413", "414", "417", "501", "503", "508", "509", "512", "515", "517", "518", "521", "522", "711",
                       "803", "806", "808", "809", "901", "902", "903", "904", "906", "909", "910", "1003", "1004", "1007", "1008", "1104", "1105"],
    },
    "4c30c0826fc268b660812b1a4cd0356dde57045799ed5be96776153158a6a0fa": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "declared_available": 1, "declared_unavailable": 0, "identities": ["HYDE 09"],
    },
    "6e5bc75bfbe3cab9599a699254c5fae465df02c308b2acc84f228a88791577ca": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "declared_available": 2, "declared_unavailable": 0, "identities": ["116 - LOJA", "214"],
    },
    "599003d9dff9e4848e195bae2358a6426c36a797a0fb3699be88c0b9f9c52786": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "declared_available": 9, "declared_unavailable": 0,
        "identities": ["102", "202", "302", "402", "601", "701", "904", "1002", "1101"],
    },
    "ddfe99d4ad02ba6a3a3532c72771a60abe54bdf77af6d1a5bde9a671ed10c2fd": {
        "source": "02", "method": "visual-original-pdf-row-census-2026-12-07", "pages": [1],
        "declared_available": 4, "declared_unavailable": 0, "identities": ["105", "311", "313", "408"],
    },
    "16c0ebd66d380973218c852251d2d6168029f5f1032b9654d3229e219a1dfd00": {
        "source": "05", "method": "native-lines-and-declared-totals", "pages": [1, 2, 3, 4],
        "declared_available": 21, "declared_unavailable": 1,
        "identities": ["103", "104", "108", "205", "208", "301", "303", "304", "305", "308", "401", "405",
                       "409", "804", "904", "910", "1001", "1002", "1003", "1004", "1009", "1010"],
    },
    "19c7df7a764fbfc372530906c5f54692ada832ee169998549289c9c9c32f8d2b": {
        "source": "12", "method": "card-by-card-including-exchange-only", "pages": [1, 2, 3],
        "identities": ["garagem 01", "301", "618", "805", "19 quadra B", "05 quadra 60",
                       "permuta-area-5000.37", "permuta-area-8067.49"],
    },
    "7638866249e2dafccd0de32b411a22c2bf8c24fa88e0ec39304ff5f5d1466c43": {
        "source": "08", "method": "four-cards-five-explicit-units", "pages": [1, 2],
        "identities": ["109", "601", "603", "G2", "229"],
    },
    "6aa9db610831bf4ca2a1d067a7dcac9e2fbc80992519c252dc94ba3118c922b3": {
        "source": "03", "method": "native-price-lines", "pages": [1],
        "identities": ["107", "207", "407", "408", "410", "507", "509", "510", "601", "607", "610", "701", "710"],
    },
}


def positive(value):
    try:
        number = Decimal(str(value))
        return number.is_finite() and number > 0
    except (ValueError, InvalidOperation, TypeError):
        return False


def fields_complete(unit):
    fields = unit["fields"]
    return all(fields.get(key) for key in ("empreendimento", "unidade", "tipo", "finalidade", "cidade", "bairro")) and positive(fields.get("valor")) and (
        positive(fields.get("area_total")) or positive(fields.get("area_privativa")))


def document_progress(result):
    units = result["units"]
    census = CENSUSES.get(result["content_sha256"])
    if census and census["source"] != result.get("reference", {}).get("source_code"):
        census = None
    actual = Counter(str(unit["raw"].get("census_identity") or unit["fields"].get("unidade", "")).strip() for unit in units)
    expected = Counter(census["identities"]) if census else None
    missing = sorted((expected - actual).elements()) if expected is not None else []
    unexpected = sorted((actual - expected).elements()) if expected is not None else []
    matched = sum((actual & expected).values()) if expected is not None else None
    available = [unit for unit in units if str(unit["raw"].get("situacao", "")).casefold() == "disponível"]
    unavailable = [unit for unit in units if str(unit["raw"].get("situacao", "")).casefold() in ("reservado", "vendido", "indisponível", "bloqueado")]
    count_mismatch = bool(census and (
        "declared_available" in census and len(available) != census["declared_available"] or
        "declared_unavailable" in census and len(unavailable) != census["declared_unavailable"]))
    pages = {page["number"] for page in result.get("pages", [])}
    missing_pages = sorted(set(census["pages"]) - pages) if census else []
    complete = census is not None and not missing and not unexpected and not count_mismatch and not missing_pages
    return {"scope": "offers-in-this-document-version", "verified": complete,
            "expected_offers": len(census["identities"]) if census else None,
            "matched_offers": matched, "percent": round(100 * matched / len(census["identities"]), 2) if census and not unexpected and not count_mismatch and not missing_pages else None,
            "missing": missing, "unexpected": unexpected, "declared_status_count_mismatch": count_mismatch,
            "missing_pages": missing_pages,
            "census": census, "fields_complete": sum(fields_complete(unit) for unit in units),
            "available": len(available), "available_fields_complete": sum(fields_complete(unit) for unit in available),
            "unavailable": len(unavailable), "availability_unknown": len(units) - len(available) - len(unavailable),
            "commercial_approved": False, "images_approved": False, "publication_approved": False}


def source_progress(summary, documents):
    progress = [row.get("progress", {}) for row in documents]
    covered = [value for value in progress if value.get("expected_offers") is not None]
    all_known = len(covered) == summary.get("tables", 0) and len(documents) == summary.get("tables", 0)
    verified = bool(documents) and all_known and all(value.get("verified") for value in progress) and not summary.get("failed_documents")
    clean_counts = all(not value.get("unexpected") and not value.get("declared_status_count_mismatch") and not value.get("missing_pages") for value in covered)
    return {"mapping_status": "verified" if verified else "not-applicable" if summary.get("tables") == 0 else "pending",
            "mapping_percent": round(100 * sum(p["matched_offers"] for p in covered) / sum(p["expected_offers"] for p in covered), 2) if covered and all_known and clean_counts else None,
            "documents_with_census": len(covered), "fields_complete": sum(p.get("fields_complete", 0) for p in progress),
            "available": sum(p.get("available", 0) for p in progress),
            "available_fields_complete": sum(p.get("available_fields_complete", 0) for p in progress),
            "next_queue": "media-only" if summary.get("tables") == 0 else "commercial-and-media" if verified else "parser-and-census",
            "fully_complete": False}


def work_queue(sources):
    """Finish small complete sources first; keep mapping and enrichment separate."""
    mapping, completion, media = [], [], []
    for source in sources:
        progress = source.get("progress", {})
        if progress.get("fully_complete"):
            continue
        item = {"source": source["code"], "documents": source.get("tables", 0),
                "candidates": source.get("units", 0)}
        if progress.get("mapping_status") == "not-applicable":
            media.append({**item, "task": "associate-complementary-media"})
        elif progress.get("mapping_status") == "verified":
            gap = max(0, source.get("units", 0) - progress.get("fields_complete", 0))
            # Unavailable offers remain catalogued, without demanding an invented price.
            if progress.get("available") and progress.get("available_fields_complete") == progress["available"]:
                gap = 0
            completion.append({**item, "field_gaps": gap, "task": "commercial-validity-and-media" if gap == 0 else "complete-evidenced-fields",
                               "priority_score": gap + source.get("tables", 0)})
        else:
            score = (source.get("tables", 1) * 3 + source.get("zero_unit_documents", 0) * 5
                     + source.get("failed_documents", 0) * 20)
            mapping.append({**item, "task": "independent-census-and-layout-review", "priority_score": score})
    key = lambda item: (item["priority_score"], item["candidates"], item["source"])
    return {"strategy": "finish-one-source-before-opening-another", "completion": sorted(completion, key=key),
            "mapping": sorted(mapping, key=key), "media_only": media,
            "verified_mapping_sources": [source["code"] for source in sources if source.get("progress", {}).get("mapping_status") == "verified"],
            "fully_complete_sources": [source["code"] for source in sources if source.get("progress", {}).get("fully_complete")]}
