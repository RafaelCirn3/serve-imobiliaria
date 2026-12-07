"""Explicit cells in shared commercial maps; no inferred price scale or stock."""

import re

from .layouts import base_fields, deduplicate, label, money_cell
from .mga import DeveloperTableParser
from .other_sources import area_br, unit_result
from .spatial import spatial_lines


class GetForYouParser(DeveloperTableParser):
    version = "get-for-you-bands-1.0"
    ANCHORS = re.compile(r"\d{3}(?:\s+\d{3})*")
    AREAS = re.compile(r"\d{1,3},\d{2}(?:\s+\d{1,3},\d{2})*")
    VALUES = re.compile(r"VENDID[OA]|RESERVAD[OA]|\d{1,3}(?:\.\d{3})+(?:,\d{2})?")

    def parse(self, pages, context):
        # Bands can continue onto the next page, as already handled for MOSS cards.
        bands, current = [], None
        for page in pages:
            for row, text in enumerate(page.text.splitlines(), 1):
                line = text.strip()
                identities = line.split() if self.ANCHORS.fullmatch(line) else []
                if re.fullmatch(r"(?:LOJA \d{2}\s+)+RESTAURANTE", line):
                    identities = re.findall(r"LOJA \d{2}|RESTAURANTE", line)
                if identities:
                    current = {"identities": identities, "page": page, "row": row, "lines": []}
                    bands.append(current)
                if current:
                    current["lines"].append({"page": page.number, "row": row, "text": line})
        units = []
        for band in bands:
            count = len(band["identities"])
            area_rows, value_rows = [], []
            for evidence in band["lines"][1:]:
                line = evidence["text"]
                if self.AREAS.fullmatch(line) and len(line.split()) == count:
                    area_rows.append(line.split())
                matches = list(self.VALUES.finditer(line))
                if len(matches) == count and not self.VALUES.sub("", line).strip():
                    value_rows.append([m[0] for m in matches])
            for index, identity in enumerate(band["identities"]):
                fields = {**base_fields(context), "unidade": identity, "finalidade": "venda",
                          "tipo": "comercial" if identity.startswith("LOJA ") else "", "valor": None}
                warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "NATUREZA_AREA_PENDENTE", "DISPONIBILIDADE_PENDENTE"]
                if len(area_rows) == 1:
                    fields["area_informada"] = area_br(area_rows[0][index])
                else:
                    warnings.append("ASSOCIACAO_ESPACIAL_AMBIGUA")
                original = value_rows[0][index] if len(value_rows) == 1 else ""
                if original.startswith(("VEND", "RESERV")):
                    warnings.remove("DISPONIBILIDADE_PENDENTE")
                    warnings.append("UNIDADE_NAO_DISPONIVEL")
                else:
                    warnings.extend(["PRECO_TOTAL_PENDENTE", "PRECO_ESCALA_NAO_CONFIRMADA"])
                if len(value_rows) != 1:
                    warnings.append("ASSOCIACAO_ESPACIAL_AMBIGUA")
                units.append(unit_result(fields, {"faixa_documental": band["lines"], "indice_coluna": index,
                    "quantidade_colunas": count, "valor_ou_situacao_original": original,
                    "layout_parser": self.version}, band["page"], band["row"], warnings=warnings))
        return deduplicate(units)


class SharedMapParser(DeveloperTableParser):
    version = "shared-map-cells-1.1"
    # Cell boundaries prevent a price suffix or a fragmented glyph becoming a unit.
    SPECS = {
        "eloy residence": (r"\d{3}", r"\s+(?P<tower>[A-D])", r"\s*(?:\+\s*[\d,]*)?\s*(?:m[²2])?\s*\$\s*", r"\d{1,3},\d"),
        "get running": (r"\d{3}", "", r"\s+", r"\d{3,4}"),
        "get summer": (r"\d{3}", "", r"\s+\$\s*", r"\d{1,3}(?:\.\d{3})*"),
        "get like": (r"[FR]\d{3}", "", r"\s+\$\s*", r"\d{1,3}(?:\.\d{3})*"),
    }

    def parse(self, pages, context):
        project = label(context.get("empreendimento", ""))
        spec = self.SPECS.get(project)
        if spec is None:
            return []
        identity, tower, separator, price = spec
        pattern = re.compile(r"(?<![\w.,])(?P<unit>" + identity + ")" + tower +
            r"\s+(?:(?P<status>V|VENDID[OA]|RESERVAD[OA])\b|(?P<area>\d{1,3},\d{1,2})" +
            separator + r"(?P<price>" + price + r")(?![\w.,]))")
        units = []
        seen = {}
        for page in pages:
            lines = [(line, None) for line in page.text.splitlines()]
            lines += [(line['text'], line) for line in spatial_lines(page.words) if not line['ambiguous']]
            # Parse within a physical text line, never across separate cells/pages.
            for row, (line, geometry) in enumerate(lines, 1):
                for match in pattern.finditer(line):
                    fields = {**base_fields(context), "unidade": match["unit"],
                              "torre": match.groupdict().get("tower") or "",
                              "finalidade": "venda", "tipo": "", "valor": None}
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE",
                                "NATUREZA_AREA_PENDENTE"]
                    if match["area"]:
                        if '+' in match[0]:
                            warnings.append('AREA_COMPOSTA_REQUER_CONFERENCIA')
                        else:
                            fields["area_informada"] = area_br(match["area"])
                        warnings.extend(["PRECO_ESCALA_NAO_CONFIRMADA", "PRECO_TOTAL_PENDENTE"])
                    # A single V without an audited legend is deliberately unresolved.
                    status = match["status"] or ""
                    if status in ("VENDIDO", "VENDIDA", "RESERVADO", "RESERVADA"):
                        warnings.remove("DISPONIBILIDADE_PENDENTE")
                        warnings.append("UNIDADE_NAO_DISPONIVEL")
                    if project == "get like":
                        warnings.append("IDENTIDADE_UNIDADE_PENDENTE")  # tower not proven by textual order
                    raw = {"celula_original": match[0], "linha_original": line,
                        "situacao_original": status, "preco_original": match["price"],
                        "span": list(match.span()), "layout_parser": self.version}
                    if match['area'] and '+' in match[0]:
                        raw['area_composta_original'] = line[match.start('area'):match.start('price')].rstrip('$ ')
                    if geometry:
                        raw['reconstrucao_espacial'] = {'bounds': geometry['bounds'], 'words': geometry['words'],
                                                       'span': list(match.span())}
                    signature = (page.number, fields['unidade'], fields['torre'], fields.get('area_informada'),
                                 status, match['price'])
                    # Equivalent readings of the same physical row are supporting evidence.
                    # Repeated identities on different lines remain duplicates for review.
                    candidates = seen.setdefault(signature, [])
                    if geometry:
                        equivalent = next((u for u in candidates if
                            raw['reconstrucao_espacial'] in [u.raw.get('reconstrucao_espacial'),
                                                           *u.raw.get('suporte_espacial', [])]), None)
                        original = next((u for u in candidates if not u.raw.get('reconstrucao_espacial')
                                         and not u.raw.get('suporte_espacial')), None)
                        if equivalent or original:
                            (equivalent or original).raw.setdefault('suporte_espacial', []).append(raw['reconstrucao_espacial'])
                            continue
                    unit = unit_result(fields, raw, page, row, warnings=warnings)
                    units.append(unit)
                    candidates.append(unit)
        for page in pages:
            if page.method != 'ocr' or project != 'get like':
                continue
            for candidate in compact_get_like_cells(page, context):
                equivalent = next((u for u in units if u.page == candidate.page and not u.raw.get('ocr_token_original')
                    and u.fields == candidate.fields
                    and u.raw.get('situacao_original') == candidate.raw.get('situacao_original')
                    and u.raw.get('preco_original') == candidate.raw.get('preco_original')), None)
                if equivalent:
                    equivalent.raw.setdefault('suporte_ocr_compacto', []).append(candidate.raw['ocr_token_original'])
                else:
                    units.append(candidate)
        return deduplicate(units)


def compact_get_like_cells(page, context):
    """OCR may return an entire grid row as F717VF71826.57S574.

    Accept only a complete partition into known F/R identities and explicit cell
    grammar. Monetary S/$ recognition remains reviewable; never supplies a price.
    """
    pattern = re.compile(r'(?P<unit>[FR]\d{3})(?:(?P<status>V)|'
                         r'(?P<area>\d{1,3}[.,]\d{2})(?P<symbol>[$S])(?P<price>\d{1,3}(?:\.\d{3})*))')
    for row, word in enumerate(page.words, 1):
        compact = re.sub(r'\s+', '', word['text'])
        matches = list(pattern.finditer(compact))
        if not matches or ''.join(m[0] for m in matches) != compact:
            continue
        for match in matches:
            fields = {**base_fields(context), 'unidade': match['unit'], 'torre': '',
                      'finalidade': 'venda', 'tipo': '', 'valor': None}
            warnings = ['LAYOUT_REQUER_HOMOLOGACAO', 'DISPONIBILIDADE_PENDENTE',
                        'NATUREZA_AREA_PENDENTE', 'IDENTIDADE_UNIDADE_PENDENTE']
            if match['area']:
                fields['area_informada'] = area_br(match['area'].replace('.', ','))
                warnings.extend(['PRECO_ESCALA_NAO_CONFIRMADA', 'PRECO_TOTAL_PENDENTE'])
            if match['symbol'] == 'S':
                warnings.append('OCR_CORRECAO_SIMBOLO_MONETARIO')
            yield unit_result(fields, {'ocr_token_original': word, 'celula_original': match[0],
                'situacao_original': match['status'] or '', 'preco_original': match['price'],
                'layout_parser': SharedMapParser.version}, page, row, warnings=warnings)


class GetAwayParser(DeveloperTableParser):
    version = "get-away-cells-1.0"
    CELL = re.compile(r"(?<![\w.,])(?P<unit>[A-V][1-7]?)\s+(?P<area>\d{1,3}(?:,\d{1,2})?)\s+"
                      r"(?P<price>\d{1,3}(?:\.\d{3})+(?:,\d{2})?|VENDID[OA]|RESERVAD[OA])(?![\w.,])")

    def parse(self, pages, context):
        units = []
        for page in pages:
            if not re.search(r"#\s+M2\s+R\$", page.text):
                continue
            for row, line in enumerate(page.text.splitlines(), 1):
                for match in self.CELL.finditer(line):
                    status = match["price"] if match["price"].startswith(("VEND", "RESERV")) else ""
                    fields = {**base_fields(context), "unidade": match["unit"], "tipo": "",
                              "area_informada": area_br(match["area"]), "finalidade": "venda",
                              "valor": None if status else money_cell(match["price"])}
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "NATUREZA_AREA_PENDENTE",
                                "IDENTIDADE_UNIDADE_PENDENTE"]
                    warnings.append("UNIDADE_NAO_DISPONIVEL" if status else "DISPONIBILIDADE_PENDENTE")
                    units.append(unit_result(fields, {"celula_original": match[0], "situacao": status,
                        "linha_original": line, "span": list(match.span()), "layout_parser": self.version},
                        page, row, warnings=warnings))
        return deduplicate(units)


class GetLikeShopsParser(DeveloperTableParser):
    version = "get-like-shops-1.0"
    ROW = re.compile(r"^(?P<unit>L\d{3}|R\d{3}|GYM|CWO)\s+(?P<position>[A-Za-z/]+)\s+"
                     r"(?P<area>\d{1,3},\d{2})\s+R\$\s*(?P<price>\d{1,3}(?:\.\d{3})+(?:,\d{2})?)(?=\s|$)")

    def parse(self, pages, context):
        units = []
        for page in pages:
            heading = label(page.text)
            if not all(token in heading for token in ("get like comercial", "area priv", "investimento", "sinal")):
                continue
            for row, line in enumerate(page.text.splitlines(), 1):
                match = self.ROW.match(line.strip())
                if not match:
                    continue
                fields = {**base_fields(context), "unidade": match["unit"],
                          "tipo": "comercial" if match["unit"].startswith("L") else "",
                          "tipologia": "Loja" if match["unit"].startswith("L") else "",
                          "area_privativa": area_br(match["area"]), "finalidade": "venda",
                          "valor": money_cell(match["price"])}
                # Clipped final letters D/R/V cannot authorize commercial availability.
                units.append(unit_result(fields, {"linha_original": line, "posicao": match["position"],
                    "coluna_preco_total": "Investimento (antes de Sinal)", "layout_parser": self.version},
                    page, row, warnings=["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE"]))
        return deduplicate(units)
