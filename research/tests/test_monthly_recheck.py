"""monthly_recheck: skip-list with retries, abort on a missing skip-list,
existence check fallback and report contents. From scripts/research:

    python -m unittest tests.test_monthly_recheck
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_RESEARCH_DIR = Path(__file__).resolve().parents[1]
if str(_RESEARCH_DIR) not in sys.path:
    sys.path.insert(0, str(_RESEARCH_DIR))

import monthly_recheck as mr  # noqa: E402


def _snap(dirpath: Path, name: str, records: list[dict]) -> str:
    p = dirpath / name
    p.write_text(json.dumps({"records": records}), encoding="utf-8")
    return str(p)


class SkipListTests(unittest.TestCase):
    def test_reachable_record_is_done_error_is_not(self):
        with tempfile.TemporaryDirectory() as d:
            f = _snap(Path(d), "published_recheck_a.json",
                      [{"robot_id": 1, "page_status": "ok"}, {"robot_id": 2, "error": "boom"}])
            self.assertEqual(mr.checked_ids([f]), {1})

    def test_blocked_pages_retry_until_limit(self):
        with tempfile.TemporaryDirectory() as d:
            files = [_snap(Path(d), f"published_recheck_{i}.json", [{"robot_id": 7, "page_status": "blocked"}])
                     for i in range(3)]
            self.assertEqual(mr.checked_ids(files[:2], retry_limit=3), set())
            self.assertEqual(mr.checked_ids(files, retry_limit=3), {7})

    def test_snapshot_glob_matches_old_and_new_names(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("published_recheck_20261111-1326.json", "published_recheck_batch9.json",
                      "published_recheck_monthly_20270101-0930_1.json", "other.json"):
                (Path(d) / n).write_text("{}", encoding="utf-8")
            self.assertEqual(len(mr.snapshot_files(Path(d))), 3)

    def test_aborts_without_snapshots(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(mr.main(["--snapshots-dir", d, "--dry-run"]), 2)
            self.assertEqual(mr.main(["--snapshots-dir", str(Path(d) / "missing"), "--dry-run"]), 2)


class ExistenceTests(unittest.TestCase):
    def test_falls_back_to_model_code_and_ignores_our_sites(self):
        calls = []

        def search(q, num=10):
            calls.append(q)
            if q.startswith('"YK400XG"'):
                return [{"link": "https://global.yamaha-motor.com/a"}, {"link": "https://dealer.example/b"}]
            return [{"link": "https://www.robotaigeek.com/robot/x"}]
        recs = [{"robot_id": 1, "company": "Yamaha Motor", "name": "Yamaha YK-X Series Standard SCARA YK400XG"},
                {"robot_id": 2, "company": "ABB Robotics", "name": "IRB 6740-180/3.2"}]
        unfound, used = mr.existence_check(recs, search=search, pause=0)
        self.assertEqual([u["robot_id"] for u in unfound], [2])
        self.assertEqual(used, 4)
        self.assertTrue(any(c.startswith('"YK400XG" Yamaha') for c in calls))

    def test_cap_stops_searching(self):
        unfound, used = mr.existence_check([{"robot_id": i, "name": f"X{i}"} for i in range(10)],
                                           search=lambda q, num=10: [], cap=3, pause=0)
        self.assertEqual(used, 3)


class ReportTests(unittest.TestCase):
    def test_report_lists_findings_and_says_report_only(self):
        checked = [{"robot_id": 5, "company": "KUKA", "name": "KR 1", "priority": "high", "url": "https://k",
                    "reasons": ["discontinued"], "freshness": {"quote": "no longer available", "spec_conflicts": []}},
                   {"robot_id": 6, "company": "KUKA", "name": "KR 2", "priority": "medium", "reasons": ["x"],
                    "freshness": {"spec_conflicts": [{"field": "payload_kg", "ours": "10", "page": "20 kg"}]}},
                   {"robot_id": 7, "error": "boom"}]
        md = mr.build_report(today="2027-01-01", cutoff="2026-10-03", eligible=100, already=90, checked=checked,
                             carried=4, companies=[{"company_id": 1, "name": "M", "reasons": ["website dead"]}],
                             unfound=[{"robot_id": 9, "company": "ABB", "name": "IRB 1", "how": "name", "links": []}],
                             stats={"gemini_calls": 2}, exist_searches=3, spend=None, snapshots=[])
        self.assertIn("REPORT ONLY", md)
        self.assertIn("Carried to next run (over the cap or stopped early): 4", md)
        self.assertIn("#5 KUKA / KR 1: discontinued", md)
        self.assertIn("#9 ABB / IRB 1", md)
        self.assertIn("payload_kg ours 10 page 20 kg", md)
        self.assertIn("errors: 1", md)


if __name__ == "__main__":
    unittest.main()
