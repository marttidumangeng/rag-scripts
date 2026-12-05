"""Split listing_check.py output into auto-accepted rows and rows a person must read. Local only.

Usage: python triage_listing.py <dry.json> [<dry.json> ...] --out <name>
Auto-accept ONLY: status private, confidence high, and the quote itself says privately held / private
company / private limited / not publicly traded. Everything else (public, subsidiary, institution,
weaker private evidence) goes to reviews/status_<name>_toread.txt for a hand decision.
Writes reviews/status_<name>_auto.json as {id: [status, '', '', parent, false, note]}.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
name = args[args.index('--out') + 1]
files = [a for a in args if a.endswith('.json')]
STRONG = re.compile(r'privately[- ]held|private company|is a private|private limited|pvt\.? ?ltd|'
                    r'not (?:publicly )?traded|no public (?:ticker|stock)|not listed on any', re.I)
auto, toread, unknown = {}, [], 0
for f in files:
    for r in json.load(open(f, encoding='utf-8')):
        st = r.get('status')
        if st == 'unknown':
            unknown += 1
            continue
        ev = r.get('evidence') or ''
        if st == 'private' and r.get('confidence') == 'high' and STRONG.search(ev):
            auto[str(r['id'])] = ['private', '', '', r.get('parent') or '', False, f"{ev[:120]} | {r.get('source_url', '')[:120]}"]
        else:
            toread.append(r)
json.dump(auto, open(os.path.join(HERE, 'reviews', f'status_{name}_auto.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
with open(os.path.join(HERE, 'reviews', f'status_{name}_toread.txt'), 'w', encoding='utf-8') as out:
    for r in toread:
        out.write(f"\n### {r['id']} {r['name']} | {r['country']} | rounds={r['funding_rounds']}\n")
        out.write(f"  -> {r['status']} conf={r.get('confidence')} listed={r.get('listed_entity', '')} {r.get('exchange', '')}:{r.get('ticker', '')} parent={r.get('parent', '')} parent_listing={r.get('parent_listing', '')}\n")
        out.write(f"  evidence: {str(r.get('evidence', ''))[:220]}\n  source: {r.get('source_url', '')[:150]}\n")
print(f'auto-accepted private: {len(auto)} | to read: {len(toread)} | unknown (left blank): {unknown}')
