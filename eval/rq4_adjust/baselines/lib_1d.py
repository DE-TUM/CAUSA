"""Revision search for the single-source library groups with nonlinear rules (LibraryCorpus 3e5ed1fa). With one source s
the revisions are k in [k_min, 1]; the group's rules hold on [k_min, k*] if renewed propagation is monotone in k, so the
least tightening is 1 - k*. k* is bracketed by bisection to 1e-12 on the replay of the library's propagation
(approach/replay/replay.py, taylor_remainder; agreement: lib_replay_check.csv), and monotonicity is checked on a grid of
401 points over [k_min, 1]. Compared with CAUSA's confirmed revision (run_full_E_strategies6.csv, causa_tightening).
usage: python eval/rq4_adjust/baselines/lib_1d.py <out json>"""
import csv
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'replay'))
import replay as RP  # noqa: E402

V = os.path.join(ROOT, 'results', 'library', 'v018')
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(V, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
G = json.load(open(os.path.join(V, 'run_full_groups.json'), encoding='utf-8'))
score = {(r['library'], r['system_key'], r['quantity']): float(r['bound']) for r in rd('run_full_score.csv')}
kmin = {(r['library'], r['system_key'], r['source']): float(r['k_min']) for r in rd('kmin.csv')}
E6 = {r['group']: r for r in rd('run_full_E_strategies6.csv')}
out = []
for g in G:
    if g['verdict'] != 'realizable' or len(g['srcs']) != 1:
        continue
    mem = [(t, x) for t, x in zip(T, Q) if x['library'] == g['L'] and x['system_key'] == g['key'] and x['quantity'] in g['quantities']]
    if all(x['linear'] for t, x in mem):
        continue
    s = g['srcs'][0]
    t0 = time.perf_counter(); n = [0]
    c = w = None
    for t, x in mem:
        c = (t['lo'][0] + t['hi'][0]) / 2; w = (t['hi'][0] - t['lo'][0]) / 2

    def ok(k):
        for t, x in mem:
            tm = RP.taylor_remainder(dict(in_safe=t['in_safe'], rhs_safe=t['rhs'], ws={'pi': math.pi}),
                                     [[c - k * w, c + k * w]], 1e-12); n[0] += 1
            r = sum(abs(v) for v in tm['coef']) + (tm['rem_raw'][1] - tm['rem_raw'][0]) / 2
            if r > score[(x['library'], x['system_key'], x['quantity'])]:
                return False
        return True
    km = kmin[(g['L'], g['key'], s)]
    grid = [km + (1 - km) * i / 400 for i in range(401)]
    feas = [ok(k) for k in grid]
    monotone = all(not feas[i + 1] or feas[i] for i in range(400))    # feasible at k implies feasible below k
    lo, hi = km, 1.0                                                     # ok(lo), not ok(hi)
    assert ok(lo) and not ok(hi)
    while hi - lo > 1e-12:
        m = (lo + hi) / 2
        if ok(m):
            lo = m
        else:
            hi = m
    causa = float(E6[g['gid']]['causa_tightening'])
    rec = dict(group=g['gid'], source=s, k_min=km, rules=[x['quantity'] for t, x in mem], monotone_on_grid=monotone,
               k_star_feasible=lo, k_star_infeasible=hi, search_best=1 - lo, lower_bound=1 - hi, causa=causa,
               causa_from=E6[g['gid']]['causa_from'], search_over_causa=(1 - lo) / causa, replays=n[0],
               wall_s=time.perf_counter() - t0)
    out.append(rec)
    print('%-75s monotone %s  search %.12g  lower %.12g  CAUSA %.12g  ratio %.9f  replays %d  %.1f s' % (
        g['gid'][-75:], monotone, 1 - lo, 1 - hi, causa, (1 - lo) / causa, n[0], rec['wall_s']))
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), indent=1)
