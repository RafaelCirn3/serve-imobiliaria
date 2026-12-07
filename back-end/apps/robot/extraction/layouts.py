"""Layout-specific readers. Uncertain values remain explicit review blockers."""

import re
from collections import defaultdict

from apps.robot.profiles import normalize
from .mga import DeveloperTableParser, MGATableParser, decimal_br, text
from .other_sources import GenericTableParser, area_br, unit_result


def label(value):
    # Profile normalization strips enumerated prefixes; cell values must retain them.
    if not text(value):
        return ""
    return normalize("value " + text(value), metadata=True).removeprefix("value ")


def money_cell(value):
    """Parse a complete price cell, never a substring or a financing column."""
    compact = re.sub(r"\s+", "", str(value or "")).strip("-")
    compact = re.sub(r"^R\$", "", compact, flags=re.I)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", compact):
        return str(int(compact.replace(".", ""))) + ".00"
    return decimal_br(compact)


def base_fields(context):
    return {key: context.get(key, "") for key in
            ("empreendimento", "cidade", "bairro", "endereco", "construtora", "origem_comercial")}


def room_fields(description):
    data = {}
    normalized = label(description)
    rooms = re.search(r"\b(\d+)\s*(?:quartos?|qts?|qto)\b", normalized)
    suites = re.search(r"\b(\d+)\s*suites?\b", normalized)
    if rooms:
        data["quartos"] = int(rooms.group(1))
    bathrooms = re.search(r"\b(\d+)\s*banheiros?\b", normalized)
    if bathrooms:
        data['banheiros'] = int(bathrooms.group(1))
    if suites:
        data["suites"] = int(suites.group(1))
    elif re.search(r"\b(?:com|uma|1) suite\b", normalized):
        data["suites"] = 1
    if "sem vaga" in normalized:
        data["vagas"] = 0
    else:
        parking = re.search(r"\b(\d+)\s*(?:uma\s*)?vagas?\b", normalized)
        if parking:
            data["vagas"] = int(parking.group(1))
    return data


def status_warnings(status):
    if not label(status):
        return ["DISPONIBILIDADE_PENDENTE"]
    if label(status) == "disponivel":
        return []
    if re.fullmatch(r"(?:vendid[oa]|reservad[oa]|bloquead[oa]|indisponivel|alugad[oa])", label(status)):
        return ["UNIDADE_NAO_DISPONIVEL"]
    return ["DISPONIBILIDADE_PENDENTE"]


def deduplicate(units):
    groups = defaultdict(list)
    for unit in units:
        fields = unit.fields
        if not fields.get("empreendimento") or not fields.get("unidade"):
            continue
        groups[(fields.get("empreendimento"), fields.get("torre", ""), fields.get("unidade"),
                fields.get("finalidade"))].append(unit)
    for group in groups.values():
        if len(group) > 1:
            for unit in group:
                unit.warnings = sorted(set([*unit.warnings, "UNIDADE_DUPLICADA_NO_DOCUMENTO"]))
    return units


class TFTableParser(DeveloperTableParser):
    version = "tf-1.0"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for table in page.tables:
                if not table or label(table[0][0]) not in ("apt", "n o", "n"):
                    continue
                if "andar" not in [label(cell) for cell in table[0]]:
                    continue
                records = []
                for row, cells in enumerate(table[1:], 2):
                    cells = list(cells)
                    if re.fullmatch(r"\d{1,5}(?:-[A-Za-z])?", text(cells[0])):
                        records.append([row, cells])
                    elif not any(text(c) for c in cells[:2]) and records:
                        # PDF continuation cells belong to the preceding explicit unit.
                        previous = records[-1][1]
                        for index, value in enumerate(cells):
                            if text(value):
                                previous[index] = text(previous[index]) + " " + text(value)
                for row, cells in records:
                    if len(cells) < 5:
                        continue
                    number, floor, position, description, raw_price = map(text, cells[:5])
                    price = money_cell(raw_price)
                    fields = {**base_fields(context), "unidade": number, "andar": floor,
                              "tipologia": description, "valor": price, "finalidade": "venda",
                              "tipo": "cobertura" if "cobertura" in label(description) else "apartamento",
                              **room_fields(description)}
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE"]
                    if "vend" in label(" ".join(cells[:5])):
                        warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "UNIDADE_NAO_DISPONIVEL"]
                    if not price:
                        warnings.append("PRECO_TOTAL_PENDENTE" if "vend" in label(raw_price) else "PRECO_TOTAL_INVALIDO")
                    areas = re.findall(r"(\d+(?:,\d+)?)\s*m[²2]", description, re.I)
                    if len(areas) == 1:
                        fields["area_informada"] = area_br(areas[0])
                    if areas:
                        warnings.append("NATUREZA_AREA_PENDENTE")
                    if len(areas) > 1:
                        warnings.append("AREA_COMPOSTA_REQUER_CONFERENCIA")
                    if "rotativa" in label(description) or "vaga moto" in label(description):
                        warnings.append("VAGA_ROTATIVA_OU_NAO_NUMERICA")
                    results.append(unit_result(fields, {"celulas": cells, "posicao": position,
                        "areas_originais": areas, "coluna_preco_total": "VALOR R$/TOTAL R$"}, page, row, warnings=warnings))
            if not page.tables:
                results.extend(self.avulso(page, context))
        return deduplicate(results)

    def avulso(self, page, context):
        body = page.text
        if not re.search(r"AVULSOS", body, re.I):
            return []
        match = re.search(r"(?:Apenas|Valor\s*:|^)\s*R\$\s*([\d.]+,\d{2})", body, re.I | re.M)
        if not match:
            return []
        identity = re.search(r"Apt\.?\s*(\d+(?:-[A-Za-z])?)", body, re.I)
        kind = "terreno" if re.search(r"\bTerreno\b", body, re.I) else "casa" if re.search(r"\bCasa\b", body, re.I) else "flat" if re.search(r"\bFlat\b", body, re.I) else "apartamento"
        # Company headquarters in the preamble must never become property location.
        property_body = re.split(r"AVULSOS[^\n]*", body, flags=re.I)[-1]
        address = re.search(r"(?:Endere[çc]o:\s*)?((?:Rua|Av\.|Avenida)\s+[^\n]+)", property_body, re.I)
        fields = {**base_fields(context), "unidade": identity.group(1) if identity else "",
                  "tipo": kind, "finalidade": "venda", "valor": decimal_br(match.group(1)),
                  "endereco": address.group(1).strip() if address else "", **room_fields(property_body)}
        area = re.search(r"Medindo:\s*(\d+(?:,\d+)?)\s*m[²2]", property_body, re.I)
        if area:
            fields["area_informada"] = area_br(area.group(1))
        return [unit_result(fields, {"texto_imovel": property_body, "preco_original": match.group(0)},
                            page, 1, warnings=["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE",
                                              "NATUREZA_AREA_PENDENTE"])]


class BautenTableParser(DeveloperTableParser):
    version = "bauten-1.0"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for table in page.tables:
                headers = []
                for row, cells in enumerate(table, 1):
                    labels = [label(cell) for cell in cells]
                    if "unidade" in labels and "status" in labels and any(key in labels for key in ("preco", "preco unidade")):
                        headers = labels
                        continue
                    if not headers:
                        continue
                    values = {key: text(value) for key, value in zip(headers, cells) if key}
                    unit = values.get("unidade", "")
                    if not re.fullmatch(r"(?:Casa\s*)?\d+(?:\s+[A-Z])?", unit, re.I):
                        continue
                    price_key = "preco unidade" if "preco unidade" in headers else "preco"
                    price = money_cell(values.get(price_key))
                    typology = values.get("tipologia", "")
                    fields = {**base_fields(context), "unidade": unit, "valor": price,
                              "tipo": "casa" if unit.lower().startswith("casa") else "apartamento",
                              "finalidade": "venda", "tipologia": typology, **room_fields(typology)}
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", *status_warnings(values.get("status", ""))]
                    area_key = "area privativa" if "area privativa" in headers else "area"
                    area = area_br(re.sub(r"\s*m[²2]", "", values.get(area_key, ""), flags=re.I))
                    if area:
                        fields["area_informada"] = area
                        if area_key == "area privativa":
                            fields["area_privativa"] = area
                        else:
                            warnings.append("NATUREZA_AREA_PENDENTE")
                    suffix = re.fullmatch(r"(\d+)\s+([A-Z])", unit)
                    if suffix:
                        fields["unidade"], fields["torre"] = suffix.groups()
                    parking = values.get("vagas garagem", values.get("vagas de garagem", ""))
                    if parking.isdigit():
                        fields["vagas"] = int(parking)
                    elif parking:
                        warnings.append("VAGA_ROTATIVA_OU_NAO_NUMERICA")
                    if not price:
                        warnings.append("PRECO_TOTAL_INVALIDO")
                    results.append(unit_result(fields, {"celulas": cells, "cabecalho": headers,
                        "coluna_preco_total": price_key, "situacao": values.get("status", ""),
                        "garagem_original": parking}, page, row, warnings=warnings))
        return deduplicate(results)


class HolandaHotelParser(DeveloperTableParser):
    version = "holanda-hotel-1.0"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for table in page.tables:
                headers = []
                for row, cells in enumerate(table, 1):
                    labels = [label(cell) for cell in cells]
                    if "unidade" in labels and "valor total" in labels and "situacao" in labels:
                        headers = labels
                        continue
                    if not headers:
                        continue
                    values = {key: text(value) for key, value in zip(headers, cells) if key}
                    if not re.fullmatch(r"\d{1,5}", values.get("unidade", "")):
                        continue
                    price = money_cell(values.get("valor total"))
                    area_key = next((key for key in headers if key.startswith("area privativa")), "")
                    area = area_br(values.get(area_key, ""))
                    fields = {**base_fields(context), "unidade": values["unidade"], "tipo": "flat",
                              "finalidade": "venda", "valor": price, "tipologia": values.get("tipo", ""),
                              "area_informada": area}
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", *status_warnings(values.get("situacao", ""))]
                    if area and area_key == "area privativa":
                        fields["area_privativa"] = area
                    elif area:
                        warnings.append("NATUREZA_AREA_PENDENTE")
                    if not price:
                        warnings.append("PRECO_TOTAL_PENDENTE")
                    results.append(unit_result(fields, {"celulas": cells, "cabecalho": headers,
                        "categoria_original": values.get("categoria", ""),
                        "situacao": values.get("situacao", ""), "coluna_preco_total": "valor total"},
                        page, row, warnings=warnings))
        return deduplicate(results)


class UrbanPrimeParser(DeveloperTableParser):
    version = "urban-prime-1.1"
    ROW = re.compile(r"^(\d{2,5})\s+([A-ZÀ-Ú /]+?)\s+(\d+,\d{1,2})\s+R\$\s*([\d.]+,\d{2})(?=\s|$)")

    def parse(self, pages, context):
        results = []
        for page in pages:
            # Native lines preserve the alignment lost in merged table cells.
            if "UNIDADE" not in page.text or "SINAL" not in page.text:
                continue
            for row, line in enumerate(page.text.splitlines(), 1):
                match = self.ROW.match(line.strip())
                if not match:
                    continue
                unit, position, area, price = match.groups()
                fields = {**base_fields(context), "unidade": unit, "valor": decimal_br(price),
                          "area_informada": area_br(area), "finalidade": "venda", "tipo": context.get("tipo", "")}
                results.append(unit_result(fields, {"linha_original": line, "posicao": position,
                    "coluna_preco_total": "VALOR (antes de SINAL)"}, page, row,
                    warnings=["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE", "NATUREZA_AREA_PENDENTE"]))
        return deduplicate(results)


class RaveoMapParser(DeveloperTableParser):
    version = "raveo-map-1.0"

    def parse(self, pages, context):
        results = []
        for page in pages:
            anchors = [w for w in page.words if re.fullmatch(r"[A-H]\d{2}", w["text"])]
            bands = []
            for anchor in sorted(anchors, key=lambda w: w["top"]):
                if not bands or abs(anchor["top"] - bands[-1][0]["top"]) > 3:
                    bands.append([])
                bands[-1].append(anchor)
            for band_index, band in enumerate(bands):
                band.sort(key=lambda w: w["x0"])
                bottom = min(w["top"] for w in bands[band_index+1]) if band_index+1 < len(bands) else page.height
                for index, anchor in enumerate(band):
                    center = (anchor["x0"] + anchor["x1"]) / 2
                    left = ((band[index-1]["x0"] + band[index-1]["x1"]) / 2 + center) / 2 if index else max(0, anchor["x0"] - 10)
                    right = ((band[index+1]["x0"] + band[index+1]["x1"]) / 2 + center) / 2 if index+1 < len(band) else min(page.width, anchor["x1"] + 10)
                    words = [w for w in page.words if anchor["bottom"] <= w["top"] < bottom
                             and left <= (w["x0"]+w["x1"])/2 < right]
                    excerpt = " ".join(w["text"] for w in sorted(words, key=lambda w: (w["top"], w["x0"])))
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "PRECO_ESCALA_NAO_CONFIRMADA",
                                "PRECO_TOTAL_PENDENTE", "DISPONIBILIDADE_PENDENTE", "NATUREZA_AREA_PENDENTE"]
                    ambiguous = any(w["x0"] < left or w["x1"] > right for w in words)
                    if ambiguous:
                        warnings.append("ASSOCIACAO_ESPACIAL_AMBIGUA")
                    # '$ 2.365' has no proven scale. Never invent R$ 2,365,000.
                    fields = {**base_fields(context), "unidade": anchor["text"], "tipo": "casa",
                              "finalidade": "venda", "valor": None}
                    status = ""
                    if not ambiguous and any(label(w["text"]) in ("vendido", "reserv") for w in words):
                        status = "Vendido" if any(label(w["text"]) == "vendido" for w in words) else "Reservado"
                        warnings.remove("DISPONIBILIDADE_PENDENTE")
                        warnings.append("UNIDADE_NAO_DISPONIVEL")
                    results.append(unit_result(fields, {"ancora": anchor, "limites": [left, anchor["bottom"], right, bottom],
                        "palavras": words, "trecho_original": excerpt, "situacao": status},
                        page, len(results)+1, warnings=warnings, confidence=0.5))
        return deduplicate(results)


class SharedTableParser(DeveloperTableParser):
    version = "shared-layouts-1.2"

    def parse(self, pages, context):
        from .shared_maps import SharedMapParser, GetAwayParser, GetLikeShopsParser, GetForYouParser
        project = label(context.get("empreendimento", ""))
        if project == "raveo":
            parser = RaveoMapParser()
        elif project == "elevare":
            parser = MGATableParser()
        elif project == "eloy residence" and any("valor da unidade" in page.text.casefold() for page in pages):
            parser = EloyFinancingParser()
        elif project == "get like" and any("investimento" in page.text.casefold() and "sinal" in page.text.casefold() for page in pages):
            parser = GetLikeShopsParser()
        elif project in SharedMapParser.SPECS:
            parser = SharedMapParser()
        elif project == "get a way":
            parser = GetAwayParser()
        elif project == "get for you":
            parser = GetForYouParser()
        elif any("valor de venda" in page.text.casefold() and "imóvel" in page.text.casefold() for page in pages):
            parser = TropicalAvulsoParser()
        else:
            parser = GenericTableParser()
        units = parser.parse(pages, context)
        for unit in units:
            unit.raw["layout_parser"] = parser.version
            if parser.__class__ is MGATableParser:
                unit.warnings.append("LAYOUT_REQUER_HOMOLOGACAO")
        return units


class EloyFinancingParser(DeveloperTableParser):
    version = "eloy-financing-1.0"

    def parse(self, pages, context):
        results, headers = [], []
        for page in pages:
            for table in page.tables:
                for row, cells in enumerate(table, 1):
                    labels = [label(cell) for cell in cells]
                    if "unidade" in labels and "valor da unidade" in labels:
                        headers = labels
                        continue
                    if not headers or len(cells) != len(headers):
                        continue
                    values = {key: text(value) for key, value in zip(headers, cells) if key}
                    identity = re.fullmatch(r"(\d{3})\s*-\s*([A-D])", values.get("unidade", ""))
                    if not identity:
                        continue
                    price = money_cell(values.get("valor da unidade"))
                    typology = values.get("tipologia", "")
                    fields = {**base_fields(context), "unidade": identity.group(1), "torre": identity.group(2),
                              "tipo": "apartamento", "finalidade": "venda", "valor": price,
                              "tipologia": typology, **room_fields(typology)}
                    area = area_br(values.get("area", ""))
                    if area:
                        fields["area_informada"] = area
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE",
                                "NATUREZA_AREA_PENDENTE", "CONDICAO_FINANCIAMENTO_REQUER_CONFERENCIA"]
                    if "+" in values.get("area", ""):
                        warnings.append("AREA_COMPOSTA_REQUER_CONFERENCIA")
                    if not price:
                        warnings.append("PRECO_TOTAL_PENDENTE")
                    results.append(unit_result(fields, {"celulas": cells, "cabecalho": headers,
                        "coluna_preco_total": "valor da unidade", "area_original": values.get("area", "")},
                        page, row, warnings=warnings))
        return deduplicate(results)


class TropicalAvulsoParser(DeveloperTableParser):
    version = "tropical-avulsos-1.0"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for table in page.tables:
                if not table or [label(value) for value in table[0]] != ["imovel", "bairro", "situacao", "valor de venda"]:
                    continue
                for row, cells in enumerate(table[1:], 2):
                    if len(cells) != 4 or not text(cells[0]):
                        continue
                    description, district, status, price_text = map(text, cells)
                    if label(description) == "imovel" or (not money_cell(price_text) and not text(status)):
                        continue
                    kind = "terreno" if re.search(r"\bLotes?\b", description, re.I) else "flat" if re.search(r"\bFlat\b", description, re.I) else "apartamento" if re.search(r"\bApto\b", description, re.I) else "casa" if re.search(r"\bCasa\b", description, re.I) else ""
                    identity = re.search(r"(?:(?:Apto|Flat|Casa)\s+\d+|Lotes?\s+[\d\s,e]+(?:da\s+quadra\s+[\w-]+)?)", description, re.I)
                    condominium = re.search(r"(?:Edif\.|Edf\.|Cond\.|Condom[íi]nio)\s*([^,]+)", description, re.I)
                    fields = {**base_fields(context), "empreendimento": condominium.group(1).strip() if condominium else "",
                              "unidade": identity.group(0).strip() if identity else "", "tipo": kind,
                              "finalidade": "venda", "valor": money_cell(price_text), "bairro": district,
                              "cidade": "", "endereco": "", **room_fields(description)}
                    for city in ("João Pessoa", "Campina Grande", "Conde", "Cabedelo", "Bananeiras", "Bayeux"):
                        city_pattern = re.escape(normalize(city, metadata=True))
                        location = normalize("value " + description, metadata=True)
                        # 'Campos do Conde' is a project name, not proof of city Conde.
                        if re.search(r"(?:\bmunicipio (?:de|do) |\bem )" + city_pattern + r"\b", location) or re.search(city_pattern + r" pb\b", location) or (
                            label(district) == label(city) and re.search(r"\b" + city_pattern + r"\b", location)
                        ):
                            fields["cidade"] = city
                    if fields["cidade"] == district:
                        fields["bairro"] = ""
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", *status_warnings(status)]
                    privative = re.search(r"(?:[áa]rea privativa de\s*(\d+(?:,\d+)?)\s*m[²2]|(\d+(?:,\d+)?)\s*m[²2]\s*de [áa]rea privativa)", description, re.I)
                    if privative:
                        area = area_br(next(group for group in privative.groups() if group))
                        if area:
                            fields["area_informada"] = fields["area_privativa"] = area
                    if re.search(r"\bLotes\b", description, re.I):
                        warnings.append("OFERTA_CONJUNTA_REQUER_CONFERENCIA")
                    if fields["cidade"] in ("Campina Grande", "Conde", "Bayeux"):
                        warnings.append("FORA_DA_AREA_ATENDIDA")
                    if not fields["valor"]:
                        warnings.append("PRECO_TOTAL_PENDENTE")
                    results.append(unit_result(fields, {"celulas": cells, "situacao": status,
                        "coluna_preco_total": "valor de venda"}, page, row, warnings=warnings))
        return deduplicate(results)


class PiramideTableParser(DeveloperTableParser):
    version = "piramide-layouts-1.1"
    # Confirmed column positions in the corresponding explicit headers.
    GRIDS = {
        "vita manaira": (1, 4, 2, None, None),
        "sandro barros": (1, 4, 2, None, None),
        "arian": (1, 7, 5, 2, None),
        "new wave": (1, 8, 5, 7, 6),
        "mondo": (0, 6, 5, 2, None),
    }

    def parse(self, pages, context):
        project = label(context.get("empreendimento", ""))
        if project == "mirai":
            return MiraiTableParser().parse(pages, context)
        if project not in self.GRIDS and project != "aqua":
            cards = self.cards(pages, context)
            return cards or GenericTableParser().parse(pages, context)
        results = []
        for page in pages:
            for table in page.tables:
                grid = None
                heading = []
                for row, cells in enumerate(table, 1):
                    labels = [label(cell) for cell in cells]
                    compact = [key.replace(" ", "") for key in labels]
                    if any(key in compact for key in ("unidade", "napto", "unidades", "lojas")):
                        heading = labels
                        if project == "aqua":
                            grid = (1, 6, 4, None, None) if "lojas" in labels else (1, 6, 2, None, None)
                        else:
                            grid = self.GRIDS[project]
                        continue
                    if grid is None or len(cells) <= max(v for v in grid if v is not None):
                        continue
                    unit_index, price_index, area_index, description_index, parking_index = grid
                    unit = text(cells[unit_index])
                    if not re.fullmatch(r"(?:(?:Sala|Loja)\s*|Ap-)?\d{1,5}[A-Z]?", unit, re.I):
                        continue
                    # Reject a shifted/unknown layout rather than taking another column's amount.
                    price = money_cell(cells[price_index])
                    if not price:
                        continue
                    description = text(cells[description_index]) if description_index is not None else ""
                    commercial = bool(re.match(r"(?:Sala|Loja)", unit, re.I))
                    kind = "comercial" if commercial else "flat" if "flat" in label(description) else "apartamento" if description else ""
                    fields = {**base_fields(context), "unidade": unit, "valor": price,
                              "tipo": kind, "finalidade": "venda", "tipologia": description,
                              **room_fields(description)}
                    area = area_br(cells[area_index])
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE"]
                    if area:
                        fields["area_informada"] = area
                        if project in ("arian", "new wave", "mondo") or project == "aqua" and commercial:
                            fields["area_total"] = area
                        else:
                            warnings.append("NATUREZA_AREA_PENDENTE")
                    if parking_index is not None and text(cells[parking_index]).isdigit():
                        fields["vagas"] = int(text(cells[parking_index]))
                    raw = {"celulas": cells, "cabecalho": heading, "indice_preco_total": price_index}
                    results.append(unit_result(fields, raw, page, row, warnings=warnings))
                    if project == "mondo" and commercial and len(cells) > 10:
                        rent = money_cell(cells[10])
                        if rent:
                            results.append(unit_result({**fields, "valor": rent, "finalidade": "aluguel"},
                                {**raw, "indice_preco_total": 10, "natureza_preco": "locacao mensal"},
                                page, row, warnings=warnings))
        return deduplicate(results)

    def cards(self, pages, context):
        results = []
        for page in pages:
            for row, table in enumerate(page.tables, 1):
                if not table or label(table[0][0]) != "imoveis" or any(len(cells) != 2 for cells in table):
                    continue
                values = {label(cells[0]): text(cells[1]) for cells in table}
                title = values.get("imoveis", "")
                description = values.get("caracteristica", "")
                rental = "aluguel" in values
                price_key = "aluguel" if rental else "valor total" if "valor total" in values else "valor"
                price = money_cell(values.get(price_key))
                if not price:
                    continue
                apt = re.search(r"APT\s*(\d+)", title, re.I)
                lot = re.search(r"Lote\s*(\d+)\s*,?\s*Qd\s*(\d+)", description, re.I)
                number = apt.group(1) if apt else f"lote {lot.group(1)} quadra {lot.group(2)}" if lot else ""
                fields = {**base_fields(context), "empreendimento": context.get("empreendimento") or re.sub(r"\s*APT\s*\d+", "", title, flags=re.I),
                          "unidade": number, "tipo": "apartamento" if apt else "terreno" if lot else "",
                          "finalidade": "aluguel" if rental else "venda", "valor": price,
                          "endereco": values.get("endereco", ""), **room_fields(description)}
                area = area_br(values.get("area", values.get("m2", "")))
                if area:
                    fields["area_informada"] = area
                    if lot:
                        fields["area_total"] = area
                results.append(unit_result(fields, {"celulas": table, "coluna_preco_total": price_key,
                    "condominio_original": values.get("condominio", ""), "pacote_original": values.get("valor total", "")},
                    page, row, warnings=["LAYOUT_REQUER_HOMOLOGACAO", "DISPONIBILIDADE_PENDENTE"]))
        return results


class MiraiTableParser(DeveloperTableParser):
    version = "mirai-1.0"

    def parse(self, pages, context):
        results = []
        location = next((line for page in pages for line in page.text.splitlines()
                         if "ALTIPLANO JOÃO PESSOA" in line.upper()), "")
        for page in pages:
            block = re.search(r"BLOCO\s+([A-D])\b", page.text, re.I)
            if not block:
                continue
            for table in page.tables:
                if not any("DESCRIÇÃO" in text(cell).upper() for row in table for cell in row):
                    continue
                for row, cells in enumerate(table, 1):
                    if len(cells) < 9 or not text(cells[0]).isdigit() or not re.fullmatch(r"\d{2,5}", text(cells[1])):
                        continue
                    description = text(cells[6])
                    raw_status = " ".join(text(c) for c in cells[2:])
                    status = "Vendido" if "vendido" in label(raw_status) else "Alugado" if "alugado" in label(raw_status) else ""
                    fields = {**base_fields(context), "unidade": text(cells[1]), "torre": block.group(1).upper(),
                              "andar": "" if label(cells[2]) in ("vendido", "alugado") else text(cells[2]), "tipo": "apartamento",
                              "tipologia": description, **room_fields(description)}
                    if location:
                        fields.update(cidade="João Pessoa", bairro="Altiplano", endereco=location.split(" - ")[0])
                    area = area_br(cells[4])
                    if area:
                        fields["area_informada"] = area
                    if text(cells[5]).isdigit():
                        fields["vagas"] = int(text(cells[5]))
                    warnings = ["LAYOUT_REQUER_HOMOLOGACAO", "NATUREZA_AREA_PENDENTE", "VIGENCIA_NAO_CONFIRMADA"]
                    if status:
                        offers = [("aluguel" if status == "Alugado" else "venda", None, None)]
                        warnings.append("UNIDADE_NAO_DISPONIVEL")
                    else:
                        # Middle columns 'Valor m2' are never total sale prices.
                        offers = [("venda", money_cell(cells[-1]), len(cells)-1)]
                        rent = money_cell(cells[7])
                        if rent:
                            offers.append(("aluguel", rent, 7))
                        warnings.append("DISPONIBILIDADE_PENDENTE")
                    for purpose, price, column in offers:
                        unit = unit_result({**fields, "finalidade": purpose, "valor": price},
                            {"celulas": cells, "situacao": status, "indice_preco_total": column,
                             "localizacao_documentada": location, "layout_parser": self.version},
                            page, row, warnings=warnings)
                        results.append(unit)
        return deduplicate(results)
