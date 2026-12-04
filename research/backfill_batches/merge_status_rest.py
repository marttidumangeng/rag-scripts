"""Local only: merge the auto-accepted rows and the hand review of status_rest_toread.txt into
reviews/status_rest.py (DECISIONS). Every to-read row must be accepted, overridden or rejected here,
or the script stops. Usage (from scripts/research): python backfill_batches/merge_status_rest.py"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
REV = os.path.join(HERE, 'reviews')

# Public: the company's own listing (exchange, ticker), checked by hand.
PUBLIC = {
    2296: ('TSE', '6436', ''), 1479: ('SSE', '688165', ''), 400: ('TSE', '6724', ''),
    1575: ('SSE', '600690', ''), 2318: ('SSE', '603298', ''), 2299: ('TSE', '6310', ''),
    2437: ('BSE', '543194', ''), 2293: ('Euronext Amsterdam', 'PHIA', 'also NYSE ADR PHG'),
    1417: ('NASDAQ', 'PONY', ''), 1474: ('HKEX', '6871', ''), 2891: ('Nasdaq Copenhagen', 'SHAPE', ''),
    3061: ('TSE', '1803', ''), 2309: ('NYSE', 'TMO', ''), 106: ('TSE', '7203', ''),
    2056: ('HKEX', '2670', ''), 2090: ('TASE', 'MTRN', ''),
}
INSTITUTION = {854, 133, 162, 1307, 2095, 1979, 2035, 1533,
               1440}  # AIST: our country says US, should be JP (reported, not changed here)
# Subsidiaries whose parent is listed (parent name kept in the note only).
SUBSIDIARY = {1658, 2462, 1669, 1397, 2422, 1459, 1442, 2311, 23, 2363, 2295, 2603, 1206, 1690, 2685,
              1695, 1588, 2140, 837, 35, 2783, 2329, 3051, 2327, 386, 48, 2132, 2362, 421, 1433, 354,
              789, 58, 2442, 1921, 1928, 370, 1618, 1937, 1415, 2072, 1411, 1735, 287, 1421, 1952,
              1622, 2283, 3019, 2521, 1832, 1383, 2328, 414, 3044, 282, 290, 2667, 2075, 217, 192,
              1566, 2101, 2376, 1484, 2459, 325, 2503, 2624}
# Model said subsidiary, but the owner is privately held: private.
SUB_TO_PRIVATE = {2097: 'Robert Bosch GmbH (private)', 1693: 'SSI Schaefer (private)',
                  1436: 'Agile Robots SE (private)', 2082: 'taken private by KKR',
                  2340: 'BILA Group (private)', 1485: 'Bosch group (private)',
                  3052: 'Japan Industrial Partners (private equity)', 2319: 'Hako / Possehl (private)',
                  405: 'RAG-Stiftung (foundation)'}
# Left blank: weak, outdated or contradicted evidence, or a call for Martti.
REJECT = {
    121: 'NASA & GM: weak quote', 2517: 'Navya: insolvent, delisted 2023',
    2447: 'Sprint Autotech: listing is a different entity', 385: 'Catherer/Catheter Precision: check name first',
    1509: 'Drone Delivery Canada: renamed Volatus?', 2513: 'Kokobots NASDAQ KOKO doubtful',
    2024: 'Toread: listing is the parent group', 1427: 'Nachi-Fujikoshi: skip per handover',
    1186: 'TLIBOT NEEQ: open question for Martti',
    1779: 'Ambrogio: owner Zucchetti, ownership not shown', 406: 'Briggo: Costa/Coca-Cola, likely defunct',
    2322: 'Brooks Automation: semiconductor business went private (THL) 2022, evidence is about Azenta',
    410: 'Chowbotics: shut down by DoorDash', 2325: 'DFKI Industrials: spin-off, owner not settled',
    2969: 'Eelume: joint owners', 2378: 'Eternal Robotics: Mojay ownership unclear',
    1925: 'Mechanical Girl: weak quote', 2522: 'Sveaverken: medium', 3045: 'TSC Subsea: medium, chain via Eddyfi',
    2028: 'WUBA: state-owned, no fitting value',
    2723: 'Bionik: deregistered, status unknown', 1879: 'Bioservo: delisting applied, not confirmed',
    1681: 'CRP Robot: filed for HK IPO', 1409: 'Iplusmobot: filed for HK IPO', 2038: 'WYBOT: IPO plans',
    2073: 'EagleSight: weak', 2972: 'ErgoSurg: owner ownership unclear', 2982: 'Fubao: weak',
    3018: 'Russell Robotics: weak', 1587: 'InMoov: personal project', 1648: 'IAI: state-owned',
    1729: 'Onward Robotics: parent unknown', 2919: 'Tailos: unrelated quote', 1993: 'Unimation: defunct',
    1935: 'WORX: quote does not fit', 2925: 'SolarACM: ambiguous quote',
}


def main():
    sys.path.insert(0, REV)
    import status_pass1 as p1  # noqa: E402
    pilot_reject = set(p1.PILOT_REJECT)
    auto = {int(k): v for k, v in json.load(open(os.path.join(REV, 'status_rest_auto.json'), encoding='utf-8')).items()}
    toread = {}
    for block in open(os.path.join(REV, 'status_rest_toread.txt'), encoding='utf-8').read().split('\n### ')[1:]:
        m = re.match(r'(\d+) (.*?) \|', block)
        st = re.search(r'-> (\w+) conf=', block).group(1)
        ev = re.search(r'evidence: (.*)', block).group(1)[:120]
        toread[int(m.group(1))] = (m.group(2), st, ev)
    dec = {}
    for cid, v in auto.items():
        if cid not in pilot_reject:
            dec[cid] = tuple(v)
    handled = set()
    for cid, (name, st, ev) in toread.items():
        if cid in pilot_reject or cid in REJECT:
            handled.add(cid)
            continue
        if cid in PUBLIC:
            ex, tk, note = PUBLIC[cid]
            dec[cid] = ('public', ex, tk, '', False, note)
        elif cid in INSTITUTION:
            dec[cid] = ('institution', '', '', '', False, ev)
        elif cid in SUBSIDIARY:
            assert st == 'subsidiary', (cid, st)
            dec[cid] = ('subsidiary', '', '', '', False, ev)
        elif cid in SUB_TO_PRIVATE:
            dec[cid] = ('private', '', '', '', False, SUB_TO_PRIVATE[cid])
        elif st == 'private':
            dec[cid] = ('private', '', '', '', False, ev)
        else:
            sys.exit(f'unhandled to-read row {cid} {name} ({st})')
        handled.add(cid)
    stray = (set(PUBLIC) | INSTITUTION | SUBSIDIARY | set(SUB_TO_PRIVATE) | set(REJECT)) - set(toread)
    if stray:
        sys.exit(f'ids not in the to-read list: {sorted(stray)}')
    with open(os.path.join(REV, 'status_rest.py'), 'w', encoding='utf-8') as f:
        f.write('"""Status pass rest (2026-12-04): auto-accepted private rows plus the hand review of\n'
                'status_rest_toread.txt. Generated by merge_status_rest.py; edit that, not this."""\n')
        f.write('DECISIONS = {\n')
        for cid in sorted(dec):
            f.write(f'    {cid}: {dec[cid]!r},\n')
        f.write('}\n')
        f.write(f'REJECTED = {dict(sorted(REJECT.items()))!r}\n')
    counts = {}
    for v in dec.values():
        counts[v[0]] = counts.get(v[0], 0) + 1
    print('decisions:', len(dec), counts, '| rejected/left blank:', len(REJECT),
          '| pilot rejects skipped:', len(pilot_reject & (set(toread) | set(auto))))


if __name__ == '__main__':
    main()
