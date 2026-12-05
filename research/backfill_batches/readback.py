"""Compare an applied record (*_applied.json from apply_reviewed.py) with the public company API. Read-only.

Usage: python readback.py <batchX_apply_applied.json>
"""
import json
import sys

import requests

sys.stdout.reconfigure(encoding='utf-8')
A = 'https://ragadmin.robotaigeek.com/api/v1/companies/'
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36'}
recs = json.load(open(sys.argv[1], encoding='utf-8'))
ok = bad = 0
for r in recs:
    d = requests.get(f"{A}{r['id']}/", headers=UA, timeout=60).json()
    d['country_id'] = (d.get('country') or {}).get('id')  # public API nests country; it has no country_id key
    diff = [f for f, v in r['after'].items() if str(d.get(f)).replace('\r\n', '\n') != str(v)]
    if diff:
        bad += 1
        print('MISMATCH', r['id'], r['name'], {f: (d.get(f), r['after'][f]) for f in diff})
    else:
        ok += 1
print(f'public API read-back: {ok} match, {bad} mismatch')
