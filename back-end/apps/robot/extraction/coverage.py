"""Independent, content-pinned censuses; parser output never defines its own 100%."""

from collections import Counter
from decimal import Decimal, InvalidOperation


# Transcribed from the original commercial PDFs, including unavailable offers.
# A different file version must receive a new census; totals are never inherited.
CENSUSES = {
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
    complete = census is not None and not missing and not unexpected and not count_mismatch
    return {"scope": "offers-in-this-document-version", "verified": complete,
            "expected_offers": len(census["identities"]) if census else None,
            "matched_offers": matched, "percent": round(100 * matched / len(census["identities"]), 2) if census else None,
            "missing": missing, "unexpected": unexpected, "declared_status_count_mismatch": count_mismatch,
            "census": census, "fields_complete": sum(fields_complete(unit) for unit in units),
            "available": len(available), "available_fields_complete": sum(fields_complete(unit) for unit in available),
            "unavailable": len(unavailable), "availability_unknown": len(units) - len(available) - len(unavailable),
            "commercial_approved": False, "images_approved": False, "publication_approved": False}


def source_progress(summary, documents):
    progress = [row.get("progress", {}) for row in documents]
    covered = [value for value in progress if value.get("expected_offers") is not None]
    all_known = len(covered) == summary.get("tables", 0) and len(documents) == summary.get("tables", 0)
    verified = bool(documents) and all_known and all(value.get("verified") for value in progress) and not summary.get("failed_documents")
    return {"mapping_status": "verified" if verified else "not-applicable" if summary.get("tables") == 0 else "pending",
            "mapping_percent": round(100 * sum(p["matched_offers"] for p in covered) / sum(p["expected_offers"] for p in covered), 2) if covered and all_known else None,
            "documents_with_census": len(covered), "fields_complete": sum(p.get("fields_complete", 0) for p in progress),
            "available": sum(p.get("available", 0) for p in progress),
            "available_fields_complete": sum(p.get("available_fields_complete", 0) for p in progress),
            "next_queue": "commercial-and-media" if verified else "parser-and-census",
            "fully_complete": False}
