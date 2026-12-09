"""Read-only publication preflight shared by the local command and tests.

Historical administrative snapshots never authorize publishing. The command
must re-read current administrative records before applying any status change.
"""

from collections import Counter
from decimal import Decimal, InvalidOperation
import re

from apps.properties.privacy import COMMERCIAL_NAMES, public_text
from .profiles import normalize


DECIMAL_FIELDS = ("valor", "area_privativa", "area_total")
TEXT_FIELDS = ("empreendimento", "unidade", "torre", "tipo", "finalidade", "cidade", "bairro")
CAPS = {"fachada": 2, "lazer": 8, "internos": 3}
LEGACY_CAPTIONS = {"Fachada": "fachada", "Área de lazer": "lazer", "Ambientes internos": "internos"}


def identity(data):
    # Do not use filename normalization: leading zeroes and unit suffixes matter.
    return tuple(str(data.get(key) or "").strip().casefold() for key in
                 ("empreendimento", "unidade", "torre", "tipo", "finalidade"))


def same_decimal(left, right):
    try:
        a, b = Decimal(str(left)), Decimal(str(right))
        return a.is_finite() and b.is_finite() and a == b
    except (InvalidOperation, TypeError, ValueError):
        return left in (None, "") and right in (None, "")


def public_copy(fields):
    aliases = [*COMMERCIAL_NAMES, fields.get("construtora", ""), fields.get("origem_comercial", "")]
    aliases = [value for value in aliases if value]
    kind = {"flat": "Flat", "apartamento": "Apartamento", "casa": "Casa", "terreno": "Terreno", "comercial": "Imóvel comercial"}.get(fields.get("tipo"), "Imóvel")
    title = f"{kind} em {fields.get('bairro', '')}"
    parts = [f"{title}, {fields.get('cidade', '')}/PB"]
    area = fields.get("area_privativa") or fields.get("area_total")
    if area:
        parts.append(f"Área {'privativa' if fields.get('area_privativa') else 'total'} de {str(area).replace('.', ',')} m²")
    if fields.get("quartos"):
        rooms = f"{fields['quartos']} quarto(s)"
        if fields.get('suites') is not None:
            rooms += f" e {fields['suites']} suíte(s)"
        parts.append(rooms)
    if fields.get('banheiros') is not None:
        parts.append(f"{fields['banheiros']} banheiro(s)")
    if fields.get("previsao_entrega"):
        parts.append(f"Previsão de entrega: {fields['previsao_entrega']}")
    parts.append("Imagens ilustrativas do empreendimento. Mobília e acabamentos sujeitos ao memorial descritivo. Consulte condições com nossa equipe")
    return {"titulo": public_text(title, aliases), "descricao": public_text(". ".join(parts) + ".", aliases)}


def evaluate(unit, remote, *, source_verified=False, media_review=None, current_admin=False, allowed_statuses=("rascunho",)):
    fields = unit["fields"]
    issues = []
    if str(unit["raw"].get("situacao", "")).casefold() != "disponível":
        issues.append("DISPONIBILIDADE_NAO_CONFIRMADA")
    if not source_verified:
        issues.append("FONTE_ATUAL_NAO_CONFERIDA")
    if not current_admin:
        issues.append("CADASTRO_ADMINISTRATIVO_ATUAL_NAO_CONFERIDO")
    if not remote:
        return {"eligible": False, "issues": sorted(set([*issues, "CADASTRO_NAO_LOCALIZADO"]))}
    if remote.get("status") not in allowed_statuses:
        issues.append("STATUS_PRESERVADO")
    if identity(fields) != identity(remote):
        issues.append("IDENTIDADE_DIVERGENTE")
    for key in TEXT_FIELDS:
        if str(fields.get(key) or "").strip().casefold() != str(remote.get(key) or "").strip().casefold():
            issues.append(f"DADO_DIVERGENTE:{key}")
    for key in DECIMAL_FIELDS:
        if fields.get(key) is not None and not same_decimal(fields[key], remote.get(key)):
            issues.append(f"DADO_DIVERGENTE:{key}")
    for key in ("quartos", "suites"):
        if fields.get(key) is not None and int(fields[key]) != int(remote.get(key) or 0):
            issues.append(f"DADO_DIVERGENTE:{key}")
    supplier = normalize(fields.get("construtora", ""), metadata=True)
    if supplier and supplier != normalize(remote.get("construtora", ""), metadata=True):
        issues.append("RESPONSAVEL_DIVERGENTE")
    try:
        value = Decimal(str(fields.get("valor")))
        if not value.is_finite() or value <= 0:
            issues.append("PRECO_INVALIDO")
    except (InvalidOperation, TypeError, ValueError):
        issues.append("PRECO_INVALIDO")
    from .extraction.coverage import positive
    if not (positive(fields.get('area_privativa')) or positive(fields.get('area_total'))):
        issues.append('NATUREZA_E_VALOR_DA_AREA_NAO_CONFIRMADOS')
    if not all(remote.get(key) for key in ("cidade", "bairro", "logradouro")):
        issues.append("ENDERECO_INCOMPLETO")
    # A current source check can resolve freshness only. All other warnings remain.
    for warning in unit.get("warnings", []):
        if warning != "VIGENCIA_NAO_CONFIRMADA":
            issues.append(f"PENDENCIA_DA_TABELA:{warning}")
    photos = sorted(remote.get("imagens", []), key=lambda photo: (photo.get("ordem", 0), photo.get("id", 0)))
    if not 6 <= len(photos) <= 10:
        issues.append("QUANTIDADE_DE_FOTOS")
    categories = []
    for photo in photos:
        category = photo.get("categoria") or LEGACY_CAPTIONS.get(photo.get("legenda"), "")
        categories.append(category)
        review = (media_review or {}).get(str(photo.get("id")), {})
        # Approval is specific to these remote bytes/URL, not just a caption.
        if (review.get("approved") is not True or review.get("url") != photo.get("imagem") or
                not re.fullmatch(r"[a-f0-9]{64}", review.get("sha256", ""))):
            issues.append("VISTORIA_DE_IMAGEM_PENDENTE")
    counts = Counter(categories)
    if photos and (not categories or categories[0] != "fachada" or not photos[0].get("imagem_capa")):
        issues.append("CAPA_INVALIDA")
    if sum(bool(photo.get("imagem_capa")) for photo in photos) != 1:
        issues.append("CAPA_INVALIDA")
    order = {"fachada": 0, "lazer": 1, "internos": 2}
    if "" in categories or [order.get(category, 9) for category in categories] != sorted(order.get(category, 9) for category in categories):
        issues.append("CATEGORIAS_OU_ORDEM_INVALIDAS")
    if any(counts[category] > cap for category, cap in CAPS.items()):
        issues.append("LIMITES_DA_GALERIA")
    return {"eligible": not issues, "issues": sorted(set(issues)), "remote_id": remote.get("id"),
            "photos": len(photos), "photo_categories": dict(counts), "public_copy": public_copy(fields)}


def evaluate_mga(unit, remote, *, source_verified=False, media_review=None, current_admin=False):
    """Remote preflight for the operator's existing MGA publication contract.

    MGA accepts positive area_informada, and current rows without unavailable
    markers, as documented in MGAPublicationPolicy. Do not manufacture a nature
    for generic areas or apply this exception to other source profiles.
    """
    from copy import deepcopy
    from .publication import MGAPublicationPolicy
    from .extraction.coverage import positive
    if (unit.get('raw', {}).get('reference_id', '').split(':')[0] != 'BASE-02'
            or unit['fields'].get('construtora') != 'MGA Construções'):
        return {'eligible': False, 'issues': ['ORIGEM_MGA_NAO_CONFIRMADA']}
    adapted = deepcopy(unit)
    # Reuse common media/identity/value guards; resolve only MGA-approved rules.
    adapted['raw']['situacao'] = 'Disponível'
    adapted['warnings'] = [w for w in unit.get('warnings', []) if not
        (w in ('CAMPO_PENDENTE:cidade', 'CAMPO_PENDENTE:bairro') and remote and remote.get(w.split(':')[1]))]
    if remote:
        for key in ('cidade', 'bairro'):
            if not adapted['fields'].get(key):
                adapted['fields'][key] = remote.get(key)
    result = evaluate(adapted, remote, source_verified=source_verified,
                      media_review=media_review, current_admin=current_admin)
    issues = result['issues']
    if positive(unit['fields'].get('area_informada')):
        issues = [i for i in issues if i != 'NATUREZA_E_VALOR_DA_AREA_NAO_CONFIRMADOS']
        if not remote or not same_decimal(unit['fields']['area_informada'], remote.get('area_informada')):
            issues.append('DADO_DIVERGENTE:area_informada')
    if remote and remote.get('tipo') == 'apartamento' and not (remote.get('quartos') or remote.get('suites')):
        issues.append('QUARTOS_NAO_IDENTIFICADOS')
    for warning in unit.get('warnings', []):
        if warning in MGAPublicationPolicy.review_warnings or warning.startswith('COMPLEMENTO_CONFLITANTE:'):
            issues.append(f'PENDENCIA_DA_TABELA:{warning}')
    if normalize(unit.get('raw', {}).get('situacao', ''), metadata=True) in (
            'vendido', 'vendida', 'reservado', 'reservada', 'alugado', 'alugada', 'bloqueado', 'bloqueada', 'indisponivel'):
        issues.append('UNIDADE_NAO_DISPONIVEL')
    result.update(eligible=not issues, issues=sorted(set(issues)), policy=MGAPublicationPolicy.version,
                  area_basis='area_informada-preserved-without-inferred-nature')
    return result
