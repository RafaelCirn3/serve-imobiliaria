"""Parsers for source layouts that differ from MGA's unit grid.

Every result retains its source row and leaves uncertain facts pending review.
"""

import re
from decimal import Decimal

from apps.robot.profiles import normalize
from apps.locations.normalization import location_from_address
from .mga import DeveloperTableParser, ExtractedUnit, MGATableParser, decimal_br, text


MONEY = re.compile(r"R\$\s*([\d.]+,\d{2})", re.I)
AREA = re.compile(r"(?:área\s+(?:privativa|total)|total)\s*(?:de\s*)?:?[ \t]*([\d.]+(?:,\d{1,2})?)\s*m?[²2]?", re.I)
ADDRESS = re.compile(r"(?:R\.|Rua |Av\.|Avenida |BR\s*\d|Rod\.)[^\n]+", re.I)


def amount(value):
    match = MONEY.search(value or "")
    return decimal_br(match.group(1)) if match else None


def last_amount(value):
    matches = MONEY.findall(value or "")
    return decimal_br(matches[-1]) if matches else None


def area_br(value):
    value = str(value or "").strip()
    if not re.fullmatch(r"\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:,\d{1,2})?", value):
        return None
    return str(Decimal(value.replace(".", "").replace(",", ".")).quantize(Decimal("0.01")))


def unit_result(fields, raw, page, row, *, warnings=(), confidence=1.0):
    warnings = list(warnings)
    warnings.extend(f"CAMPO_PENDENTE:{key}" for key in
                    ("empreendimento", "unidade", "tipo", "finalidade", "cidade", "bairro") if not fields.get(key))
    if page.method == "ocr":
        warnings.append("OCR_REQUER_CONFERENCIA")
    return ExtractedUnit(fields, raw, page.number, row, page.method, sorted(set(warnings)), confidence)


class GenericTableParser(MGATableParser):
    """Conservative grid fallback for sources awaiting a confirmed layout."""
    version = "generic-grid-1.0"

    def parse(self, pages, context):
        results, seen = [], set()
        for page in pages:
            rows = [(row, values, score) for table in page.tables for row, values, score in self.table_rows(table)]
            for row, raw, score in rows or list(self.word_rows(page)):
                candidate = self.build(raw, page, row, context, score)
                if candidate is None:
                    continue
                candidate.warnings.append("PARSER_GENERICO_REQUER_REVISAO")
                key = (normalize(candidate.fields["empreendimento"]), normalize(candidate.fields["unidade"]),
                       normalize(candidate.fields["torre"]))
                if key in seen: candidate.warnings.append("UNIDADE_DUPLICADA_NO_DOCUMENTO")
                seen.add(key)
                results.append(candidate)
        return results


class DRXTableParser(DeveloperTableParser):
    """Read explicit total columns, including the distinct Sonatto promotion grid."""
    version = "drx-1.2"

    def parse(self, pages, context):
        from .layouts import room_fields, status_warnings

        results, seen = [], set()
        for page in pages:
            for table in page.tables:
                headers = []
                for row, cells in enumerate(table, 1):
                    labels = [normalize(text(cell), metadata=True) for cell in cells]
                    if "unidade" in labels and ("valor total" in labels or "tabela zero 10" in labels):
                        headers = labels
                        continue
                    if not headers:
                        continue
                    values = {key: text(value) for key, value in zip(headers, cells) if key}
                    unit = values.get("unidade", "")
                    price_key = "valor total" if "valor total" in headers else "tabela zero 10"
                    price = amount(values.get(price_key, ""))
                    if not unit or not price:
                        continue
                    area_key = "area privativa" if "area privativa" in headers else "area total"
                    area = area_br(re.sub(r"\s*m[²2]$", "", values.get(area_key, "")))
                    typology = values.get("tipologia", "")
                    kind = "comercial" if normalize(typology) == "loja" else "apartamento" if typology else ""
                    fields = {**{key: context.get(key, "") for key in
                                  ("empreendimento", "cidade", "bairro", "endereco", "construtora", "origem_comercial")},
                              "unidade": unit, "valor": price, "tipo": kind, "finalidade": "venda",
                              "tipologia": typology, "area_informada": area,
                              "torre": values.get("bloco", "")}
                    fields.update(room_fields(typology))
                    if area:
                        fields["area_privativa" if area_key == "area privativa" else "area_total"] = area
                    warnings = ["DRX_REQUER_CONFERENCIA"]
                    warnings.extend(status_warnings(values.get("situacao", "")))
                    parking = values.get("garagem", values.get("vagas", ""))
                    if re.fullmatch(r'\d{1,2}', parking):
                        fields['vagas'] = int(parking)
                    elif parking:
                        warnings.append('VAGA_ROTATIVA_OU_NAO_NUMERICA')
                    if price_key != "valor total":
                        warnings.append("PROMOCAO_REQUER_CONFERENCIA")
                    identity = (fields["empreendimento"], fields["torre"], unit)
                    if identity in seen:
                        warnings.append("UNIDADE_DUPLICADA_NO_DOCUMENTO")
                    seen.add(identity)
                    results.append(unit_result(fields, {"celulas": cells, "cabecalho": headers,
                        "coluna_preco_total": price_key, "situacao": values.get("situacao", "")},
                        page, row, warnings=warnings))
        return results


class AllianceTableParser(DeveloperTableParser):
    version = "alliance-1.0"
    ROW = re.compile(r"^(TERRENO|APTO|APARTAMENTO|CASA|LOJA|SALA)\s+(\S+)\s+(.+)$", re.I)
    STATUS = re.compile(r"\b(Disponível|Reservad[oa]|Vendid[oa]|Indisponível)\b", re.I)
    PRICE = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}")

    def parse(self, pages, context):
        results = []
        for page in pages:
            address_match = re.search(r"(?im)^Endere[cç]o do Empreendimento:\s*(.+)$", page.text)
            address = text(address_match.group(1)) if address_match else context.get("endereco", "")
            location = normalize(address, metadata=True)
            from apps.locations.normalization import location_from_address
            documented = location_from_address(address)
            city = documented.get('cidade', '')
            district_match = re.search(r"-\s*([^,-]+),\s*(?:JOAO PESSOA|JOÃO PESSOA|CABEDELO|BANANEIRAS|NATAL|TIBAU DO SUL)\s*-", address, re.I)
            district = documented.get('bairro') or (district_match.group(1).strip().title() if district_match else context.get("bairro", ""))
            delivery = re.search(r"Previs[aã]o de Entrega:\s*(\d{2})/(\d{2})/(\d{4})", page.text, re.I)
            for row, line in enumerate(page.text.splitlines(), 1):
                match = self.ROW.match(line.strip())
                if not match:
                    continue
                kind, unit, remainder = match.groups()
                unit = unit.rstrip("©*")
                status = self.STATUS.search(remainder)
                if not status:
                    continue
                before, after = remainder[:status.start()], remainder[status.end():]
                area_values = self.PRICE.findall(before)
                prices = self.PRICE.findall(after)
                if not area_values or not prices:
                    continue
                area = area_br(area_values[-1])
                price = decimal_br(prices[-1])
                property_type = "terreno" if normalize(kind) == "terreno" else "comercial" if normalize(kind) in ("loja", "sala") else "apartamento" if normalize(kind) in ("apto", "apartamento") else "casa"
                fields = {"empreendimento": context.get("empreendimento", ""), "unidade": unit,
                          "tipo": property_type, "finalidade": "venda", "valor": price,
                          "area_informada": area, "cidade": city, "bairro": district,
                          "uf": documented.get('uf', ''),
                          "endereco": address, "origem_comercial": context.get("origem_comercial") or "Alliance",
                          "construtora": context.get("construtora") or "Alliance"}
                if area:
                    fields["area_total" if property_type == "terreno" else "area_privativa"] = area
                if delivery:
                    fields["previsao_entrega"] = f"{delivery.group(3)}-{delivery.group(2)}"
                if property_type == "apartamento":
                    rooms = re.search(r"\b(\d+)Q\b", before, re.I)
                    suites = re.search(r"\b(\d+)S\b", before, re.I)
                    if rooms: fields["quartos"] = int(rooms.group(1))
                    if suites: fields["suites"] = int(suites.group(1))
                warnings = []
                if normalize(status.group(1)) != "disponivel": warnings.append("UNIDADE_NAO_DISPONIVEL")
                results.append(unit_result(fields, {"linha_original": line, "situacao": status.group(1),
                                             "valores_financiamento": prices[:-1], "valor_total": prices[-1]},
                                           page, row, warnings=warnings))
        return results


class BrasconAvulsoParser(DeveloperTableParser):
    version = "brascon-avulsos-1.1"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for row, table in enumerate(page.tables, 1):
                if len(table) < 3:
                    continue
                heading = [text(cell) for cell in table[0] if text(cell)]
                details = "\n".join(str(cell or "").strip() for cell in table[1] if text(cell))
                values = " ".join(text(cell) for cell in table[2] if text(cell))
                if not heading or not amount(values):
                    continue
                title = heading[0]
                project = context.get("empreendimento") or title
                address_match = ADDRESS.search(details)
                address = address_match.group().strip() if address_match else ""
                source_text = normalize(" ".join(heading) + " " + details, metadata=True)
                city = "Cabedelo" if "cabedelo" in source_text else "João Pessoa" if "joao pessoa" in source_text else ""
                district = next((name for name in ("Tambaú", "Cabo Branco", "Torre") if normalize(name) in normalize(address, metadata=True)), "")
                unit_match = re.search(r"(?:SALA\s*|N[º°o]\s*)(\d{1,5})(?:\s+e\s+(\d{1,5}))?\b", " ".join(heading[1:]), re.I)
                if not unit_match:
                    unit_match = re.search(r"Salas?\s+(\d{1,5})(?:\s+e\s+(\d{1,5}))?", details, re.I)
                units = [group for group in unit_match.groups() if group] if unit_match else re.findall(r"\bG\d+\b", " ".join(heading[1:]), re.I) or [""]
                area_match = AREA.search(values)
                area = area_br(area_match.group(1)) if area_match else None
                kind = "comercial" if "sala" in source_text else ""
                delivery = re.search(r"entrega prevista:\s*([A-Za-zçãé]+)\s+(\d{4})", details, re.I)
                months = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
                          "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}
                for unit in units:
                    fields = {"empreendimento": project, "unidade": unit, "tipo": kind,
                              "finalidade": "venda", "valor": last_amount(values), "area_informada": area,
                              "cidade": city, "bairro": district, "uf": location_from_address(address).get('uf', ''), "endereco": address,
                              "origem_comercial": context.get("origem_comercial") or "Brascon",
                              "construtora": context.get("construtora", "")}
                    if area:
                        area_kind = normalize(area_match.group(0), metadata=True)
                        if 'privativa' in area_kind:
                            fields['area_privativa'] = area
                        elif 'total' in area_kind:
                            fields['area_total'] = area
                    if delivery:
                        month = months.get(normalize(delivery.group(1)))
                        if month: fields["previsao_entrega"] = f"{delivery.group(2)}-{month:02d}"
                    warnings = ["IDENTIDADE_UNIDADE_PENDENTE"] if not unit else []
                    results.append(unit_result(fields, {"cabecalho": heading, "detalhes": details,
                                                 "valores": values, "unidades_na_celula": units},
                                               page, row, warnings=warnings))
        return results


class HolandaAvulsoParser(DeveloperTableParser):
    version = "holanda-avulsos-1.1"

    def parse(self, pages, context):
        results = []
        for page in pages:
            for table in page.tables:
                in_prime = False
                for row, cells in enumerate(table, 1):
                    first = str(cells[0] or "").strip() if cells else ""
                    body = str(cells[1] or "").strip() if len(cells) > 1 else ""
                    if "vaga de garagem" in normalize(first, metadata=True):
                        fields = {"empreendimento": "Holanda's Garden Place", "unidade": "garagem 01",
                                  "tipo": "", "finalidade": "venda", "valor": amount(first),
                                  "cidade": "João Pessoa", "bairro": "Jardim Luna", "uf": "PB",
                                  "origem_comercial": "Grupo Holanda", "construtora": ""}
                        results.append(unit_result(fields, {"celulas": cells}, page, row,
                                                   warnings=["TIPO_NAO_SUPORTADO"])); continue
                    if "PRIME SHOPPING" in first.upper():
                        in_prime = True
                        continue
                    if in_prime and re.fullmatch(r"\d{2,5}", first) and len(cells) >= 7:
                        area = area_br(cells[2]); price = amount(cells[6])
                        fields = {"empreendimento": "Holanda's Prime Shopping e Residence", "unidade": first,
                                  "tipo": "cobertura" if "COB" in text(cells[1]).upper() else "apartamento",
                                  "finalidade": "venda", "valor": price, "area_informada": area,
                                  "area_privativa": area, "quartos": int(cells[4]) if text(cells[4]).isdigit() else 0,
                                  "cidade": "João Pessoa", "bairro": "Cabo Branco", "uf": "PB", "endereco": "",
                                  "origem_comercial": "Grupo Holanda", "construtora": ""}
                        results.append(unit_result(fields, {"celulas": cells}, page, row))
                        continue
                    if "Pablo" in first and amount(first):
                        unit = re.search(r"Apto\s*(\d+)", body, re.I)
                        area = AREA.search(body)
                        rooms = re.search(r"(\d+)\s+quartos", body, re.I)
                        suites = re.search(r"(\d+)\s+suítes", body, re.I)
                        vagas = re.search(r"(\d+)\s+vagas", body, re.I)
                        address = ADDRESS.search(body)
                        fields = {"empreendimento": "Residencial Pablo Picasso", "unidade": unit.group(1) if unit else "",
                                  "tipo": "apartamento", "finalidade": "venda", "valor": amount(first),
                                  "area_informada": area_br(area.group(1)) if area else None,
                                  "cidade": "João Pessoa", "bairro": "Cabo Branco", "uf": "PB",
                                  "endereco": address.group().strip() if address else "",
                                  "origem_comercial": "Grupo Holanda", "construtora": ""}
                        if fields["area_informada"]: fields["area_privativa"] = fields["area_informada"]
                        for key, match in (("quartos", rooms), ("suites", suites), ("vagas", vagas)):
                            if match: fields[key] = int(match.group(1))
                        results.append(unit_result(fields, {"celulas": cells}, page, row))
                        continue
                    exchange_only = "so permuta" in normalize(first, metadata=True)
                    if not (first and body and (amount(first) or exchange_only)):
                        continue
                    lot = re.search(r"(?:terreno de n[º°o]\s*|lote\s*)(\d+)", body, re.I)
                    quadra = re.search(r"Quadra\s+([\w-]+)", body, re.I)
                    area = AREA.search(body)
                    unit = f"{lot.group(1)} quadra {quadra.group(1)}" if lot and quadra else ""
                    district = first.splitlines()[0].strip().title()
                    address = ADDRESS.search(body)
                    fields = {"empreendimento": "Terreno avulso", "unidade": unit, "tipo": "terreno",
                              "finalidade": "venda", "valor": amount(first), "area_informada": area_br(area.group(1)) if area else None,
                              "cidade": "João Pessoa", "bairro": district, "uf": "PB",
                              "endereco": address.group().strip() if address else "",
                              "origem_comercial": "Grupo Holanda", "construtora": ""}
                    if fields["area_informada"]: fields["area_total"] = fields["area_informada"]
                    warnings = ["IDENTIDADE_UNIDADE_PENDENTE"] if not unit else []
                    raw = {"celulas": cells}
                    if exchange_only:
                        warnings.extend(["PERMUTA_REQUER_CONFERENCIA", "PRECO_TOTAL_PENDENTE"])
                        raw.update(condicao_comercial=first, census_identity=f"permuta-area-{fields['area_informada']}")
                    results.append(unit_result(fields, raw, page, row, warnings=warnings))
        # A neighborhood or the developer's headquarters does not prove the city.
        from apps.locations.normalization import location_from_address
        for unit in results:
            documented = location_from_address(str(unit.raw.get('celulas', '')))
            unit.fields['cidade'] = documented.get('cidade', context.get('cidade', ''))
            unit.fields['uf'] = documented.get('uf', context.get('uf', ''))
            if unit.fields.get('empreendimento') == "Holanda's Prime Shopping e Residence":
                unit.fields['bairro'] = documented.get('bairro', '')
        return results
