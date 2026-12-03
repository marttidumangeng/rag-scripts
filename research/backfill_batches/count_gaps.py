"""Read-only: count published prod companies and how many lack each profile field; write snapshot."""
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
from load_env import load_research_env  # noqa: E402

load_research_env(local=False)
from api_client import ResearchApiClient  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'companies_snapshot.json')
c = ResearchApiClient()
rows, page = [], 1
while True:
    d = c._get('companies/', params={'publication_status': 'published', 'page': page, 'page_size': 100})
    res = d.get('results') or []
    if page == 1:
        print('count', d.get('count'), 'keys:', sorted(res[0]) if res else None)
    rows += res
    if not d.get('next') or not res:
        break
    page += 1
json.dump(rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print('rows', len(rows), 'statuses', Counter(r.get('publication_status') for r in rows))
