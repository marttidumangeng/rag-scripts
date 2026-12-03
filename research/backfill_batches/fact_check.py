"""Read-only: print Google (Serper) snippets for a few fact-check queries. Usage: python fact_check.py "query" ["query" ...]"""
import os
import sys

import requests

sys.stdout.reconfigure(encoding='utf-8')
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
from load_env import load_research_env  # noqa: E402

load_research_env(local=False)
KEY = os.environ['SERPER_API_KEY']
for q in sys.argv[1:]:
    r = requests.post('https://google.serper.dev/search', timeout=15,
                      headers={'X-API-KEY': KEY, 'Content-Type': 'application/json'}, json={'q': q, 'num': 6}).json()
    print(f'\n=== {q}')
    kg = r.get('knowledgeGraph') or {}
    if kg:
        print('  [KG]', kg.get('title'), '|', kg.get('description', '')[:200], '|', kg.get('attributes'))
    for it in (r.get('organic') or [])[:6]:
        print(f"  - {it.get('date', '')} {it.get('title')}\n    {it.get('link')}\n    {it.get('snippet')}")
