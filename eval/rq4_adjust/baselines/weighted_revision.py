"""Least revision with the objective weighted by w_s = 1/hw(Z_s) (sum_s w_s (1 - k_s)) instead of w_s = 1, and the sources
it revises, for (a) the AADL variant-B magnitude (jitter) rules with a certified revision: the exact LP
max sum w_s k_s s.t. sum a_s k_s <= eps, k in [0, 1] (separable affine sums; Proposition 1 holds), checked in exact
rationals; and (b) the CoCoME limit RT <= 13.2 ms, where Eq. 8 with the remainder held has no revision: the A9 Stage-3
branch and bound on the point replay (a9_exact.py rules, same tape), with the weighted objective and bound.
A source counts as revised if k_s < 1 - 1e-6.
usage: python weighted_revision.py <out json>"""
import glob
import heapq
import itertools
import json
import os
import random
import sys
import time
from fractions import Fraction as Fr

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'replay'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'rq4_adjust', 'global_search'))
import replay as RP  # noqa: E402
from a9_agreement import load_tape  # noqa: E402
from a9_exact import true_values  # noqa: E402

REV = 1e-6
L = lambda x: x if isinstance(x, list) else ([] if x in (None, '') else [x])  # noqa: E731


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


def lp_weighted(a, w, eps):
    """max sum w_s k_s s.t. sum a_s k_s <= eps, 0 <= k <= 1: a fractional knapsack in exact rationals (cut the source
    with the smallest w_s/a_s first: it gives the largest drop of sum a k per unit of weighted objective)."""
    k = {s: Fr(1) for s in a}
    excess = sum(a.values()) - eps
    for s in sorted(a, key=lambda s: (w[s] / a[s] if a[s] > 0 else Fr(10**30), s)):
        if excess <= 0 or a[s] == 0:
            break
        d = min(Fr(1), excess / a[s])
        k[s] -= d; excess -= d * a[s]
    assert excess <= 0
    return k


def aadl_b():
    G = os.path.join(ROOT, 'subjects', 'aadl', 'gates', 'G2', 'records')
    out = []
    for f in glob.glob(os.path.join(G, '*', '*_info.jsonl')):
        P = {p['id']: p for p in json.load(open(f.replace('_info.jsonl', '_plan.json'), encoding='utf-8'))['tasks']}
        R = {r['task']: r for r in jl(f.replace('_info.jsonl', '_runs.jsonl'))}
        for inf in jl(f):
            t = inf['task']
            if not t.endswith('/mag') or '_b/' not in t:
                continue
            r, cj = R[t], P[t]['causa_joint']
            if cj.get('status') != 'ok' or not r['baseline'] > r['bound']:
                continue
            src = {s['name']: s for s in L(inf['sources'])}
            a = {s: Fr(float(src[s]['a'])) for s in src}
            hw = {s: Fr(float(src[s]['hw'])) for s in src}
            eps = Fr(r['bound'])
            k1 = lp_weighted(a, {s: Fr(1) for s in a}, eps)          # unweighted, for comparison with the plan
            kw = lp_weighted(a, {s: 1 / hw[s] for s in a}, eps)
            plan = {s: float(v) for s, v in cj['k'].items()}
            rev = lambda k: sorted(s for s, v in k.items() if float(v) < 1 - REV)  # noqa: E731
            out.append(dict(rule=t, sources={s: dict(a=float(a[s]), hw=float(hw[s])) for s in a},
                            causa_plan_revised=rev(plan), causa_plan_k=plan, unweighted_revised=rev(k1),
                            weighted_revised=rev(kw), weighted_k={s: float(v) for s, v in kw.items()},
                            same_sources=rev(plan) == rev(kw), unweighted_matches_plan=rev(k1) == rev(plan)))
    return out


def cocome_weighted():
    T = load_tape(os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'global_search', 'tapes_stage1', '1_tape.json'))
    S = L(T['R_e']); n = len(S)
    eps = float(T['bound'])
    src = {e['symbol']: e for e in T['elements'].values() if e['kind'] == 'root_band'}
    hw = {s: sum(abs(v) for v in L(src[s]['Gval'])) for s in src}
    c = {s: src[s]['ctr'] for s in src}
    W = [1.0 / hw[s] for s in S]
    rng = random.Random(20261008)
    UNIT = np.concatenate([np.array(list(itertools.product((-1.0, 1.0), repeat=n))).T,
                           np.array([[rng.uniform(-1.0, 1.0) for _ in range(200)] for _ in range(n)])], axis=1)
    cache, stats = {}, dict(replays=0, boxes=0)

    def q(k):
        key = tuple(k)
        if key not in cache:
            cache[key] = RP.replay(T, dict(zip(S, k)))['value']; stats['replays'] += 1
        return cache[key]

    def obj(k):
        return sum(wj * (1 - x) for wj, x in zip(W, k))

    def true_max(lo):
        U = {s: c[s] + lo[j] * hw[s] * UNIT[j] for j, s in enumerate(S)}
        return np.asarray(true_values(T, U), dtype=float).max()     # limit_hi: the maximum
    seeds = json.load(open(os.path.join(ROOT, 'eval', 'rq4_adjust', 'global_search', 'stage3c_seeds.json'), encoding='utf-8'))['cocome/RT']
    ex = json.load(open(os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'global_search', 'exact_stage3c', '1_exact.json'), encoding='utf-8'))
    best, kbest = float('inf'), None
    for sd in seeds + [ex['k']]:
        k = [float(sd[s]) for s in S]
        if q(k) <= eps and obj(k) < best:
            best, kbest = obj(k), k
    heap, cnt, unresolved, status = [(0.0, 0, [0.0] * n, [1.0] * n)], 1, [], 'gap_reached'
    t0 = time.perf_counter()
    while heap:
        lb, _, lo, hi = heap[0]
        if best - lb <= 0.01 * best:                       # relative gap 1 % (weights carry units)
            break
        if stats['boxes'] >= 100000:
            status = 'box_cap'; break
        heapq.heappop(heap); stats['boxes'] += 1
        if q(hi) <= eps:
            if obj(hi) < best:
                best, kbest = obj(hi), list(hi)
            continue
        if true_max(lo) > eps:
            continue
        if max(h - l for h, l in zip(hi, lo)) < 1e-9:
            unresolved.append(obj(hi)); continue
        j = max(range(n), key=lambda i: ((hi[i] - lo[i]) * W[i], -i))   # widest in objective units
        m = (lo[j] + hi[j]) / 2
        a_hi = list(hi); a_hi[j] = m
        b_lo = list(lo); b_lo[j] = m
        heapq.heappush(heap, (obj(a_hi), cnt, lo, a_hi)); cnt += 1
        heapq.heappush(heap, (obj(hi), cnt, b_lo, hi)); cnt += 1
    lbmin = min([best] + [h[0] for h in heap] + unresolved)
    rev = lambda k: sorted(s for s, v in zip(S, k) if v < 1 - REV)  # noqa: E731
    return dict(rule='cocome/RT <= 13.2 ms', weights={s: 1 / hw[s] for s in S}, hw=hw, status=status,
                weighted_k=dict(zip(S, kbest)), weighted_objective=best, weighted_lower_bound=lbmin,
                weighted_revised=rev(kbest), unweighted_search_k=ex['k'], unweighted_revised=rev([ex['k'][s] for s in S]),
                causa_ordered_revised=['D_db', 'D_logic'], replays=stats['replays'], boxes=stats['boxes'],
                wall_s=time.perf_counter() - t0)


if __name__ == '__main__':
    res = dict(aadl_b=aadl_b(), cocome_limit=cocome_weighted())
    json.dump(res, open(sys.argv[1], 'w', encoding='utf-8'), indent=1, default=float)
    for r in res['aadl_b']:
        print(r['rule'].split('/', 2)[2], '| CAUSA', r['causa_plan_revised'], '| weighted', r['weighted_revised'], '| same', r['same_sources'])
    c = res['cocome_limit']
    print('CoCoME limit | unweighted search', c['unweighted_revised'], '| weighted', c['weighted_revised'], c['weighted_k'],
          '| obj %.4g lower %.4g %s' % (c['weighted_objective'], c['weighted_lower_bound'], c['status']))
