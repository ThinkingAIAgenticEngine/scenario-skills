#!/usr/bin/env python3
"""Reconcile explicit invoice amounts; no OCR, network, or accounting writes."""
import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_UP, ROUND_HALF_EVEN

ROUNDING = {'ROUND_HALF_UP': ROUND_HALF_UP, 'ROUND_HALF_EVEN': ROUND_HALF_EVEN}


def amount(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError('Amounts must be decimal strings or null')
    if not re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?', value, flags=re.ASCII):
        raise ValueError('Use canonical decimal strings without separators or exponent notation')
    result = Decimal(value)
    if not result.is_finite() or len(result.as_tuple().digits) > 28 or abs(result.as_tuple().exponent) > 12:
        raise ValueError('Non-finite or out-of-range decimal amount')
    return result


def reconcile(data):
    if not isinstance(data, dict):
        raise ValueError('Input must be an object')
    precision, rounding = data.get('precision'), data.get('rounding')
    if type(precision) is not int or not 0 <= precision <= 6 or not isinstance(rounding,str) or rounding not in ROUNDING:
        raise ValueError('Explicit precision and supported rounding are required')
    tolerance = amount(data.get('tolerance'))
    if tolerance is None or tolerance < 0:
        raise ValueError('Explicit nonnegative tolerance is required')
    lines = data.get('lines')
    if not isinstance(lines, list) or not lines:
        raise ValueError('At least one line is required')
    for key in ('currency','item_id'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError('Explicit identifier and currency required')
    checks = []
    quantum = Decimal(1).scaleb(-precision)
    with localcontext() as ctx:
        ctx.prec = 80
        def check(label, calculated, printed):
            if calculated is None or printed is None:
                checks.append({'check': label, 'status': 'NOT_ASSESSED', 'reason': 'Missing explicit input or known pricing basis'})
                return
            calculated = calculated.quantize(quantum, rounding=ROUNDING[rounding])
            difference = calculated - printed
            checks.append({'check': label, 'calculated': str(calculated), 'printed': str(printed),
                           'difference': str(difference), 'status': 'PASS' if abs(difference) <= tolerance else 'FAIL'})
        printed_lines = []
        for i, line in enumerate(lines, 1):
            if not isinstance(line, dict):
                raise ValueError('Each line must be an object')
            qty, price, printed = (amount(line.get(k)) for k in ('quantity', 'unit_price', 'amount'))
            basis = line.get('basis')
            if basis not in (None, 'net', 'unknown'):
                raise ValueError('Unsupported pricing basis')
            value = qty * price if basis == 'net' and qty is not None and price is not None else None
            check('line_' + str(i), value, printed)
            printed_lines.append(printed)
        subtotal = amount(data.get('subtotal'))
        check('subtotal', sum(printed_lines, Decimal(0)) if all(x is not None for x in printed_lines) else None, subtotal)
        adjustments = data.get('adjustments')
        if adjustments is not None and not isinstance(adjustments, list):
            raise ValueError('Adjustments must be a list or null')
        parsed = [amount(x) for x in adjustments] if adjustments is not None else None
        adjustment_sum = sum(parsed, Decimal(0)) if parsed is not None and all(x is not None for x in parsed) else None
        tax, total = amount(data.get('tax')), amount(data.get('total'))
        check('total', subtotal + adjustment_sum + tax if all(x is not None for x in (subtotal, adjustment_sum, tax)) else None, total)
    states = [x['status'] for x in checks]
    status = 'FAIL' if 'FAIL' in states else 'INCOMPLETE' if 'NOT_ASSESSED' in states else 'PASS'
    return {'item_id': data['item_id'], 'currency': data['currency'], 'status': status,
            'precision': precision, 'rounding': rounding, 'tolerance': str(tolerance), 'checks': checks,
            'scope': 'arithmetic_only', 'authenticity': 'NOT_VERIFIED', 'external_write': 'NOT_EXECUTED'}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='UTF-8 JSON input file')
    args = parser.parse_args()
    try:
        with open(args.input, encoding='utf-8') as stream:
            result = reconcile(json.load(stream, object_pairs_hook=unique_object))
    except (OSError, ValueError, InvalidOperation, OverflowError) as exc:
        print(json.dumps({'status': 'INPUT_ERROR', 'error_type': type(exc).__name__,
                          'message': 'Check input availability and the documented schema.'}))
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
