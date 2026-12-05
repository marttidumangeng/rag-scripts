"""Batch K review (worklist lines 1001-1100, rerun 2026-12-03 on the 53 rows that had data on 2026-12-02)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from prune import prune  # noqa: E402

REJECT_ROW = {
    329: '1998 is MicroPort Scientific (parent); MicroPort MedBot dates from 2014',
    2574: 'low confidence, LinkedIn only',
    2690: 'LinkedIn slug "/company/a" is truncated',
    2765: 'low confidence, LinkedIn only (old Fleet Cleaner page)',
    2785: 'low confidence, LinkedIn only',
}
DROP_FIELD = {
    271: {'linkedin_url': 'odd slug "-iron-ox", unverified'},
}
LEADERS = {  # reviewed: current named people with a leadership role, one per line, in English
    1988: 'Samir Menon (Founder & CEO)',
    2750: 'Christopher Helmke (Founder)',
}

prune('K', REJECT_ROW, DROP_FIELD, LEADERS)
