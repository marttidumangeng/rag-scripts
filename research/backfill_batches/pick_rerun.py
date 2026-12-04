"""Read-only: ids for resuming the stopped 2026-12-03 run (data/rest_run.log): the logged rows that were NOT
'unknown' (their evidence was lost and is needed for review) plus every row the run never reached.
Logged 'unknown' rows are left blank and not re-run. Writes data/rest_rerun.txt."""
import os
import re

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
ids = [l.strip() for l in open(os.path.join(DATA, 'rest.txt')) if l.strip()]
logged = {}
for line in open(os.path.join(DATA, 'rest_run.log'), encoding='utf-8'):
    m = re.match(r'^\d+/\d+ (\d+) .*?: (public|private|subsidiary|institution|unknown) ', line)
    if m:
        logged[m.group(1)] = m.group(2)
rerun = [i for i in ids if logged.get(i) != 'unknown']
skipped = [i for i in ids if logged.get(i) == 'unknown']
open(os.path.join(DATA, 'rest_rerun.txt'), 'w').write('\n'.join(rerun))
open(os.path.join(DATA, 'rest_logged_unknown.txt'), 'w').write('\n'.join(skipped))
print('logged:', len(logged), '| logged unknown (skipped):', len(skipped), '| to run:', len(rerun))
