"""Build the guarded Django-shell fix script for a reviewed status pass. Local only, no API calls.

Usage (from scripts/research): python backfill_batches/build_status_fix.py pass1
Reads reviews/status_<pass>.py DECISIONS and data/companies_snapshot.json, writes
prodfix/status_<pass>_fix.py: an ASCII-only script to pipe into `manage.py shell` on a prod pod.
Dry run unless env STATUS_FIX_APPLY=1. Asserts each row's name and current values before writing.
"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
name = sys.argv[1]
spec = importlib.util.spec_from_file_location('rev', os.path.join(HERE, 'reviews', f'status_{name}.py'))
rev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rev)
snap = {r['id']: r for r in json.load(open(os.path.join(HERE, 'data', 'companies_snapshot.json'), encoding='utf-8'))}

rows = []
for cid, (status, exchange, ticker, _parent, clear_maturity, _note) in rev.DECISIONS.items():
    s = snap[cid]
    cur = {'company_status': s.get('company_status') or '', 'stock_exchange': s.get('stock_exchange') or '',
           'stock_ticker': s.get('stock_ticker') or '', 'company_maturity': s.get('company_maturity') or ''}
    new = {}
    if status != cur['company_status']:
        new['company_status'] = status
    if exchange and not cur['stock_exchange']:
        new['stock_exchange'] = exchange
    if ticker and not cur['stock_ticker']:
        new['stock_ticker'] = ticker
    if clear_maturity and cur['company_maturity']:
        new['company_maturity'] = ''
    if new:
        rows.append({'id': cid, 'name': s['name'], 'expect': {k: cur[k] for k in new}, 'set': new})

body = f'''import json, os
from django.db import transaction
from common.models import Company
ROWS = {ascii(rows)}
def run():
    apply = os.environ.get("STATUS_FIX_APPLY") == "1"
    ids = [r["id"] for r in ROWS]
    found = {{c.id: c for c in Company.objects.filter(id__in=ids)}}
    assert len(found) == len(ROWS) == {len(rows)}, ("count", len(found), len(ROWS))
    problems = []
    for r in ROWS:
        c = found[r["id"]]
        if c.name != r["name"]:
            problems.append((r["id"], "name", c.name))
        for f, v in r["expect"].items():
            if (getattr(c, f) or "") != v:
                problems.append((r["id"], f, getattr(c, f), "expected", v))
    assert not problems, problems
    snapshot = [dict(id=c.id, name=c.name, company_status=c.company_status, stock_exchange=c.stock_exchange, stock_ticker=c.stock_ticker, company_maturity=c.company_maturity) for c in found.values()]
    print("SNAPSHOT " + json.dumps(snapshot, ensure_ascii=True))
    for r in ROWS:
        print("PLAN", r["id"], ascii(r["name"]), json.dumps(r["expect"]), "->", json.dumps(r["set"]))
    if not apply:
        print("DRY RUN - nothing written", len(ROWS), "companies")
        return
    with transaction.atomic():
        for r in ROWS:
            c = found[r["id"]]
            for f, v in r["set"].items():
                setattr(c, f, v)
            c.save(update_fields=list(r["set"]))
    after = {{c.id: c for c in Company.objects.filter(id__in=ids)}}
    bad = [r["id"] for r in ROWS if any((getattr(after[r["id"]], f) or "") != v for f, v in r["set"].items())]
    assert not bad, ("not written", bad)
    print("APPLIED", len(ROWS), "companies")

run()
'''
assert all(ord(ch) < 128 for ch in body)
os.makedirs(os.path.join(HERE, 'prodfix'), exist_ok=True)
out = os.path.join(HERE, 'prodfix', f'status_{name}_fix.py')
open(out, 'w', encoding='ascii', newline='\n').write(body)
print(out, len(rows), 'companies to change')
for r in rows:
    print(' ', r['id'], r['name'][:40], r['expect'], '->', r['set'])
