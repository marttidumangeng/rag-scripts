"""Read-only: pick the pass-3 pilot (blank status, has published robots): N with a funding round, N without."""
import json
import os
import random
import sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
rows = json.load(open(os.path.join(DATA, 'companies_snapshot.json'), encoding='utf-8'))
fund = json.load(open(os.path.join(DATA, 'funding_companies.json'), encoding='utf-8'))
blank = [r for r in rows if not r.get('company_status') and r.get('public_robot_count')]
with_f = [r['id'] for r in blank if str(r['id']) in fund]
without = [r['id'] for r in blank if str(r['id']) not in fund]
print('blank with robots:', len(blank), '| with funding round:', len(with_f), '| without:', len(without))
random.seed(20261203)
pick = random.sample(with_f, min(n, len(with_f))) + random.sample(without, min(n, len(without)))
open(os.path.join(DATA, 'pilot.txt'), 'w').write('\n'.join(map(str, pick)))
print('pilot:', len(pick))
