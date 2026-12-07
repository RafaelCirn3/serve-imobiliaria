import copy
from django.test import SimpleTestCase
from .publication_receipts import apply_receipts
from .extraction.coverage import work_queue


class PublicationReceiptTests(SimpleTestCase):
    def source(self):
        return {"code": "05", "tables": 1, "units": 22, "progress": {
            "mapping_status": "verified", "available": 21, "fully_complete": False}}

    def receipt(self):
        return {"source": "05", "content_sha256": "a"*64, "verified": True,
                "public_verified": True, "source_verified": True, "available_count": 21,
                "published_count": 21, "checked_at": "2026-12-06T12:00:00+00:00"}

    def test_verified_version_leaves_work_queue_but_remains_in_mapping_coverage(self):
        sources = [self.source()]
        documents = [{"source": "05", "content_sha256": "a"*64}]
        apply_receipts(sources, documents, [self.receipt()])
        self.assertTrue(sources[0]["progress"]["fully_complete"])
        self.assertTrue(documents[0]["progress"]["publication_approved"])
        queue = work_queue(sources)
        self.assertEqual(queue["fully_complete_sources"], ["05"])
        self.assertEqual(queue["verified_mapping_sources"], ["05"])
        self.assertEqual(queue["completion"], [])

    def test_changed_source_version_partial_publication_and_unverified_public_response_cannot_close(self):
        for reason in ("new-version", "partial", "public-pending", "mapping-pending"):
            source, receipt = self.source(), self.receipt()
            docs = [{"source": "05", "content_sha256": "a"*64}]
            if reason == "new-version":
                docs[0]["content_sha256"] = "b"*64
            elif reason == "partial":
                receipt["published_count"] = 20
            elif reason == "public-pending":
                receipt["public_verified"] = False
            else:
                source["progress"]["mapping_status"] = "pending"
            apply_receipts([source], docs, [receipt])
            self.assertFalse(source["progress"]["fully_complete"], reason)
