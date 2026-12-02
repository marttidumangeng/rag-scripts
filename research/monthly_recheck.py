"""Monthly freshness re-check of published robots: one report-only run per month.

Martti (2026-12-02): "make re-check recurring every month". This wraps
recheck_published.py so a scheduled session can run the whole month in one
command, with nothing kept in a scratchpad:

  1. Robots published at least --older-than-days ago (90) that no earlier run
     has checked. A robot counts as checked once a snapshot holds a record for
     it without an error and with a reachable page; a robot whose page was
     unreachable or blocked is retried in later months, up to --retry-limit
     times in all.
  2. The freshness re-check (recheck_published.PublishedRecheck) on them, in
     chunks of --batch-size, each chunk saved to its own snapshot after every
     robot, so a run cut off half-way resumes next time.
  3. An existence check on every checked name: exact-name web search, then
     model code + maker when the name finds nothing outside our own sites.
     Invented variants were the biggest finding of the November re-check, and
     the freshness re-check alone cannot see them.
  4. One Markdown review file for the month (high-priority flags, names found
     nowhere else, maker website problems, spec conflicts, paid calls and the
     carry-over to next month).

It WRITES NOTHING to the site. Every fix is decided afterwards with Martti.

Hard caps per run: --max-robots (2000), --max-gemini (2000) and
--max-searches (300) for the re-check, --max-exist-searches (2600) for the
existence check, plus spend_guard's daily budget on every Gemini call
(SpendBudgetExceeded stops the run). Robots over the cap are carried to the
next run and counted in the report.

The skip-list lives in --snapshots-dir (default: the primary checkout's
research/output). The run aborts before any paid call if that folder is
missing or holds no snapshots, because an empty skip-list would re-check (and
pay for) every published robot again.

Run from scripts/research (or a worktree's research folder):
  export PYTHONIOENCODING=utf-8
  python monthly_recheck.py --dry-run          # counts only, no paid calls
  python monthly_recheck.py                    # the monthly run
Env: IMPORT_SYNC_API_BASE_URL, IMPORT_SYNC_API_KEY, SERPER_API_KEY, GEMINI_API_KEY
(missing ones are read from ../../robotaigeek-server/.env).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
from collections import Counter
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import recheck_published as rp  # noqa: E402
from recheck_company_funding import load_env_file, serper_search  # noqa: E402

DEFAULT_SNAPSHOTS_DIR = Path("C:/Github_Personal/robot-ai-geek/scripts/research/output")
SNAPSHOT_GLOB = "published_recheck_*.json"
RETRYABLE_PAGE = {"unreachable", "blocked"}
OURS = ("robotaigeek.com", "robotageintelligence.com")


# ---------------------------------------------------------------------------
# Skip-list
# ---------------------------------------------------------------------------

def snapshot_files(snapshots_dir: Path) -> list[str]:
    return sorted(glob.glob(str(snapshots_dir / SNAPSHOT_GLOB)))


def checked_ids(files: list[str], retry_limit: int = 3) -> set[int]:
    """Robot ids no run needs to check again.

    Done = a record without an error whose page was reachable, or a robot whose
    page was unreachable/blocked in `retry_limit` records already (a site that
    blocks us every month is reported once, not paid for forever)."""
    done: set[int] = set()
    page_failures: Counter = Counter()
    for path in files:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for rec in data.get("records", []):
            rid = rec.get("robot_id")
            if not rid or rec.get("error"):
                continue
            rid = int(rid)
            if rec.get("page_status") in RETRYABLE_PAGE:
                page_failures[rid] += 1
                if page_failures[rid] >= retry_limit:
                    done.add(rid)
            else:
                done.add(rid)
    return done


# ---------------------------------------------------------------------------
# Existence check
# ---------------------------------------------------------------------------

def model_code(name: str) -> str | None:
    toks = [t for t in re.findall(r"[A-Za-z]*\d[\w./-]*", name or "") if len(t) >= 3]
    return max(toks, key=len) if toks else None


def existence_check(records: list[dict[str, Any]], *, search: Callable[..., list[dict[str, Any]]] = serper_search,
                    cap: int = 2600, pause: float = 0.3) -> tuple[list[dict[str, Any]], int]:
    """Names (or model codes) with at most one hit outside our own sites.

    Exact name first; when that finds nothing, the longest model code plus the
    maker's first word (long descriptive names like "Yamaha YK-X Series Standard
    SCARA YK400XG" defeat an exact search while the code alone is found)."""
    used = 0
    unfound: list[dict[str, Any]] = []

    def hits(q: str) -> list[dict[str, Any]]:
        nonlocal used
        used += 1
        if pause:
            time.sleep(pause)
        return [x for x in (search(q, num=10) or []) if not any(o in (x.get("link") or "") for o in OURS)]

    for r in records:
        name = (r.get("name") or "").strip()
        if not name or r.get("error") or r.get("skipped") or used >= cap:
            continue
        ext, how = hits(f'"{name}"'), "name"
        if len(ext) <= 1 and used < cap:
            code = model_code(name)
            if code:
                maker = (r.get("company") or "").split()[0] if r.get("company") else ""
                ext, how = hits(f'"{code}" {maker}'.strip()), f"code {code}"
        if len(ext) <= 1:
            unfound.append({"robot_id": r.get("robot_id"), "company": r.get("company"), "name": name, "how": how,
                            "links": [x.get("link") for x in ext[:3]]})
    return unfound, used


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def spec_conflicts(records: list[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    out = []
    for r in records:
        if r.get("priority") not in ("high", "medium"):
            continue
        for c in (r.get("freshness") or {}).get("spec_conflicts") or []:
            if rp.real_conflict(c):
                out.append((r, c))
    return out


def build_report(*, today: str, cutoff: str, eligible: int, already: int, checked: list[dict[str, Any]],
                 carried: int, companies: list[dict[str, Any]], unfound: list[dict[str, Any]],
                 stats: dict[str, Any], exist_searches: int, spend: Any, snapshots: list[str]) -> str:
    ok = [r for r in checked if not r.get("error") and not r.get("skipped")]
    high = [r for r in ok if r.get("priority") == "high"]
    medium = [r for r in ok if r.get("priority") == "medium"]
    pages = Counter(r.get("page_status") for r in ok if r.get("page_status"))
    makers = [c for c in companies if c.get("reasons")]
    conflicts = spec_conflicts(ok)
    L = [f"# Monthly published re-check — {today}", "",
         "REPORT ONLY: nothing on the site was changed. Every fix below needs Martti's approval.", "",
         "## Summary", "",
         f"- Cutoff: published on or before {cutoff} (90 days).",
         f"- Eligible published robots: {eligible}; already checked in earlier runs: {already}.",
         f"- Checked this run: {len(ok)} (errors: {sum(1 for r in checked if r.get('error'))}).",
         f"- Carried to next run (over the cap or stopped early): {carried}.",
         f"- Flags: {len(high)} high, {len(medium)} medium; makers with website problems: {len(makers)}.",
         f"- Names found nowhere outside our sites: {len(unfound)}.",
         f"- Spec conflicts after unit rules: {len(conflicts)}.",
         f"- Pages: {dict(pages)}.",
         f"- Paid calls: Gemini {stats.get('gemini_calls', 0)}, re-check searches {stats.get('searches', 0)}, "
         f"existence searches {exist_searches}, scrape rescues {stats.get('scrape_rescues', 0)}.",
         f"- Gemini ledger: {json.dumps(spend, default=str)}.",
         f"- Snapshots: {', '.join(Path(s).name for s in snapshots) or 'none'}.", ""]
    L += ["## High priority (verify on the maker page before acting)", ""]
    for r in high:
        fr = r.get("freshness") or {}
        L.append(f"- #{r.get('robot_id')} {r.get('company')} / {r.get('name')}: {'; '.join(r.get('reasons', []))}"
                 f" — {r.get('url')}" + (f" — quote: \"{fr.get('quote')}\"" if fr.get("quote") else ""))
    L += ["" if high else "- none", "", "## Names found nowhere outside our sites (possible invented variants)", ""]
    for u in unfound:
        L.append(f"- #{u['robot_id']} {u['company']} / {u['name']} ({u['how']}; hits: {u['links'] or 'none'})")
    L += ["" if unfound else "- none", "", "## Maker website problems", ""]
    for c in makers:
        L.append(f"- #{c.get('company_id')} {c.get('name')}: {'; '.join(c.get('reasons', []))} — {c.get('website')}")
    L += ["" if makers else "- none", "", "## Spec conflicts (our value vs the maker's page)", ""]
    for r, c in conflicts:
        L.append(f"- #{r.get('robot_id')} {r.get('company')} / {r.get('name')}: {c.get('field')} ours {c.get('ours')}"
                 f" page {c.get('page')} — \"{str(c.get('quote') or '')[:140]}\"")
    L += ["" if conflicts else "- none", "", "## Medium priority", ""]
    for r in medium:
        L.append(f"- #{r.get('robot_id')} {r.get('company')} / {r.get('name')}: {'; '.join(r.get('reasons', []))}")
    if not medium:
        L.append("- none")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

def write_snapshot(path: Path, job: rp.PublishedRecheck, cutoff: str, eligible: int) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps({"run_id": job.run_id, "cutoff": cutoff, "eligible": eligible,
                               "stats": asdict(job.stats), "companies": list(job.companies.values()),
                               "records": job.records}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--older-than-days", type=int, default=90)
    ap.add_argument("--max-robots", type=int, default=2000, help="robots re-checked this run (default 2000)")
    ap.add_argument("--batch-size", type=int, default=300, help="robots per snapshot (default 300)")
    ap.add_argument("--max-gemini", type=int, default=2000, help="Gemini calls this run (default 2000)")
    ap.add_argument("--max-searches", type=int, default=300, help="re-check searches this run (default 300)")
    ap.add_argument("--max-exist-searches", type=int, default=2600, help="existence-check searches (default 2600)")
    ap.add_argument("--retry-limit", type=int, default=3, help="tries for unreachable/blocked pages (default 3)")
    ap.add_argument("--snapshots-dir", default=str(DEFAULT_SNAPSHOTS_DIR))
    ap.add_argument("--dry-run", action="store_true", help="counts only; no paid calls, nothing written")
    args = ap.parse_args(argv)

    load_env_file()
    snaps_dir = Path(args.snapshots_dir)
    files = snapshot_files(snaps_dir)
    if not snaps_dir.is_dir() or not files:
        print(f"ABORT: no earlier snapshots in {snaps_dir} — the skip-list would be empty and every published "
              f"robot would be re-checked and paid for. Fix --snapshots-dir.", file=sys.stderr)
        return 2
    for key in ("IMPORT_SYNC_API_BASE_URL", "IMPORT_SYNC_API_KEY"):
        if not os.environ.get(key):
            print(f"missing env {key}", file=sys.stderr)
            return 2

    from api_client import ResearchApiClient
    api = ResearchApiClient()
    today = date.today().isoformat()
    cutoff = (date.today() - timedelta(days=args.older_than_days)).isoformat()
    rows = rp.stale_robots(api, cutoff)
    done = checked_ids(files, args.retry_limit)
    left = rp.order_by_company([r for r in rows if r["id"] not in done])
    target = left[: max(0, args.max_robots)]
    print(f"monthly re-check {today}: {len(rows)} published on or before {cutoff}; {len(rows) - len(left)} already "
          f"checked ({len(files)} snapshots); {len(left)} to check; this run {len(target)}; "
          f"carried {len(left) - len(target)}", flush=True)
    if args.dry_run:
        print("DRY RUN - no paid calls, nothing written")
        return 0
    if not target:
        report = build_report(today=today, cutoff=cutoff, eligible=len(rows), already=len(rows) - len(left),
                              checked=[], carried=0, companies=[], unfound=[], stats={}, exist_searches=0,
                              spend=None, snapshots=[])
        out = snaps_dir / f"monthly_recheck_{today}.md"
        out.write_text(report, encoding="utf-8")
        print(f"nothing to check; report: {out}")
        return 0
    if not os.environ.get("GEMINI_API_KEY") or not os.environ.get("SERPER_API_KEY"):
        print("missing env GEMINI_API_KEY or SERPER_API_KEY", file=sys.stderr)
        return 2

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    checked: list[dict[str, Any]] = []
    companies: dict[int, dict[str, Any]] = {}
    totals: Counter = Counter()
    written: list[str] = []
    gemini_left, search_left = args.max_gemini, args.max_searches
    stopped = False
    for n, i in enumerate(range(0, len(target), max(1, args.batch_size)), 1):
        chunk = target[i: i + args.batch_size]
        job = rp.PublishedRecheck(api, max_gemini=gemini_left, max_searches=search_left,
                                  run_id=f"monthly-{stamp}-{n}")
        path = snaps_dir / f"published_recheck_monthly_{stamp}_{n}.json"
        job.checkpoint = lambda job=job, path=path: write_snapshot(path, job, cutoff, len(rows))
        job.run(chunk, limit=len(chunk))
        write_snapshot(path, job, cutoff, len(rows))
        written.append(str(path))
        checked += job.records
        companies.update({k: v for k, v in job.companies.items() if k is not None})
        for k, v in asdict(job.stats).items():
            totals[k] += v
        gemini_left -= job.stats.gemini_calls
        search_left -= job.stats.searches
        print(job.summary(), flush=True)
        if len(job.records) < len(chunk):  # SpendBudgetExceeded or a cut-off run
            stopped = True
            break
    carried = len(left) - sum(1 for r in checked if not r.get("error"))
    unfound, exist_used = existence_check(checked, cap=args.max_exist_searches)
    try:
        import spend_guard
        spend = spend_guard.status()
    except Exception:  # noqa: BLE001
        spend = None
    report = build_report(today=today, cutoff=cutoff, eligible=len(rows), already=len(rows) - len(left),
                          checked=checked, carried=carried, companies=list(companies.values()), unfound=unfound,
                          stats=dict(totals), exist_searches=exist_used, spend=spend, snapshots=written)
    out = snaps_dir / f"monthly_recheck_{today}.md"
    out.write_text(report, encoding="utf-8")
    print(f"\nreport: {out}\nchecked {len(checked)}, carried {carried}, unfound names {len(unfound)}, "
          f"existence searches {exist_used}{' (STOPPED EARLY)' if stopped else ''}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
