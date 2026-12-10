#!/usr/bin/env python3
"""Validate source/item coverage and calculate non-overlapping batch totals."""
import argparse
import json
import sys
from decimal import Decimal, localcontext
sys.dont_write_bytecode = True
from reconcile import amount, unique_object

STATES = {'DUPLICATE_HOLD', 'HUMAN_REVIEW', 'JUDGMENT_CALL', 'ROUTE_RECOMMENDATION', 'NOT_ASSESSED'}


def summarize(data):
    if not isinstance(data, dict):
        raise ValueError('Object required')
    sources, items = data.get('sources'), data.get('items')
    if not isinstance(sources, list) or not sources or not isinstance(items, list):
        raise ValueError('Source inventory and item list required')
    source_map = {}
    for source in sources:
        sid = source.get('source_id')
        if not isinstance(sid, str) or not sid or sid in source_map:
            raise ValueError('Nonempty unique source IDs required')
        if source.get('read_status') not in ('READ', 'PARTIAL', 'UNREADABLE'):
            raise ValueError('Invalid read status')
        if source.get('role') not in ('invoice', 'support', 'unknown'):
            raise ValueError('Invalid source role')
        source_map[sid] = source
    item_ids, covered, totals, counts = set(), set(), {}, {}
    incomplete = any(x['read_status'] != 'READ' or x['role'] == 'unknown' for x in sources)
    with localcontext() as ctx:
        ctx.prec = 80
        for item in items:
            iid = item.get('item_id')
            if not isinstance(iid, str) or not iid or iid in item_ids:
                raise ValueError('Nonempty unique item IDs required')
            item_ids.add(iid)
            refs = item.get('source_ids')
            if not isinstance(refs, list) or not refs or any(not isinstance(s, str) or s not in source_map for s in refs):
                raise ValueError('Each item needs known source IDs')
            if len(set(refs)) != len(refs) or all(source_map[s]['read_status'] == 'UNREADABLE' for s in refs):
                raise ValueError('Duplicate references or item without readable evidence')
            if len(refs) > 1 and not item.get('mapping_evidence'):
                raise ValueError('Multi-source item needs evidence for its relationship')
            covered.update(refs)
            state = item.get('outcome')
            if state not in STATES:
                raise ValueError('One supported outcome per item required')
            counts[state] = counts.get(state, 0) + 1
            val = amount(item.get('total'))
            currency = item.get('currency')
            if currency is not None and (not isinstance(currency, str) or not currency.strip() or currency.upper() in ('UNKNOWN', 'CONFLICT')):
                raise ValueError('Currency must be a known nonempty string or null')
            if val is None or currency is None:
                incomplete = True
                continue
            bucket = totals.setdefault(currency, {}).setdefault(state, {'positive_face_value': Decimal(0), 'negative_face_value': Decimal(0)})
            bucket['positive_face_value' if val >= 0 else 'negative_face_value'] += val
    for sid, s in source_map.items():
        if s['role'] == 'invoice' and s['read_status'] in ('READ', 'PARTIAL') and sid not in covered:
            raise ValueError('Readable business source lacks item mapping')
    return {'coverage': 'PARTIAL' if incomplete else 'COMPLETE', 'source_count': len(sources),
            'known_item_count': len(items), 'outcome_counts': counts,
            'unreadable_source_ids': [s['source_id'] for s in sources if s['read_status'] == 'UNREADABLE'],
            'item_totals_by_currency_and_outcome': {c:{k:{part:str(value) for part,value in bucket.items()} for k,bucket in t.items()} for c,t in totals.items()},
            'scope': 'inventory_and_totals_only', 'external_write': 'NOT_EXECUTED'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True)
    a = p.parse_args()
    try:
        with open(a.input, encoding='utf-8') as f:
            result = summarize(json.load(f, object_pairs_hook=unique_object))
    except (OSError, ValueError, TypeError, AttributeError, ArithmeticError):
        print(json.dumps({'status':'INPUT_ERROR','message':'Check batch schema, unique identifiers and source mapping.'}))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
