"""Read-only: public/private picture from data/companies_snapshot.json (run count_gaps.py first)."""
import json
import os
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
rows = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'companies_snapshot.json'), encoding='utf-8'))
st = lambda r: r.get('company_status') or '(blank)'
print('company_status:', Counter(st(r) for r in rows))
print('maturity:', Counter(r.get('company_maturity') or '(blank)' for r in rows).most_common())
tick = [r for r in rows if r.get('stock_ticker')]
print('with ticker:', len(tick), Counter(st(r) for r in tick))
pub_nt = [r for r in rows if r.get('company_status') == 'public' and not r.get('stock_ticker')]
print('\npublic, no ticker:', len(pub_nt))
for r in pub_nt:
    n = (r.get('notes') or '').replace('\n', ' ')
    m = re.search(r'.{0,60}(subsidiar|listed|parent|acquired|owned by|IPO|delist).{0,80}', n, re.I)
    print(f"  {r['id']} {r['name']} | {r.get('country', {}) and r['country'].get('code')} | mat={r.get('company_maturity')} | {m.group(0) if m else ''}")
mat_pub = [r for r in rows if r.get('company_maturity') == 'public_company' and r.get('company_status') != 'public']
print('\nmaturity=public_company but status not public:', len(mat_pub), [(r['id'], r['name'], st(r)) for r in mat_pub][:30])
blank = [r for r in rows if not r.get('company_status')]
print('\nblank status:', len(blank), 'of which with robots:', sum(1 for r in blank if r.get('public_robot_count')),
      '| has funding stage:', Counter(r.get('company_maturity') or '(blank)' for r in blank).most_common())
sub = [r for r in blank if re.search(r'subsidiar|owned by|acquired by|part of', r.get('notes') or '', re.I)]
print('blank status with subsidiary/acquired wording in notes:', len(sub))
