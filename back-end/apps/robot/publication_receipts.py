"""Version-bound publication closure from current administrative/public checks."""

from django.utils import timezone
from .publication_readiness import evaluate, identity
from .extraction.coverage import document_progress


def reconcile(result, remote_rows, media_review, *, source_verified, public_verified):
    progress = document_progress(result)
    lookup = {}
    for row in remote_rows:
        lookup.setdefault(identity(row), []).append(row)
    items, excluded = [], []
    for unit in result["units"]:
        if str(unit["raw"].get("situacao", "")).casefold() != "disponível":
            excluded.append({"unit": unit["fields"].get("unidade"), "status": unit["raw"].get("situacao", "")})
            continue
        matches = lookup.get(identity(unit["fields"]), [])
        row = matches[0] if len(matches) == 1 else None
        audit = evaluate(unit, row, source_verified=source_verified, media_review=media_review,
                         current_admin=True, allowed_statuses=("publicado",))
        items.append({"unit": unit["fields"].get("unidade"), "id": row["id"] if row else None,
                      "verified": audit["eligible"], "issues": audit["issues"]})
    verified = (progress["verified"] and bool(items) and source_verified and public_verified
                and progress["availability_unknown"] == 0 and all(item["verified"] for item in items))
    return {"source": result["reference"]["source_code"], "content_sha256": result["content_sha256"],
            "checked_at": timezone.now().isoformat(), "scope": "source-version-and-production-at-check-time",
            "verified": verified, "public_verified": public_verified, "source_verified": source_verified,
            "available_count": len(items), "published_count": sum(item["verified"] for item in items),
            "items": items, "excluded": excluded}


def apply_receipts(sources, documents, receipts):
    for source in sources:
        progress = source.get("progress", {})
        if progress.get("mapping_status") != "verified":
            continue
        rows = [row for row in documents if row["source"] == source["code"]]
        matches = [receipt for receipt in receipts if receipt.get("source") == source["code"] and receipt.get("verified") is True
                   and receipt.get("public_verified") is True and receipt.get("source_verified") is True]
        lookup = {receipt["content_sha256"]: receipt for receipt in matches}
        if not rows or not all(row.get("content_sha256") in lookup for row in rows):
            continue
        unique = {row["content_sha256"] for row in rows}
        published = sum(lookup[digest]["published_count"] for digest in unique)
        available = sum(lookup[digest]["available_count"] for digest in unique)
        if available <= 0 or available != published or available != progress.get("available"):
            continue
        progress.update(fully_complete=True, next_queue="monitor-source-changes", published_available=published,
                        commercial_approved=True, images_approved=True, publication_approved=True,
                        closure_scope="audited-version-snapshot", closure_checked_at=max(lookup[digest]["checked_at"] for digest in unique))
        for row in rows:
            row.setdefault("progress", {}).update(commercial_approved=True, images_approved=True, publication_approved=True,
                                                  approved_scope="available-offers-only",
                                                  closure_checked_at=lookup[row["content_sha256"]]["checked_at"])
