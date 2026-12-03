"""Render a dry_capture.py output file as review text. Read-only.

Usage: python show.py <batchX_dry.json> > <batchX_review.txt>
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')
rows = json.load(open(sys.argv[1], encoding='utf-8'))
for r in rows:
    if not r.get('patch'):
        continue
    p = dict(r['patch'])
    p.pop('sources', None)
    if 'country_id' in p:
        p['country_id'] = r.get('country_code')
    print(f"\n### {r['id']} {r['name']} | {r['website']} | {r['country']} | conf={r.get('confidence')} | held={r['held_back']}")
    print('  notes:', r['notes'][:250].replace('\n', ' '))
    cur = {k: v for k, v in r['current'].items() if v}
    print('  has:', json.dumps(cur, ensure_ascii=False)[:250])
    for k, v in p.items():
        print(f'  + {k}: {str(v)[:400]}'.replace('\n', ' | '))
