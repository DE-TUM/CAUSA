"""A9 follow-up (user, 2026-10-08): the greedy-by-contribution revision of every rule from the committed
records, as a seed for refined and exact: removed sources at k = 0, the last at its bisection f_lo,
the rest at 1, over the program's R_e (A8 step-7 plan). Sources: tag A5 records for R-WIND-1 and
CoCoME RT, MSL run 4dfceb1 (msl-eval) for the 62 MSL rules.

usage: python greedy_seeds.py <repository root> <MSL runs jsonl> <out json>
out: {task: {source: k, ..., '_objective': sum (1 - k), '_from': record}}
"""
import glob
import json
import os
import sys


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def jl(f):
    return {j['task']: j for j in (json.loads(x) for x in open(f, encoding='utf-8') if x.startswith('{'))}


def main(root, msl_runs, out):
    P = {p['id']: p for p in json.load(open(os.path.join(root, 'results', 'rq4_adjust', 'data', 'shaped', 'a8_step7', 'step7_plan_shaped.json')))['tasks']}
    runs = {t: ('MSL run 4dfceb1', r) for t, r in jl(msl_runs).items()}
    for f in glob.glob(os.path.join(root, 'results', 'rq4_adjust', 'data', 'a5', '*', '*_runs.jsonl')):
        if os.sep + 'fixtures_rerun' + os.sep not in f:
            runs.update({t: ('tag A5 ' + os.path.basename(f), r) for t, r in jl(f).items()})
    seeds = {}
    for tid, p in P.items():
        src, r = runs[tid]
        g = r['greedy_contrib']
        assert 'cut' in g and g['resolved'], tid
        k = {s: 1.0 for s in L(p['R_e'])}
        for s in L(g.get('removed')):
            k[s] = 0.0
        k[g['last']] = g['bisect']['f_lo']
        seeds[tid] = dict(k, _objective=sum(1 - v for v in k.values()), _cut_recorded=g['cut'], _value_recorded=g['value'], _from=src)
        assert abs(seeds[tid]['_objective'] - g['cut']) < 1e-12, (tid, seeds[tid]['_objective'], g['cut'])
    json.dump(seeds, open(out, 'w', encoding='utf-8'), indent=1)
    print(len(seeds), 'greedy seeds')


if __name__ == '__main__':
    main(*sys.argv[1:4])
