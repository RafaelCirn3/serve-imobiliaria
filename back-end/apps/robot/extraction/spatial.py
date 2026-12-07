"""Recover physical text rows without merging neighboring lines or cell glyphs."""

from statistics import median


def spatial_lines(words):
    valid = [w for w in words if str(w.get('text', '')).strip()
             and all(isinstance(w.get(k), (int, float)) for k in ('x0', 'x1', 'top', 'bottom'))
             and w['x1'] > w['x0'] and w['bottom'] > w['top']]
    bands = []
    for word in sorted(valid, key=lambda w: (w['top'], w['x0'])):
        height = word['bottom']-word['top']
        # Anchor is fixed: no chained drift into the row directly underneath.
        if bands and abs(word['top']-bands[-1][0]['top']) <= min(1.5, height*.18):
            bands[-1].append(word)
        else:
            bands.append([word])
    lines = []
    for band in bands:
        ordered = sorted(band, key=lambda w: w['x0'])
        height = median(w['bottom']-w['top'] for w in ordered)
        text, previous, ambiguous = '', None, False
        for word in ordered:
            token = word['text'].strip()
            if previous:
                gap = word['x0']-previous['x1']
                if gap < -.5*min(previous['x1']-previous['x0'], word['x1']-word['x0']):
                    ambiguous = True
                # Contiguous fragmented glyphs form a token. Real cell gaps stay spaces.
                text += '' if gap <= height*.20 else ' '
            text += token
            previous = word
        lines.append({'text': text, 'words': ordered, 'ambiguous': ambiguous,
                      'bounds': [min(w['x0'] for w in ordered), min(w['top'] for w in ordered),
                                 max(w['x1'] for w in ordered), max(w['bottom'] for w in ordered)]})
    return lines
