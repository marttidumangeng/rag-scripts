"""Apply a reviewed patch file to PROD companies. DRY RUN unless --apply.

Re-reads each company first and sends only fields that are STILL blank and not held back by its notes,
so nothing a person filled since the dry run is overwritten. Writes a before/after record next to the file.
Usage (any cwd): python apply_reviewed.py <reviewed.json> [--apply]
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
path, apply = sys.argv[1], '--apply' in sys.argv
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
sys.argv = [sys.argv[0]]
from load_env import load_research_env  # noqa: E402

load_research_env(local=False)
from api_client import ResearchApiClient  # noqa: E402
from backfill_company_info import held_back_fields  # noqa: E402

client = ResearchApiClient()
items = json.load(open(path, encoding='utf-8'))
record, counts = [], {'written': 0, 'skipped_fields': 0, 'nothing_left': 0, 'error': 0}
for it in items:
    live = client.get_company(it['id'])
    held = held_back_fields(live.get('notes') or '')
    patch = {}
    for f, v in it['patch'].items():
        cur = live.get(f)
        blank = cur is None or (isinstance(cur, str) and not cur.strip())
        if f == 'country_id':
            blank = not live.get('country')
        if blank and f not in held:
            patch[f] = v
        else:
            counts['skipped_fields'] += 1
            print(f"  {it['id']} {it['name']}: skip {f} (now {cur!r:.40}{', held' if f in held else ''})")
    if not patch:
        counts['nothing_left'] += 1
        continue
    rec = {'id': it['id'], 'name': it['name'], 'before': {f: live.get(f) for f in patch}, 'after': patch}
    if apply:
        try:
            client.patch_company(it['id'], patch)
            counts['written'] += 1
        except Exception as exc:
            rec['error'] = str(exc)[:200]
            counts['error'] += 1
            print(f"  ERROR {it['id']} {it['name']}: {rec['error']}")
    record.append(rec)
    print(f"{'WROTE' if apply else 'would write'} {it['id']} {it['name']}: {', '.join(patch)}")

out = path.replace('.json', '_applied.json' if apply else '_preview.json')
json.dump(record, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"\n{'APPLY' if apply else 'DRY RUN'}: {len(record)} companies to write, {counts}; record {out}")
