"""k_min per source for Eq. 8 (k_s in [k_min, 1]): the tightest standard class for the source's type, as a
fraction of its interval half-width. resistance IEC 60062 code F (+-1 %), capacitance code G (+-2 %), inductance code
J (+-5 %), length ISO 2768-1 class f (0.5-2000 mm); every other source (inertia, default-tier without such a class):
0.1. Capped at 1 (a source already at or below its tightest class is not tightened). Writes kmin.csv.
usage: python -B kmin.py <export dir>"""
import csv
import os
import sys
from fractions import Fraction as Fr

import duckdb

D = sys.argv[1].replace('\\', '/')
OUT = os.path.dirname(os.path.abspath(__file__))
LIB = {'MSL': 'msl', 'Buildings': 'buildings', 'AixLib': 'aixlib', 'IDEAS': 'ideas'}
REL = {'Ohm': (Fr(1, 100), 'IEC 60062 code F (+-1 %)'), 'F': (Fr(2, 100), 'IEC 60062 code G (+-2 %)'),
       'H': (Fr(5, 100), 'IEC 60062 code J (+-5 %)')}
ISO_F = [(0.5, 3, '0.05'), (3, 6, '0.05'), (6, 30, '0.1'), (30, 120, '0.15'), (120, 400, '0.2'), (400, 1000, '0.3'), (1000, 2000, '0.5')]
con = duckdb.connect()
src = con.execute(f"select * from read_csv_auto('{OUT}/sources_intervals.csv')").df()
unit = {}
for L, d in LIB.items():
    for r in con.execute(f"select system_key, owner, owner_kind, name, unit from '{D}/{d}/uncertainty.parquet'").df().itertuples():
        unit[(L, r.system_key, r.owner if r.owner == r.owner else '', r.owner_kind, r.name)] = r.unit
rows = []
for r in src.itertuples():
    owner = r.owner if r.owner == r.owner else ''
    u = unit[(r.library, r.system_key, owner, r.owner_kind, r.name)]
    lo, hi, v = Fr(repr(float(r.lower))), Fr(repr(float(r.upper))), float(r.value)
    hw = (hi - lo) / 2
    basis = 'no tighter standard class: 0.1'
    km = Fr(1, 10)
    if u in REL:
        tol, basis = REL[u]
        km = tol * abs(Fr(repr(v))) / hw
    elif u == 'm':
        mm = abs(v) * 1000
        for a, b, t in ISO_F:
            if a < mm <= b:
                km = Fr(t) / 1000 / hw
                basis = 'ISO 2768-1 class f (+-%s mm)' % t
                break
    capped = km > 1
    km = min(km, Fr(1))
    name = r.name if r.owner_kind == 'system' or not owner else owner + '.' + r.name
    rows.append([r.library, r.system_key, name, u, r.tier, r.rule, repr(float(hw)), basis, repr(float(km)), str(km), int(capped)])
with open(os.path.join(OUT, 'kmin.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# k_min per source (Eq. 8); LibraryCorpus 3e5ed1fa\n')
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'source', 'unit', 'tier', 'rule', 'halfwidth', 'basis', 'k_min', 'k_min_exact', 'capped_at_1'])
    w.writerows(rows)
from collections import Counter
print(len(rows), 'sources;', Counter(x[7].split(' (')[0] for x in rows))
print('k_min capped at 1 (already at the tightest class):', sum(x[10] for x in rows))
print('k_min by unit:', {u: sorted({round(float(x[8]), 4) for x in rows if x[3] == u})[:6] for u in sorted({x[3] for x in rows})})
