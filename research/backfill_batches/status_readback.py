"""Read-only: compare a status pass with the public API. Usage: python status_readback.py pass1"""
import importlib.util
import os
import sys
import time

import requests

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('rev', os.path.join(HERE, 'reviews', f'status_{sys.argv[1]}.py'))
rev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rev)
ok, bad = 0, []
for cid, (status, exchange, ticker, _p, clear_maturity, _n) in rev.DECISIONS.items():
    for attempt in range(4):
        try:
            d = requests.get(f'https://ragadmin.robotaigeek.com/api/v1/companies/{cid}/', timeout=30,
                             headers={'User-Agent': 'Mozilla/5.0'}).json()
            break
        except (requests.RequestException, ValueError):
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    want = {'company_status': status}
    if exchange:
        want['stock_exchange'] = exchange
    if ticker:
        want['stock_ticker'] = ticker
    if clear_maturity:
        want['company_maturity'] = ''
    diff = {k: (d.get(k), v) for k, v in want.items() if (d.get(k) or '') != v}
    if diff:
        bad.append((cid, d.get('name'), diff))
    else:
        ok += 1
    time.sleep(0.2)
print(f'public API read-back: {ok} match, {len(bad)} mismatch')
for b in bad:
    print('  ', b)
