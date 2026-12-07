"""Local audit summaries; no approval, publication or automatic deduplication."""

from collections import Counter, defaultdict
from apps.robot.profiles import normalize
from .coverage import document_progress
from .spatial import spatial_lines


def audit_result(result):
    warnings = Counter()
    pending = 0
    for unit in result["units"]:
        reasons = set(result["warnings"]) | set(unit["warnings"])
        if not unit["fields"].get("valor"):
            reasons.add("PRECO_TOTAL_PENDENTE")
        warnings.update(reasons)
        pending += bool(reasons)
    return {"pending_units": pending, "warning_counts": dict(sorted(warnings.items())),
            "zero_units": not result["units"], "reference": result.get("reference", {}),
            "content_sha256": result["content_sha256"],
            "table_reading": reading_quality(result.get('pages', [])),
            "progress": document_progress(result)}


def reading_quality(pages):
    rows = []
    for page in pages:
        words = page.get('words', [])
        lines = spatial_lines(words)
        low = sum(w.get('score', 1) < .8 for w in words)
        fragmented = sum(len(w.get('text', '')) == 1 for w in words)
        rows.append({'page': page['number'], 'method': page['method'], 'words': len(words),
                     'physical_rows': len(lines), 'overlapping_rows': sum(l['ambiguous'] for l in lines),
                     'low_confidence_words': low, 'fragmented_words': fragmented,
                     'needs_review': bool(low or any(l['ambiguous'] for l in lines)),
                     'recommended_action': 'review-ocr' if low else 'review-overlapping-layer' if any(l['ambiguous'] for l in lines)
                     else 'reconstruct-glyphs' if len(words) and fragmented/len(words) > .25 else 'none'})
    return rows


def possible_duplicates(results):
    groups = defaultdict(list)
    for source, file_id, result in results:
        for index, unit in enumerate(result["units"], 1):
            fields = unit["fields"]
            identity = [fields.get(key, "") for key in
                        ("empreendimento", "cidade", "torre", "unidade", "tipo", "finalidade")]
            if not fields.get("empreendimento") or not fields.get("unidade"):
                continue
            groups[tuple(normalize(value, metadata=True) for value in identity)].append({
                "source": source, "file_id": file_id, "candidate_index": index,
                "reference_id": result.get("reference", {}).get("id", ""),
                "price": fields.get("valor"), "content_sha256": result["content_sha256"]})
    return [{"identity": list(identity), "occurrences": values,
             "price_conflict": len({value["price"] for value in values if value["price"]}) > 1,
             "decision": "REVIEW_ONLY"} for identity, values in sorted(groups.items())
            if len({value["source"] for value in values}) > 1]


def reference_catalog(results):
    references = {}
    for source, file_id, result in results:
        reference = result["reference"]
        entry = references.setdefault(reference["id"], {**reference, "documents": [], "units": 0,
                                                        "pending_units": 0})
        entry["documents"].append({"file_id": file_id, "filename": result["filename"],
                                   "original_project": reference["original_name"],
                                   "layout_parsers": sorted({unit["raw"].get("layout_parser", result["parser_version"]) for unit in result["units"]}),
                                   "parser": result["parser_version"], "units": len(result["units"])})
        entry["units"] += len(result["units"])
        entry["pending_units"] += audit_result(result)["pending_units"]
    return [references[key] for key in sorted(references)]
