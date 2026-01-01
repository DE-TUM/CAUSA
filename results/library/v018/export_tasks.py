"""Write tasks.json for mq_attr.m: one task per resolved quantity, with a MATLAB expression in its sources and the
source boxes for the full run (all 259 sources carry their interval) and the standard-only run (only the 52
standard-informed sources carry theirs; every other source is fixed at its interval centre).
usage: python -B export_tasks.py"""
import json
import os

import duckdb
import sympy as sp

OUT = os.path.dirname(os.path.abspath(__file__))
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))
src = duckdb.connect().execute(f"select * from read_csv_auto('{OUT}/sources_intervals.csv')").df()


def qn(owner, kind, name):
    return name if kind == 'system' or not owner or owner != owner else owner + '.' + name


box = {}
for r in src.itertuples():
    box[(r.library, r.system_key, qn(r.owner, r.owner_kind, r.name))] = (float(r.lower), float(r.upper), r.tier, r.rule)

tasks = []
for i, x in enumerate(Q['quantities']):
    syms = sorted(x['symbol_map'])                      # s0, s3, ...
    f = sp.sympify(x['closed_form'], locals={s: sp.Symbol(s) for s in syms})
    code = sp.octave_code(f).replace('.^', '^').replace('./', '/').replace('.*', '*')
    src_names = [x['symbol_map'][s] for s in syms]
    B = [box[(x['library'], x['system_key'], n)] for n in src_names]
    lo = [b[0] for b in B]; hi = [b[1] for b in B]
    std = [b[2] == 'standard' for b in B]
    lo_s = [l if s else (l + h) / 2 for l, h, s in zip(lo, hi, std)]
    hi_s = [h if s else (l + h) / 2 for l, h, s in zip(lo, hi, std)]
    tasks.append(dict(id=i, rhs=code, in_safe=syms, sources=src_names, lo=lo, hi=hi, lo_std=lo_s, hi_std=hi_s,
                      any_std=any(std), tier=[b[2] for b in B], rule=[b[3] for b in B]))
json.dump(tasks, open(os.path.join(OUT, 'tasks.json'), 'w', encoding='utf-8'))
print(len(tasks), 'tasks;', sum(t['any_std'] for t in tasks), 'depend on >=1 standard-informed source')
