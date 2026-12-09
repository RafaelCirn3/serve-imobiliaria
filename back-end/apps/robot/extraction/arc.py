"""ARC: anchored room identities and explicit coordinate-aligned price table.

Native floor plans contain hidden overwritten prices, so they never supply stock
or commercial values. Keep their anchors as evidence, separate from table rows.
"""

import re
from decimal import Decimal

from .layouts import base_fields, label
from .mga import DeveloperTableParser
from .other_sources import unit_result


class ArcSpaceParser(DeveloperTableParser):
    version = "arc-space-1.1"

    def parse(self, pages, context):
        records = {}
        for page in pages:
            floor = re.search(r'\bpavimento\s+(\d{1,2})\b', label(page.text))
            for row, word in enumerate(page.words, 1):
                key = label(word['text'])
                direct = re.fullmatch(r'(sala|modulo)\s*(\d{3,4})', key)
                kind, number, evidence = '', '', [word]
                if direct:
                    kind, number = direct.groups()
                elif (re.fullmatch(r'[a-z0-9]+', key) and
                      re.sub(r'\d', '', key) == 'modulo' and
                      re.fullmatch(r'\d{3,4}', re.sub(r'\D', '', key))):
                    # Native overlapping layers can interleave an identifier
                    # and its label (MOD5U02LO). Never decode price glyphs.
                    kind, number = 'modulo', re.sub(r'\D', '', key)
                elif floor and re.fullmatch(r'\d{4}', key) and key[:-2] == floor[1]:
                    height = max(1, word['bottom']-word['top'])
                    center = (word['x0']+word['x1'])/2
                    areas = [w for w in page.words
                             if re.fullmatch(r'\d{1,3}[.,]\d{1,2}\s*m[2²]', w['text'].strip(), re.I)
                             and 0 <= w['top']-word['bottom'] <= height*2
                             and abs((w['x0']+w['x1'])/2-center) <= height*2]
                    if len(areas) == 1:
                        # A floor-plan identity, not a price-table row. The
                        # adjacent area proves the anchor, not its legal nature.
                        kind, number = 'sala', key
                        evidence.append(areas[0])
                elif key in ('sala', 'modulo', 'modul'):
                    height = max(1, word['bottom']-word['top'])
                    center = (word['x0']+word['x1'])/2
                    nearby = []
                    for candidate in page.words:
                        if not re.fullmatch(r'\d{3,4}', candidate['text']):
                            continue
                        vertical = (0 <= candidate['top']-word['bottom'] <= height*2 and
                                    abs((candidate['x0']+candidate['x1'])/2-center) <= height*1.5)
                        horizontal = (abs(candidate['top']-word['top']) <= height*.5 and
                                      0 <= candidate['x0']-word['x1'] <= height*2)
                        if vertical or horizontal:
                            nearby.append(candidate)
                    if len(nearby) == 1:
                        kind, number = key, nearby[0]['text']
                        evidence.append(nearby[0])
                if not number:
                    continue
                unit = records.setdefault(number, unit_result({**base_fields(context), 'unidade': number,
                    'tipo': 'comercial', 'tipologia': 'Sala' if kind == 'sala' else 'Módulo',
                    'finalidade': 'venda', 'valor': None}, {'ancoras': [], 'tabela_precos': []}, page, row,
                    warnings=['LAYOUT_REQUER_HOMOLOGACAO', 'DISPONIBILIDADE_PENDENTE',
                              'NATUREZA_AREA_PENDENTE', 'PRECO_TOTAL_PENDENTE']))
                unit.raw['ancoras'].append({'page': page.number, 'method': page.method, 'words': evidence})
                if page.method == 'ocr' and 'OCR_REQUER_CONFERENCIA' not in unit.warnings:
                    unit.warnings.append('OCR_REQUER_CONFERENCIA')
            self.read_table(page, context, records)
        return list(records.values())

    def read_table(self, page, context, records):
        headers = {label(w['text']): w for w in page.words if label(w['text']) in ('unidade', 'posicao', 'm2', 'valor')}
        if set(headers) != {'unidade', 'posicao', 'm2', 'valor'}:
            return
        header = headers['unidade']
        # Exclude floor plan labels left of the actual UNIDADE column.
        left = header['x0']-max(1, header['bottom']-header['top'])
        for row, anchor in enumerate(page.words, 1):
            if not re.fullmatch(r'\d{4}', anchor['text']) or anchor['x0'] < left or anchor['top'] <= header['bottom']:
                continue
            height = max(1, anchor['bottom']-anchor['top'])
            cells = [w for w in page.words if w['x0'] >= left and abs(w['top']-anchor['top']) <= height*.5]
            prices = [w for w in cells if w['x0'] >= headers['valor']['x0']-height and
                      re.fullmatch(r'R\$\s*\d{1,3}(?:,\d{3})+\.\d{2}', w['text'])]
            areas = [w for w in cells if headers['m2']['x0']-height <= w['x0'] < headers['valor']['x0']-height and
                     re.fullmatch(r'\d{1,3}\.\d{1,2}', w['text'])]
            if len(prices) != 1 or len(areas) != 1:
                continue
            value = str(Decimal(prices[0]['text'].replace('R$', '').replace(',', '').strip()))
            area = str(Decimal(areas[0]['text']).quantize(Decimal('.01')))
            number = anchor['text']
            unit = records.setdefault(number, unit_result({**base_fields(context), 'unidade': number,
                'tipo': 'comercial', 'tipologia': 'Sala', 'finalidade': 'venda', 'valor': None},
                {'ancoras': [], 'tabela_precos': []}, page, row,
                warnings=['LAYOUT_REQUER_HOMOLOGACAO', 'DISPONIBILIDADE_PENDENTE', 'NATUREZA_AREA_PENDENTE']))
            unit.raw['tabela_precos'].append({'page': page.number, 'method': page.method, 'words': cells,
                                             'valor': value, 'area_informada': area, 'currency_format': 'en-US-explicit'})
            variants = {(e['valor'], e['area_informada']) for e in unit.raw['tabela_precos']}
            if len(variants) == 1:
                unit.fields.update(valor=value, area_informada=area)
                unit.warnings = [w for w in unit.warnings if w != 'PRECO_TOTAL_PENDENTE']
            else:
                unit.fields['valor'] = None
                unit.fields.pop('area_informada', None)
                unit.warnings.extend(['PRECO_TOTAL_PENDENTE', 'COMPLEMENTO_CONFLITANTE:valor'])
            if page.method == 'ocr' and 'OCR_REQUER_CONFERENCIA' not in unit.warnings:
                unit.warnings.append('OCR_REQUER_CONFERENCIA')
