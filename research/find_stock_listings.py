"""
Find which published companies are themselves listed on a stock exchange, from Google's knowledge
panel (via Serper), and optionally write stock_exchange / stock_ticker / company_status=public /
company_maturity=public_company.

A ticker is accepted only when the knowledge panel names this company (legal suffixes ignored), so a
subsidiary of a listed group (Comau -> Stellantis, Omron Robotics -> OMRON Corp) does not get its
parent's ticker, and a "(Robotics Division)" row never does. Everything else goes to the report for a
person to look at.

Cost: one Serper query per company (~US$0.001). --max-queries is a hard stop.

Usage (from scripts/research):
  python find_stock_listings.py --companies-json snapshot.json --out listings.json            # report only
  python find_stock_listings.py --companies-json snapshot.json --out listings.json --apply    # write accepted
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
from typing import Any

if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from load_env import load_research_env  # noqa: E402

load_research_env(local="--local" in sys.argv)

import requests  # noqa: E402

from backfill_company_info import held_back_fields  # noqa: E402

# Google's exchange codes -> the short codes we store (unknown codes are kept as Google gives them).
EXCHANGE_CODES = {
    "NASDAQ": "NASDAQ", "NYSE": "NYSE", "NYSEAMERICAN": "NYSE American", "NYSEARCA": "NYSE Arca",
    "HKG": "HKEX", "TYO": "TSE", "SHA": "SSE", "SHE": "SZSE", "KRX": "KRX", "KOSDAQ": "KOSDAQ",
    "TPE": "TWSE", "TWO": "TPEx", "SWX": "SIX", "ETR": "XETRA", "FRA": "FRA", "EPA": "Euronext Paris",
    "AMS": "Euronext Amsterdam", "EBR": "Euronext Brussels", "BIT": "Borsa Italiana", "BME": "BME",
    "LON": "LSE", "STO": "Nasdaq Stockholm", "CPH": "Nasdaq Copenhagen", "HEL": "Nasdaq Helsinki",
    "OSL": "Oslo Bors", "TSE": "TSX", "CVE": "TSXV", "ASX": "ASX", "NSE": "NSE", "BOM": "BSE",
    "SGX": "SGX", "TLV": "TASE", "VIE": "Wiener Borse", "WSE": "GPW", "OTCMKTS": "OTC",
}
# Serper's knowledge panel carries the listing in its "type": {"title": "Tesla Inc", "type": "NASDAQ: TSLA"}.
_PANEL_TYPE = re.compile(r'^\s*([A-Z][A-Za-z ]{1,15}?)\s*:\s*([A-Z0-9][A-Z0-9.\-]{0,11})\s*$')
_STOCK_LINE = re.compile(r'^\s*([A-Z0-9][A-Z0-9.\-]{0,11})\s*\(\s*([A-Z][A-Za-z ]{1,15})\s*\)')
_LEGAL_WORDS = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "ag",
                "se", "sa", "nv", "bv", "gmbh", "spa", "ab", "asa", "oyj", "as", "kk", "llc", "holdings",
                "holding", "group", "the"}


def norm_name(name: str) -> str:
    """'Agility Robotics, Inc.' -> 'agility robotics'; 'Seiko Epson Corp' -> 'seiko epson'."""
    words = re.findall(r'[a-z0-9]+', (name or '').lower())
    return ' '.join(w for w in words if w not in _LEGAL_WORDS)


def _exchange(code: str) -> str:
    return EXCHANGE_CODES.get(code.replace(' ', '').upper(), code.strip())


def parse_panel_type(text: str) -> tuple[str, str] | None:
    """'NASDAQ: AGLT' -> ('NASDAQ', 'AGLT'); 'TYO: 6954' -> ('TSE', '6954')."""
    m = _PANEL_TYPE.match(text or '')
    return (_exchange(m.group(1)), m.group(2)) if m else None


def parse_stock_line(text: str) -> tuple[str, str] | None:
    """'AGLT (NASDAQ) US$7.17 ...' -> ('NASDAQ', 'AGLT')."""
    m = _STOCK_LINE.match(text or '')
    return (_exchange(m.group(2)), m.group(1)) if m else None


def same_company(ours: str, panel: str) -> bool:
    """The panel names this company, not a parent group or a namesake. A row for a division of a group
    ('Yamaha Motor Co., Ltd. (Robotics Division)') is never a match: the listing is the group's."""
    if re.search(r'\bdivision\b|\bsubsidiary\b', ours, re.I):
        return False
    a, b = norm_name(ours), norm_name(panel)
    if not a or not b:
        return False
    if a == b:
        return True
    # 'Epson (Seiko Epson Corporation)' vs 'Seiko Epson Corp'; 'Tesla' vs 'Tesla Motors' is NOT enough on
    # one word, so the contained name needs two words.
    short, long_ = sorted((a, b), key=len)
    return len(short.split()) >= 2 and f' {short} ' in f' {long_} '


def knowledge_panel(name: str, api_key: str) -> dict[str, Any]:
    resp = requests.post("https://google.serper.dev/search", timeout=15,
                         headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
                         json={"q": f'"{name}" stock', "num": 5})
    if resp.status_code in (400, 401, 402, 403, 429):
        raise SystemExit(f"Serper refused the query (HTTP {resp.status_code}); stopping.")
    resp.raise_for_status()
    return resp.json().get("knowledgeGraph") or {}


# Home country of each exchange. US exchanges and HKEX list companies from everywhere (Baidu, Elbit,
# UBTech), so they are left out; any other exchange in a different country from the company is a
# namesake (Miko India -> Miko NV Brussels; Bosch Germany -> Bosch Ltd India), found in the
# 2026-11-25 full scan. Namesakes on a US exchange (HCI Japan -> HCI Group NYSE) still need --exclude-ids.
EXCHANGE_COUNTRY = {
    "TSE": "JP", "SSE": "CN", "SZSE": "CN", "KRX": "KR", "KOSDAQ": "KR", "TWSE": "TW", "TPEx": "TW",
    "SIX": "CH", "XETRA": "DE", "FRA": "DE", "Euronext Paris": "FR", "Euronext Amsterdam": "NL",
    "Euronext Brussels": "BE", "Borsa Italiana": "IT", "BME": "ES", "LSE": "GB", "Nasdaq Stockholm": "SE",
    "Nasdaq Copenhagen": "DK", "Nasdaq Helsinki": "FI", "Oslo Bors": "NO", "TSX": "CA", "TSXV": "CA",
    "ASX": "AU", "NSE": "IN", "BSE": "IN", "SGX": "SG", "TASE": "IL", "Wiener Borse": "AT", "GPW": "PL",
}


def _country_code(company: dict[str, Any]) -> str:
    c = company.get("country")
    return ((c or {}).get("code") if isinstance(c, dict) else (c or "")) or ""


def classify(company: dict[str, Any], kg: dict[str, Any]) -> dict[str, Any]:
    attrs = kg.get("attributes") or {}
    stock_text = next((v for k, v in attrs.items() if k.lower().startswith("stock price")), "")
    listing = parse_panel_type(kg.get("type", "")) or parse_stock_line(stock_text)
    row = {
        "id": company["id"], "name": company["name"], "website": company.get("website") or "",
        "kg_title": kg.get("title", ""), "kg_type": kg.get("type", ""), "stock_text": stock_text,
        "exchange": listing[0] if listing else "", "ticker": listing[1] if listing else "",
    }
    if not listing:
        row["verdict"] = "not_listed_or_unknown"
    elif listing[0] == "OTC" or re.search(r'\bADRs?\b', kg.get("title", "")):
        # A US over-the-counter ADR (YASKY, FANUY, ABBNY), not the home listing (TSE 6506): a person
        # looks the home listing up. A Japan- or Germany-located search returned no panel at all.
        row["verdict"] = "review"
    elif EXCHANGE_COUNTRY.get(listing[0]) and _country_code(company) \
            and EXCHANGE_COUNTRY[listing[0]] != _country_code(company).upper():
        row["verdict"] = "review"      # a foreign home exchange: a namesake, not this company
    elif same_company(company["name"], kg.get("title", "")):
        row["verdict"] = "accept"
    else:
        row["verdict"] = "review"      # a ticker, but the panel names another company (often the parent)
    return row


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--companies-json", required=True, help="JSON list of companies (id, name, website, ...)")
    p.add_argument("--out", required=True, help="Where to write the report (JSON)")
    p.add_argument("--ids-file", default="", help="Only these company ids (one per line, # comments allowed)")
    p.add_argument("--exclude-ids", default="",
                   help="Company ids a person ruled out (namesakes on a US exchange), one per line")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--max-queries", type=int, default=2500, help="Hard stop on paid Serper queries")
    p.add_argument("--apply", action="store_true", help="Write the accepted listings to the API")
    p.add_argument("--local", action="store_true")
    p.add_argument("--delay", type=float, default=0.2)
    args = p.parse_args()

    api_key = os.environ.get("SERPER_API_KEY", "")
    if not api_key:
        raise SystemExit("SERPER_API_KEY is not set")
    companies = json.load(open(args.companies_json, encoding="utf-8"))
    if args.ids_file:
        wanted = [int(ln.split('#')[0]) for ln in open(args.ids_file, encoding="utf-8") if ln.split('#')[0].strip()]
        by_id = {c["id"]: c for c in companies}
        companies = [by_id[i] for i in wanted if i in by_id]
    if args.exclude_ids:
        excluded = {int(ln.split('#')[0]) for ln in open(args.exclude_ids, encoding="utf-8") if ln.split('#')[0].strip()}
        companies = [c for c in companies if c["id"] not in excluded]
    companies = [c for c in companies if not (c.get("stock_ticker") or "").strip()]
    if args.limit:
        companies = companies[: args.limit]
    if len(companies) > args.max_queries:
        raise SystemExit(f"{len(companies)} companies exceed --max-queries {args.max_queries}; narrow the list")

    client = None
    if args.apply:
        from api_client import ResearchApiClient
        client = ResearchApiClient()

    rows, counts = [], {}
    for i, company in enumerate(companies, 1):
        row = classify(company, knowledge_panel(company["name"], api_key))
        if args.apply and row["verdict"] == "accept":
            try:
                live = client.get_company(company["id"])
                held = held_back_fields(live.get("notes") or "")
                if (live.get("stock_ticker") or "").strip() or "company_status" in held:
                    row["verdict"] = "skipped_existing_or_held"
                else:
                    patch = {"stock_exchange": row["exchange"], "stock_ticker": row["ticker"],
                             "company_status": "public", "company_maturity": "public_company"}
                    client.patch_company(company["id"], patch)
                    row["verdict"] = "applied"
            except requests.RequestException as exc:
                # One slow API answer (a 120 s read timeout on 2026-11-25) must not end the run; a rerun
                # skips the companies already written.
                row["verdict"] = "error"
                row["error"] = str(exc)[:200]
                print(f"  ERROR {company['name']}: {row['error']}")
        rows.append(row)
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
        if row["ticker"]:
            print(f"[{i}/{len(companies)}] {row['verdict']:<8} {company['name']} -> {row['exchange']}: "
                  f"{row['ticker']}  (panel: {row['kg_title']})")
        time.sleep(args.delay)

    json.dump(rows, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{len(rows)} companies, {len(rows)} Serper queries (~US${len(rows) * 0.001:.2f}): {counts}")
    print(f"Report: {args.out}")


if __name__ == "__main__":
    main()
