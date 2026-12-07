"""MOSS/DWV: native card rows, including cards split across PDF pages."""

import re
from decimal import Decimal, InvalidOperation

from .mga import DeveloperTableParser, decimal_br
from .other_sources import unit_result


class MossTableParser(DeveloperTableParser):
    version = "moss-dwv-1.0"

    def parse(self, pages, context):
        records = []
        current = None
        floor, position = "", ""
        for page in pages:
            for row, line in enumerate(page.text.splitlines(), 1):
                line = line.strip()
                section = re.match(r"MOSS\s*-\s*(\d+)[°º]?\s*ANDAR\s*-\s*(.+)", line, re.I)
                if section:
                    floor, position = section.groups()
                identity = re.fullmatch(r"(\d{3,4})(?:\s+(Reservado|Vendido|Indisponível))?", line, re.I)
                if identity:
                    current = {"unit": identity.group(1), "status": identity.group(2) or "", "lines": [],
                               "page": page, "row": row, "floor": floor, "position": position,
                               "area": None, "total_area": None, "price": None, "rooms": None, "suites": None}
                    records.append(current)
                if current:
                    relevant = bool(identity)
                    area = re.search(r"Área privativa\s+([\d.,]+)m[²2]\s+Área total\s+([\d.,]+)m[²2]\s+R\$\s*([\d.]+,\d{2})", line, re.I)
                    if area:
                        relevant = True
                        # DWV explicitly uses a dot decimal separator in area cells.
                        try:
                            current["area"] = str(Decimal(area.group(1).replace(",", ".")).quantize(Decimal("0.01")))
                            current["total_area"] = str(Decimal(area.group(2).replace(",", ".")).quantize(Decimal("0.01")))
                        except InvalidOperation:
                            pass
                        current["price"] = decimal_br(area.group(3))
                    if re.fullmatch(r"Disponível|Reservado|Vendido|Indisponível", line, re.I):
                        current["status"] = line
                        relevant = True
                    rooms = re.search(r"(\d+)\s*Dormit[óo]rios?\s*sendo\s*(\d+)\s*Su[íi]tes?", line, re.I)
                    if rooms:
                        current["rooms"], current["suites"] = map(int, rooms.groups())
                        relevant = True
                    if relevant:
                        current["lines"].append({"page": page.number, "row": row, "text": line})
        results = []
        for record in records:
            fields = {**context, "empreendimento": "MOSS", "unidade": record["unit"], "tipo": "flat",
                      "finalidade": "venda", "valor": record["price"], "andar": record["floor"]}
            fields.pop("avulso", None)
            if record["area"]:
                fields.update(area_informada=record["area"], area_privativa=record["area"], area_total=record["total_area"])
            if record["rooms"] is not None:
                fields.update(quartos=record["rooms"], suites=record["suites"])
            status = record["status"].casefold()
            warnings = ["VIGENCIA_NAO_CONFIRMADA"]
            if status and status != "disponível":
                warnings.append("UNIDADE_NAO_DISPONIVEL")
            elif not status:
                warnings.append("DISPONIBILIDADE_PENDENTE")
            if status == "disponível" and not record["price"]:
                warnings.append("PRECO_TOTAL_PENDENTE")
            results.append(unit_result(fields, {"linhas": record["lines"], "situacao": record["status"],
                "posicao": record["position"], "coluna_preco_total": "VALOR na linha de áreas",
                "preco_ausente_na_fonte": status == "reservado" and not record["price"]},
                record["page"], record["row"], warnings=warnings))
        return results
