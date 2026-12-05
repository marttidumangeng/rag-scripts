"""Dry run only: decide each company's listing status from search evidence. Writes nothing to prod.

Usage (from scripts/research):
  python backfill_batches/listing_check.py <ids.txt> <out.json>

Per company: one Serper query (knowledge panel + snippets), our own notes, any funding rounds on record,
then one plain Gemini Flash call (no search grounding) through spend_guard. The model must quote its
evidence; a quote that is not in the evidence text downgrades the row to 'unknown'.

Status values (proposed):
  public       the company's OWN shares are listed (exchange + ticker of that entity)
  subsidiary   owned by a group whose shares are listed; the company itself is not
  institution  university, research institute, government agency
  private      positive evidence it is privately held (startup, VC-funded, private parent, taken private)
  unknown      not enough evidence: leave blank
"""
import json
import os
import re
import sys
import time

import requests

sys.stdout.reconfigure(encoding='utf-8')
os.chdir(r'C:\Github_Personal\robot-ai-geek\scripts\research')
sys.path.insert(0, os.getcwd())
from load_env import load_research_env  # noqa: E402

load_research_env(local=False)
import spend_guard  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
SNAP = {str(r['id']): r for r in json.load(open(os.path.join(DATA, 'companies_snapshot.json'), encoding='utf-8'))}
FUND = json.load(open(os.path.join(DATA, 'funding_companies.json'), encoding='utf-8'))
STATUSES = {'public', 'subsidiary', 'institution', 'private', 'unknown'}

PROMPT = """You classify a robotics company's ownership for a public directory. Wrong answers are worse than 'unknown'.

Return JSON only:
{"status": "public|subsidiary|institution|private|unknown",
 "listed_entity": "exact name of the listed entity, or ''",
 "exchange": "short code (NASDAQ, NYSE, SSE, SZSE, HKEX, TSE, KRX, KOSDAQ, TWSE, SIX, XETRA, EPA, LSE...) or ''",
 "ticker": "ticker on that exchange or ''",
 "parent": "owning group's name, or ''",
 "parent_listing": "parent's exchange:ticker if the parent is listed, else ''",
 "evidence": "one short verbatim quote copied from the evidence below",
 "source_url": "URL of the evidence block the quote comes from",
 "confidence": "high|medium|low"}

Rules:
- public: ONLY when the listed entity is this company itself (same company or its own holding name). If the listing belongs to a parent group, it is NOT public.
- subsidiary: owned by another group AND that group is listed. Owned by a privately held group = private.
- institution: university, research institute, national lab, government agency.
- private: positive evidence it is privately held: startup, venture rounds with no IPO since, 'privately held', acquired by a private owner, taken private / delisted.
- A delisting or a take-private after a listing means it is no longer public.
- If the evidence does not settle it, answer unknown. Never use memory for tickers: they must appear in the evidence.
- evidence must be copied character for character from the evidence text.
"""


def serper(q):
    key = os.environ.get('SERPER_API_KEY', '')
    if not key:
        return {}
    try:
        r = requests.post('https://google.serper.dev/search', timeout=15,
                          headers={'X-API-KEY': key, 'Content-Type': 'application/json'}, json={'q': q, 'num': 8})
        return r.json() if r.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {}


def evidence(row):
    blocks = []
    notes = (row.get('notes') or '').strip()
    if notes:
        blocks.append(('our-notes', f"[OUR NOTES]\n{notes[:1500]}"))
    for f in FUND.get(str(row['id']), [])[:4]:
        blocks.append((f.get('source') or 'funding', f"[FUNDING ROUND ON RECORD] {f.get('on')} {f.get('summary')}\nURL: {f.get('source')}"))
    s = serper(f'"{row["name"]}" stock ticker OR "parent company" OR "subsidiary of" OR "privately held"')
    s2 = serper(f'{row["name"]} listed shares stock exchange owner')
    organic = (s.get('organic') or [])[:8] + (s2.get('organic') or [])[:6]
    kg = s.get('knowledgeGraph') or s2.get('knowledgeGraph') or {}
    if kg:
        attrs = '\n'.join(f'- {k}: {v}' for k, v in (kg.get('attributes') or {}).items())
        blocks.append(('google-knowledge-panel', f"[GOOGLE KNOWLEDGE PANEL] {kg.get('title', '')} ({kg.get('type', '')})\n{kg.get('description', '')}\n{attrs}\nURL: google-knowledge-panel"))
    for it in organic:
        blocks.append((it.get('link', ''), f"[SEARCH] {it.get('title', '')}\nURL: {it.get('link', '')}\n{it.get('snippet', '')}"))
    return blocks


def norm(t):
    return re.sub(r'\s+', ' ', (t or '')).strip().lower()


def classify(row, gclient):
    from google.genai import types
    blocks = evidence(row)
    text = '\n\n'.join(b for _, b in blocks)
    ours = {k: row.get(k) for k in ('name', 'website', 'company_status', 'stock_exchange', 'stock_ticker', 'company_maturity')}
    ours['country'] = (row.get('country') or {}).get('code')
    prompt = f"{PROMPT}\n\nCompany on our record: {json.dumps(ours, ensure_ascii=False)}\n\n--- Evidence ---\n{text}"
    resp = gclient.models.generate_content(
        model='models/gemini-2.5-flash', contents=prompt[:30000],
        config=types.GenerateContentConfig(temperature=0.0, response_mime_type='application/json',
                                           max_output_tokens=800,
                                           thinking_config=types.ThinkingConfig(thinking_budget=0)))
    try:
        out = json.loads(resp.text or '{}')
        if isinstance(out, list):
            out = out[0] if out and isinstance(out[0], dict) else {}
    except ValueError:
        out = {}
    if out.get('status') not in STATUSES:
        out = {'status': 'unknown', 'why': 'unparseable model answer'}
    if out['status'] != 'unknown':
        q = norm(out.get('evidence'))
        if len(q) < 8 or q not in norm(text):
            out = {**out, 'status': 'unknown', 'why': f"quote not found in evidence (model said {out['status']})"}
        elif out['status'] == 'public' and not (out.get('ticker') and norm(out['ticker']) in norm(text)):
            out = {**out, 'status': 'unknown', 'why': 'ticker not in evidence (model said public)'}
    return out, len(blocks)


def main():
    ids = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
    gclient = spend_guard.client(api_key=os.environ['GEMINI_API_KEY'], http_options={'api_version': 'v1beta'})
    # Each row is appended to <out>.jsonl as it finishes, so a stopped run resumes where it left off.
    partial = sys.argv[2] + 'l'
    out = []
    if os.path.exists(partial):
        out = [json.loads(l) for l in open(partial, encoding='utf-8') if l.strip()]
    done = {str(r['id']) for r in out}
    if done:
        print('resuming:', len(done), 'already done')
    sink = open(partial, 'a', encoding='utf-8')
    for i, cid in enumerate(ids, 1):
        if cid in done:
            continue
        row = SNAP.get(cid)
        if not row:
            print('missing from snapshot', cid)
            continue
        try:
            res, nblocks = classify(row, gclient)
        except spend_guard.SpendBudgetExceeded:
            print('daily Gemini budget reached; stopping')
            break
        except Exception as e:  # noqa: BLE001
            res, nblocks = {'status': 'unknown', 'why': f'error {e}'}, 0
        rec = {'id': row['id'], 'name': row['name'], 'country': (row.get('country') or {}).get('code'),
               'current': {k: row.get(k) for k in ('company_status', 'stock_exchange', 'stock_ticker', 'company_maturity')},
               'funding_rounds': len(FUND.get(cid, [])), 'evidence_blocks': nblocks, **res}
        out.append(rec)
        sink.write(json.dumps(rec, ensure_ascii=False) + '\n')
        sink.flush()
        print(f"{i}/{len(ids)} {row['id']} {row['name'][:40]}: {res['status']} {res.get('exchange', '')}:{res.get('ticker', '')} {res.get('parent', '')}")
        time.sleep(0.2)
    json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('status:', json.dumps(spend_guard.status()))


if __name__ == '__main__':
    main()
