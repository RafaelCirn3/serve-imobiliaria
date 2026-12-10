"""Explicit document complements, with conflict evidence and no location guessing."""

import re
from datetime import date
from django.utils import timezone
from apps.robot.profiles import normalize
from apps.locations.normalization import location_from_address


MONTHS = {name: index for index, name in enumerate(("janeiro", "fevereiro", "marco", "abril", "maio", "junho",
                                                 "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"), 1)}


def parse_date(value):
    value = normalize("date " + value, metadata=True).removeprefix("date ")
    numeric = re.match(r"(\d{1,2}) (\d{1,2}) (\d{4})\b", value)
    named = re.search(r"\b(\d{1,2}) (?:de )?(" + "|".join(MONTHS) + r") (?:de )?(\d{4})\b", value)
    try:
        if numeric:
            day, month, year = map(int, numeric.groups())
            return date(year, month, day).isoformat()
        if named:
            day, month, year = named.groups()
            return date(int(year), MONTHS[month], int(day)).isoformat()
    except ValueError:
        pass
    return None


def document_complements(pages, project=""):
    candidates = {}
    evidence = []

    def add(key, value, page, excerpt):
        if value:
            candidates.setdefault(key, set()).add(value)
            evidence.append({"field": key, "value": value, "page": page.number,
                             "method": page.method, "excerpt": excerpt})

    for page in pages:
        # A street in a company footer is not the property's address. Require the
        # exact project title and explicit city on this same physical header line.
        project_key = normalize(project, metadata=True)
        if project_key and 'avulsos' not in project_key:
            for line in page.text.splitlines():
                if project_key not in normalize(line, metadata=True):
                    continue
                street = re.search(r'(?:Av\.|Avenida\s|Rua\s|R\.)\s*[^\n]+', line, re.I)
                if not street:
                    continue
                address = street.group(0).strip()
                documented = location_from_address(address)
                if documented:
                    add('endereco', address, page, line)
                    for field, value in documented.items():
                        add(field, value, page, line)
                    continue
                key = normalize(address, metadata=True)
                cities = [city for city in ('João Pessoa', 'Cabedelo', 'Bananeiras')
                          if normalize(city, metadata=True) in key]
                if len(cities) != 1:
                    continue
                add('endereco', address, page, line)
                add('cidade', cities[0], page, line)
                for district in ('Jardim Oceania', 'Cabo Branco', 'Bessa', 'Tambaú', 'Miramar', 'Intermares'):
                    if normalize(district, metadata=True) in key:
                        add('bairro', district, page, line)
        for match in re.finditer(r"Endere[çc]o(?:\s+do\s+(?:Empreendimento|Im[óo]vel))?\s*:\s*([^\n]+)", page.text, re.I):
            address = match.group(1).strip()
            add("endereco", address, page, match.group(0))
            for field, value in location_from_address(address).items():
                add(field, value, page, match.group(0))
            address_key = normalize(address, metadata=True)
            for city in ("João Pessoa", "Cabedelo", "Bananeiras", "Lucena", "Conde", "Pitimbu", "Natal"):
                if re.search(r"\b" + re.escape(normalize(city, metadata=True)) + r"\b", address_key):
                    add("cidade", city, page, match.group(0))
            for district in ("Jardim Oceania", "Cabo Branco", "Bessa", "Tambaú", "Bancários", "Altiplano", "Miramar", "Intermares", "Formosa", "Jardim São Paulo"):
                if re.search(r"\b" + re.escape(normalize(district, metadata=True)) + r"\b", address_key):
                    add("bairro", district, page, match.group(0))
        for match in re.finditer(r"(?:Previs[aã]o\s+(?:de\s+)?Entrega|Entrega\s+(?:em|prevista\s+para))\s*:?\s*([^\n]+)", page.text, re.I):
            value = match.group(1)
            full_date = parse_date(value)
            key = normalize(value, metadata=True)
            named = re.search(r"\b(" + "|".join(MONTHS) + r") (?:de )?(\d{4})\b", key)
            short = re.match(r"(\d{2}) (\d{2})\b", key)
            if full_date:
                delivery = full_date[:7]
            elif named:
                delivery = f"{named.group(2)}-{MONTHS[named.group(1)]:02d}"
            elif short and 1 <= int(short.group(1)) <= 12:
                delivery = f"20{short.group(2)}-{short.group(1)}"
            else:
                delivery = ""
            add("previsao_entrega", delivery, page, match.group(0))
        for match in re.finditer(r"(?:v[aá]lid[ao](?:\s+at[eé])?|v[aá]lida\s+at[eé])\s*:?\s*([^\n]+)", page.text, re.I):
            add("valid_until", parse_date(match.group(1)), page, match.group(0))
    conflicts = sorted(key for key, values in candidates.items() if len(values) > 1)
    facts = {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}
    return facts, evidence, conflicts


def complement_units(units, pages):
    projects = {unit.fields.get('empreendimento', '') for unit in units}
    project = next(iter(projects)) if len(projects) == 1 else ''
    facts, evidence, conflicts = document_complements(pages, project=project)
    for unit in units:
        for key, value in facts.items():
            if key == "valid_until":
                continue
            current = unit.fields.get(key)
            if not current:
                unit.fields[key] = value
                if key in ('cidade', 'bairro', 'uf', 'endereco'):
                    proof = next(e for e in evidence if e['field'] == key and e['value'] == value)
                    unit.raw.setdefault('resolucoes_localidade', []).append({
                        'field': key, 'before': current, 'after': value, 'method': 'document-rule',
                        'assistance': 'deterministic', 'page': proof['page'], 'excerpt': proof['excerpt'], 'status': 'applied'})
            elif normalize(current, metadata=True) != normalize(value, metadata=True):
                unit.warnings.append(f"COMPLEMENTO_CONFLITANTE:{key}")
        unit.warnings.extend(f"COMPLEMENTO_CONFLITANTE:{key}" for key in conflicts)
        if facts.get("valid_until") and date.fromisoformat(facts["valid_until"]) < timezone.localdate():
            unit.warnings.append("VIGENCIA_EXPIRADA")
        unit.raw["complementos_documento"] = {"facts": facts, "evidence": evidence, "conflicts": conflicts}
        unit.warnings = sorted({warning for warning in unit.warnings if not
            (warning.startswith("CAMPO_PENDENTE:") and unit.fields.get(warning.split(":", 1)[1]))})
    return units
