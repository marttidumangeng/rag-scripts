"""Turn a reviewed dry_capture.py output into the apply file. Local only, no API calls.

A batch's review lives in reviews/batchX.py and calls prune() with three tables:
  REJECT_ROW  {id: reason}             drop the whole row
  DROP_FIELD  {id: {field: reason}}    drop single fields
  LEADERS     {id: 'Name (Role)\\n...'} the hand-written leaders value; every leaders patch needs one
HQ values that only name a country are dropped (city-states and non-Latin addresses are kept).
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
CITY_STATES = {'Singapore', 'Luxembourg', 'Hong Kong', 'Monaco'}


def country_only(hq: str) -> bool:
    """'India', 'United States' -> True; 'Seoul, South Korea' -> False."""
    hq = hq.strip()
    if any(ord(ch) > 0x2FF for ch in hq):  # a CJK address has no commas but is a full address
        return False
    return ',' not in hq and hq not in CITY_STATES and len(hq.split()) <= 3


def prune(batch: str, reject_row: dict, drop_field: dict, leaders: dict) -> None:
    rows = json.load(open(os.path.join(DATA, f'batch{batch}_dry.json'), encoding='utf-8'))
    out, rejected, dropped, country_hq = [], [], [], []
    for r in rows:
        patch = dict(r.get('patch') or {})
        if not patch:
            continue
        if r['id'] in reject_row:
            rejected.append(r['id'])
            continue
        for f in drop_field.get(r['id'], {}):
            if patch.pop(f, None) is not None:
                dropped.append((r['id'], f))
        if 'hq_address' in patch and country_only(patch['hq_address']):
            country_hq.append((r['id'], patch.pop('hq_address')))
        if 'leaders_roles' in patch:
            if not leaders.get(r['id']):
                raise SystemExit(f"unreviewed leaders for {r['id']} {r['name']}: {patch['leaders_roles']!r}")
            patch['leaders_roles'] = leaders[r['id']]
        patch.pop('sources', None)
        if patch:
            out.append({'id': r['id'], 'name': r['name'], 'patch': patch})
        else:
            rejected.append(r['id'])
    json.dump(out, open(os.path.join(DATA, f'batch{batch}_apply.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    fields = {}
    for o in out:
        for f in o['patch']:
            fields[f] = fields.get(f, 0) + 1
    print(f'apply: {len(out)} companies, fields {fields}')
    print(f'rows with nothing left: {len(rejected)}; dropped fields: {len(dropped)}; country-only HQs dropped: {country_hq}')
