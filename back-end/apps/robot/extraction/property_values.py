"""Explicit source values to supported property fields, without commercial guesses."""

from decimal import Decimal, InvalidOperation


DECIMALS = ('valor', 'area_informada', 'area_total', 'area_privativa')
COUNTS = ('quartos', 'suites', 'banheiros', 'vagas')
TYPE_ALIASES = {'loja': ('comercial', 'Loja'), 'sala': ('comercial', 'Sala'),
                'sala comercial': ('comercial', 'Sala comercial'), 'sala_comercial': ('comercial', 'Sala comercial')}


def map_values(fields, *, area_kind=None):
    values, warnings, decisions = dict(fields), [], []
    alias = TYPE_ALIASES.get(str(values.get('tipo', '')).strip().casefold())
    if alias:
        values['tipo'] = alias[0]
        if not values.get('tipologia'):
            values['tipologia'] = alias[1]
        decisions.append({'field': 'tipo', 'source': fields['tipo'], 'target': alias[0], 'rule': 'supported-commercial-type'})
    for key in (*DECIMALS, *COUNTS):
        if values.get(key) in (None, ''):
            continue
        try:
            number = Decimal(str(values[key]))
            valid = number.is_finite() and (number >= 0 if key in COUNTS else number > 0)
            if key in COUNTS:
                valid = valid and number == number.to_integral_value()
        except (ValueError, InvalidOperation, TypeError):
            valid = False
        if not valid:
            warnings.append(f'VALOR_DESTINO_INVALIDO:{key}')
            values[key] = None
        else:
            values[key] = int(number) if key in COUNTS else format(number, 'f')
    if area_kind in ('total', 'privativa') and values.get('area_informada'):
        target = 'area_' + area_kind
        if not values.get(target):
            values[target] = values['area_informada']
            decisions.append({'field': target, 'source': 'area_informada', 'rule': 'explicit-area-kind', 'area_kind': area_kind})
        elif Decimal(values[target]) != Decimal(values['area_informada']):
            warnings.append(f'COMPLEMENTO_CONFLITANTE:{target}')
    if values.get('quartos') is not None and values.get('suites') is not None and values['suites'] > values['quartos']:
        warnings.append('COMPLEMENTO_CONFLITANTE:suites')
    return values, warnings, decisions
