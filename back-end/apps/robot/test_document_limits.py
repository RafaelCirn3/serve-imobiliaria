"""Larger PDFs retain format-specific caps and safe cache boundaries."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase

from .extraction.document import DocumentExtractor, ExtractionError


class DocumentLimitTests(SimpleTestCase):
    def test_pdf_can_exceed_general_limit_and_cached_pages_are_reused(self):
        fixture = Path(__file__).parent / 'fixtures/mga/avulsos-novembro-2026.pdf'
        content = fixture.read_bytes()
        with TemporaryDirectory() as directory, \
                patch('apps.robot.extraction.document.MAX_BYTES', len(content)-1), \
                patch('apps.robot.extraction.document.MAX_PDF_BYTES', len(content)+1):
            extractor = DocumentExtractor(cache_dir=directory)
            first = extractor.extract(content, 'table.pdf', allow_ocr=False)
            self.assertTrue(first)
            with patch('pdfplumber.open', side_effect=AssertionError('cache must avoid PDF parsing')):
                self.assertEqual(extractor.extract(content, 'table.pdf', allow_ocr=False), first)
            with self.assertRaises(ExtractionError):
                extractor.extract(b'x' * len(content), 'table.xlsx')
        with patch('apps.robot.extraction.document.MAX_PDF_BYTES', len(content)-1):
            with self.assertRaises(ExtractionError):
                DocumentExtractor().extract(content, 'table.pdf', allow_ocr=False)

    def test_pdf_page_limit_still_applies_to_larger_pdf(self):
        from unittest.mock import MagicMock
        pdf = MagicMock()
        pdf.__enter__.return_value.pages = [None] * 41
        with patch('pdfplumber.open', return_value=pdf):
            with self.assertRaisesMessage(ExtractionError, '40'):
                DocumentExtractor().extract(b'%PDF-1.4', 'table.pdf', allow_ocr=False)
