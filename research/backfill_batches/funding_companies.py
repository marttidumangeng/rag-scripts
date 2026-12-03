"""Read-only: companies with a published funding round, from the /changes API -> data/funding_companies.json.

A funding round is a CANDIDATE signal for "private" only; listing_check.py still checks each company.
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
from load_env import load_research_env  # noqa: E402

load_research_env(local=False)
from api_client import ResearchApiClient  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'funding_companies.json')
c = ResearchApiClient()
by_company, page, hidden = {}, 1, None
while True:
    d = c._get('changes/', params={'type': 'funding', 'page': page, 'page_size': 100})
    if hidden is None:
        hidden = d.get('members_only_hidden')
        print('count', d.get('count'), 'members_only_hidden', hidden)
    for e in d.get('results') or []:
        co = e.get('company') or {}
        cid = co.get('id') if isinstance(co, dict) else co
        if cid:
            by_company.setdefault(str(cid), []).append(
                {'on': e.get('occurred_on'), 'summary': e.get('summary'), 'source': e.get('source_url')})
    if not d.get('next'):
        break
    page += 1
json.dump(by_company, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('companies with a funding round:', len(by_company))
