"""Read-only: blank-status companies with robots, minus the pilot and pass 1 -> data/rest.txt."""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
rows = json.load(open(os.path.join(DATA, 'companies_snapshot.json'), encoding='utf-8'))
done = {l.strip() for f in ('pilot.txt', 'pass1.txt') for l in open(os.path.join(DATA, f)) if l.strip()}
ids = [str(r['id']) for r in rows if not r.get('company_status') and r.get('public_robot_count') and str(r['id']) not in done]
open(os.path.join(DATA, 'rest.txt'), 'w').write('\n'.join(ids))
print('rest:', len(ids))
