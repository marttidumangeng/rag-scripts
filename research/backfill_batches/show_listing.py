"""Render a listing_check.py output for review. Read-only."""
import json, sys
sys.stdout.reconfigure(encoding='utf-8')
for r in json.load(open(sys.argv[1], encoding='utf-8')):
    print(f"\n### {r['id']} {r['name']} | {r['country']} | now={r['current']} | rounds={r['funding_rounds']}")
    print(f"  -> {r['status']} conf={r.get('confidence')} listed={r.get('listed_entity','')} {r.get('exchange','')}:{r.get('ticker','')} parent={r.get('parent','')} parent_listing={r.get('parent_listing','')}")
    print(f"  evidence: {str(r.get('evidence',''))[:220]}")
    print(f"  source: {r.get('source_url','')}  {r.get('why','')}")
