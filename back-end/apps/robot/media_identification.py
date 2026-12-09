"""Conservative media hints: category, physical scope and outstanding evidence."""
import re
from .profiles import normalize


COMMON_ROOMS = ('salao de festas', 'quadra poliesportiva', 'quadra society', 'quadra de tenis',
                'salao de festa', 'salao festas', 'salao festa', 'salao jogos',
                'quadra gramada', 'quadra beach tennis', 'quadra areia', 'pista cooper',
                'beach tenis', 'playground', 'brinquedoteca', 'sala de jogos', 'jogos kids',
                'espaco pet', 'pet place', 'coworking', 'lobby', 'recepcao',
                'lavanderia coletiva', 'lavanderia comum')
COMMON_FOLDERS = ('areas comuns', 'area comum', 'lazer social', 'area de lazer')
ROOM_FOLDERS = ('lavanderia', 'praca', 'snooker bar', 'espaco nautico', 'recepcao', 'conveniencia',
                'lobby', 'spa', 'coworking', 'playground', 'brinquedoteca', 'pet place', 'espaco pet')


def private_context(item):
    name = normalize(item['name'], metadata=True)
    if item.get('source_code') == 'BASE-02':
        # MGA's reviewed AC_COBERTURA 01 names number a common-area view, not a penthouse unit.
        name = re.sub(r'\bac cobertura\s+\d+\b', 'ac cobertura', name)
    text = normalize(item.get('folder_path', ''), metadata=True)+'/'+name
    return bool(re.search(r'\b(?:apt|apto|apartamento|flat|unidade|casa|sala|cobertura)\s*\d+\b', text)
                or re.search(r'\bprivativ[ao]\b|\bcasa modelo\b|\bdecorad[oa]\b|\bfina(?:l|is)\s*\d+\b', text)
                or re.search(r'\b(?:apt|apto|apartamento|unidade)\s+tipo\b', text))


def technical_image(item):
    name = normalize(item['name'], metadata=True)
    return (bool(re.search(r'\bph\s+(?:tipo|pavimento|terreo|rooftop|cobertura|implantacao)\b', name))
            or bool(re.search(r'\b(?:master plan|implantacao)\b', name)))


def amenity_hint(item):
    if private_context(item) or technical_image(item):
        return None
    name = normalize(item['name'], metadata=True)
    def contains(text, term): return f' {term} ' in f' {text} '
    for phrase in COMMON_ROOMS:
        if contains(name, phrase):
            return {'phrase': phrase, 'segment': item['name'], 'rule': 'EXPLICIT_COMMON_ROOM'}
    segments = [normalize(s['name'], metadata=True) for s in item.get('path_segments', [])
                if s.get('role') not in ('raiz', 'arquivo', 'empreendimento')]
    if not segments:
        segments = [normalize(s, metadata=True) for s in item.get('folder_path', '').split('/')]
    if any(any(contains(s, context) for context in COMMON_FOLDERS) for s in segments):
        for room in ROOM_FOLDERS:
            if contains(name, room) or any(s == room for s in segments):
                return {'phrase': room, 'segment': item.get('folder_path', ''), 'rule': 'COMMON_AREA_ROOM_CONTEXT'}
    return None


def media_scope(item):
    name = normalize(item['name'], metadata=True)
    text = normalize(item.get('folder_path', '')+'/'+item['name'], metadata=True)
    towers = set()
    for match in re.finditer(r'\b(?:torre|bloco)\s*([a-z0-9]{1,3})(?:\s+e\s+([a-z0-9]{1,3}))?\b', text):
        towers.update(v.upper() for v in match.groups() if v)
    def scope(kind, unit=None, requires_unit_link=False, **extra):
        return {'kind': kind, 'unit': unit, 'requires_unit_link': requires_unit_link,
                'tower': next(iter(towers)) if len(towers)==1 else None,
                'towers': sorted(towers), 'requires_reference_link': requires_unit_link or len(towers)>1, **extra}
    if technical_image(item) or item.get('classification', {}).get('excluido'):
        return scope('excluded-or-technical')
    explicit = {m[1] for m in re.findall(r'\b(apt|apto|apartamento|flat|unidade|sala)\s*(\d{1,5}[a-z]?)\b', text)}
    if len(explicit) == 1:
        return scope('unit', next(iter(explicit)), True)
    if len(explicit) > 1:
        return scope('ambiguous-unit', requires_unit_link=True, units=sorted(explicit))
    if private_context(item) or item.get('classification', {}).get('categoria') == 'internos':
        return scope('private-or-model', requires_unit_link=True)
    if item.get('classification', {}).get('categoria') in ('fachada', 'lazer'):
        return scope('project-common-areas')
    return scope('unknown', requires_unit_link=bool(re.search(r'\b(?:apto|apartamento|unidade|final)\b', text)))
