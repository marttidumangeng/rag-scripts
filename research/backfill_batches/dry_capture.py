"""Dry run of backfill_company_info on a worklist that SAVES each full proposed patch (no writes).

Usage (from scripts/research): python dry_capture.py <ids_file> <out.json>
The JSON is what gets reviewed, pruned and later applied as-is, so the values written are the values read.
"""
import json
import os
import sys

sys.argv, ids_file, out_path = [sys.argv[0]], sys.argv[1], sys.argv[2]
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
import backfill_company_info as b  # noqa: E402  (loads PROD env, dry run unless apply=True)

FIELDS = ['description', 'founded_year', 'linkedin_url', 'hq_address', 'leaders_roles', 'country', 'logo']
captured = {}
_orig_build = b._build_patch


def _capturing_build(result, fields_needed, client):
    patch = _orig_build(result, fields_needed, client)
    captured['_last'] = {
        'patch': patch,
        'country_code': result.country_code,
        'logo_url': result.logo_url if 'logo' in fields_needed else '',
        'confidence': result.confidence,
        'research_sources': result.sources,
    }
    return patch


b._build_patch = _capturing_build
client = b.ResearchApiClient()
ids = [int(l.split('#')[0]) for l in open(ids_file, encoding='utf-8') if l.split('#')[0].strip()]
out = []
for i, cid in enumerate(ids, 1):
    company = client.get_company(cid)
    captured.pop('_last', None)
    try:
        status = b.process_company(company, FIELDS, client, apply=False, idx=i, total=len(ids))
    except Exception as exc:  # one failure must not end the batch
        print(f'  ERROR {exc}')
        status = {'status': 'error', 'error': str(exc)[:200]}
    row = {'id': cid, 'name': company.get('name'), 'website': company.get('website') or '',
           'country': (company.get('country') or {}).get('code') if isinstance(company.get('country'), dict) else company.get('country'),
           'status': status.get('status'),
           'held_back': sorted(b.held_back_fields(company.get('notes') or '')),
           'notes': (company.get('notes') or '')[:600],
           'current': {f: company.get(f) for f in ('founded_year', 'hq_address', 'linkedin_url', 'leaders_roles')}}
    row.update(captured.get('_last') or {})
    out.append(row)
    json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)  # durable after each row
    b.time.sleep(1)

counts = {}
for r in out:
    counts[r['status']] = counts.get(r['status'], 0) + 1
print('\nSUMMARY', counts)
