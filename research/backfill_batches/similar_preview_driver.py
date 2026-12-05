
# --- read-only preview driver (appended after common/company_similar.py) ---
from common.models import Company as _C
_idx = build_index()
print('INDEX companies:', len(_idx['vec']))
_names = ['Agility Robotics', 'Universal Robots', 'Unitree', 'UBTECH', 'Pudu', 'Boston Dynamics',
          'Gausium', 'DJI', 'Intuitive', 'Locus Robotics', 'Ecovacs', 'Fanuc']
_names_by_id = dict(_C.objects.filter(id__in=_idx['vec']).values_list('id', 'name'))
for _n in _names:
    _hits = [cid for cid, nm in _names_by_id.items() if nm.lower().startswith(_n.lower())]
    for _cid in _hits[:1]:
        _r = rank_similar(_idx, _cid, 6)
        print(f"\nANCHOR {_cid} {_names_by_id[_cid]} ({_idx['robots'][_cid]} robots)")
        for cid, score, shared in _r:
            print(f"   {score:.3f} {cid} {_names_by_id.get(cid)} ({_idx['robots'].get(cid)}) {dict((k, len(v)) for k, v in shared.items())}")
_tops, _sixth = [], []
for _cid in _idx['vec']:
    _r = rank_similar(_idx, _cid, 6)
    if _r:
        _tops.append((_r[0][1], _cid, len(_r)))
        _sixth.append(_r[-1][1])
_tops.sort()
_s = sorted(t[0] for t in _tops)
print('\nTOP SCORE percentiles p5/p25/p50/p75:', [round(_s[int(len(_s) * q)], 3) for q in (0.05, 0.25, 0.5, 0.75)])
_x = sorted(_sixth)
print('SIXTH SCORE percentiles p5/p25/p50/p75:', [round(_x[int(len(_x) * q)], 3) for q in (0.05, 0.25, 0.5, 0.75)])
print('LOWEST TOP SCORES:')
for sc, cid, k in _tops[:20]:
    r = rank_similar(_idx, cid, 6)
    print(f"   {sc:.3f} {cid} {_names_by_id.get(cid)} ({_idx['robots'][cid]}) -> {_names_by_id.get(r[0][0])} | 6th {r[-1][1]:.3f} {_names_by_id.get(r[-1][0])}")
print('COMPANIES WITH NO MATCH:', len(_idx['vec']) - len(_tops), 'of', len(_idx['vec']))
