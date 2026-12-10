import unicodedata
import re

SERVICE_CITIES = ("João Pessoa", "Cabedelo", "Bananeiras")
BRAZIL_STATES = frozenset('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split())
KNOWN_CITIES = (*SERVICE_CITIES, 'Natal', 'Tibau do Sul', 'Campina Grande', 'Conde', 'Lucena', 'Pitimbu', 'Bayeux')


def normalized(value):
    text = " ".join(str(value or "").split())
    return "".join(char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char)).casefold()


def canonical_city(value):
    value = ' '.join(str(value or '').split())
    if not value or len(value) > 120 or not re.fullmatch(r"[^\W\d_][^\d_\W]*(?:[ '\-][^\W\d_]+)*", value, re.UNICODE):
        return None
    return next((city for city in KNOWN_CITIES if normalized(city) == normalized(value)), value)


def location_from_address(address):
    """Read an explicit municipality/UF pair, never a developer's headquarters."""
    states = '|'.join(sorted(BRAZIL_STATES))
    matches = list(re.finditer(r"([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ']*?)\s*[-/]\s*(" + states + r")\b", address, re.I))
    if not matches:
        return {}
    def city_name(match):
        value = match.group(1).strip()
        return next((city for city in KNOWN_CITIES if normalized(value).endswith(' '+normalized(city))), canonical_city(value))
    pairs = {(city_name(m), m.group(2).upper()) for m in matches}
    if len(pairs) != 1:
        return {}
    city, state = pairs.pop()
    if not city:
        return {}
    result = {'cidade': city, 'uf': state}
    match = matches[0]
    prefix = address[:match.start()].rstrip(' ,')
    if normalized(match.group(1).strip()) != normalized(city) and normalized(match.group(1).strip()).endswith(' '+normalized(city)):
        candidate = match.group(1).strip()[:-len(city)].strip()
    elif ',' in prefix:
        candidate = prefix.rsplit(',', 1)[-1].strip()
    else:
        parts = re.split(r'\s[-–]\s+', prefix)
        candidate = parts[-1] if len(parts)>1 else ''
    candidate = re.split(r'\s[-–]\s+', candidate)[-1]
    candidate = re.sub(r'^bairro\s+', '', candidate, flags=re.I)
    if re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ ']+", candidate):
        result['bairro'] = candidate.title()
    return result
