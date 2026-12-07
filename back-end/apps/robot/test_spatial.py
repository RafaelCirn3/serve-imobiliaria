from django.test import SimpleTestCase
from .extraction.spatial import spatial_lines
from .extraction.document import ExtractedPage
from .extraction.layouts import SharedTableParser
from .extraction.reporting import reading_quality


def word(text, x, y=10, width=3):
    return dict(text=text, x0=x, x1=x+width, top=y, bottom=y+5, score=.95)


class SpatialTests(SimpleTestCase):
    def test_split_glyphs_rejoin_without_merging_adjacent_rows(self):
        words = [word('F', 0), word('7', 3), word('1', 6), word('8', 9),
                 word('26,57', 20, width=15), word('$', 40), word('574', 50, width=9),
                 word('F', 0, 15.52), word('6', 3, 15.52), word('1', 6, 15.52), word('8', 9, 15.52),
                 word('V', 20, 15.52)]
        lines = spatial_lines(list(reversed(words)))
        self.assertEqual([l['text'] for l in lines], ['F718 26,57 $ 574', 'F618 V'])
        p = ExtractedPage(1, 'ocr', '\n'.join(w['text'] for w in words), words, [], 100, 100)
        units = SharedTableParser().parse([p], {'empreendimento': 'Get Like'})
        self.assertEqual([u.fields['unidade'] for u in units], ['F718', 'F618'])
        self.assertIn('OCR_REQUER_CONFERENCIA', units[0].warnings)
        self.assertIsNone(units[0].fields['valor'])

    def test_overlapping_text_is_not_used_as_new_map_cells(self):
        words = [word('F718', 0, width=15), word('F719', 0, width=15), word('26,57', 20, width=15),
                 word('$', 40), word('574', 50, width=9)]
        self.assertTrue(spatial_lines(words)[0]['ambiguous'])
        p = ExtractedPage(1, 'texto', '', words, [], 100, 100)
        self.assertFalse(SharedTableParser().parse([p], {'empreendimento': 'Get Like'}))
        audit = reading_quality([p.__dict__])[0]
        self.assertEqual(audit['recommended_action'], 'review-overlapping-layer')

    def test_repeated_physical_identity_is_not_hidden_by_spatial_deduplication(self):
        words = []
        for y in (10, 20):
            words.extend([word('F', 0, y), word('7', 3, y), word('1', 6, y), word('8', 9, y), word('V', 20, y)])
        p = ExtractedPage(1, 'texto', '', words, [], 100, 100)
        units = SharedTableParser().parse([p], {'empreendimento': 'Get Like'})
        self.assertEqual(len(units), 2)
        self.assertTrue(all('UNIDADE_DUPLICADA_NO_DOCUMENTO' in u.warnings for u in units))

    def test_original_and_geometry_are_one_reading_of_same_unit(self):
        words = [word('F718', 0, width=12), word('V', 20)]
        p = ExtractedPage(1, 'texto', 'F718 V', words, [], 100, 100)
        units = SharedTableParser().parse([p], {'empreendimento': 'Get Like'})
        self.assertEqual(len(units), 1)
        self.assertTrue(units[0].raw['suporte_espacial'])

    def test_actual_ocr_compact_row_is_partitioned_and_uncertainty_preserved(self):
        # RapidOCR output on a rendered crop of the real F717/F718 row.
        words = [word('F717VF71826.57S574', 0, width=100)]
        p = ExtractedPage(1, 'ocr', words[0]['text'], words, [], 120, 30)
        units = SharedTableParser().parse([p], {'empreendimento': 'Get Like'})
        self.assertEqual([u.fields['unidade'] for u in units], ['F717', 'F718'])
        self.assertEqual(units[1].fields['area_informada'], '26.57')
        self.assertEqual(units[1].raw['preco_original'], '574')
        self.assertIsNone(units[1].fields['valor'])
        self.assertIn('OCR_CORRECAO_SIMBOLO_MONETARIO', units[1].warnings)
        self.assertIn('OCR_REQUER_CONFERENCIA', units[1].warnings)

    def test_compact_ocr_requires_complete_token_and_does_not_apply_to_native_text(self):
        for method, token in [('ocr', 'PREFIXF71826.57S574'), ('texto', 'F71826.57S574')]:
            p = ExtractedPage(1, method, token, [word(token, 0, width=100)], [], 120, 30)
            self.assertFalse(SharedTableParser().parse([p], {'empreendimento': 'Get Like'}))
