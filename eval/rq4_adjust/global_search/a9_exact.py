"""Amendment A9, Stage 3 (docs/amendments/A9.md): `exact` mode, a branch and bound over the revision
box k in prod [k_s^min, 1] (k^min = 0) on the point replay (replay.py, bit-identical to the module on
the Stage-1 gate subjects), for the rule's quantity q(k) (hw(D_e) for 'mag', hi(D_e) for 'limit_hi').

  feasibility  q(upper corner) <= eps by replay: the box is solved at its upper corner (incumbent)
  pruning      a box is skipped if a lower bound at its lower corner exceeds eps:
               (i)  L_lin(lo) = sum_s |g_{e,s}(1)| lo_s, the k = 1 linear half-width (only where the
                    code path confirms q >= L_lin: rule 'mag' with no upstream centre shift; here
                    SigGen C); not for 'limit_hi', whose quantity is centre + half-width
               (ii) the true range of the element's function over the input box at lo, sampled at
                    the 2^|S| vertices and 200 uniform points: its half-width ('mag') or maximum
                    ('limit_hi'), an inner bound of the true range, which CORA's D_e encloses; the
                    true range is monotone in k for nested input boxes
  bound        objective sum (1 - k_s) >= sum (1 - upper corner)
  stop         incumbent - smallest open bound <= 0.01, or 1e5 box evaluations (gap reported)
  unresolved   a box narrower than 1e-9 that neither rule decides (CORA r_hat > eps at its upper
               corner, true range <= eps at its lower corner) is set aside; its bound stays in the
               reported lower bound
  seeds        known revisions (A8 shaped; refined where available), checked by replay
  order        best first by the bound; every 20th box a depth-first dive (inward child)
Writes one JSON record per subject.

usage: python a9_exact.py <tape json> <seeds json> <use rule i: 0|1> <out json>
"""
import heapq
import itertools
import json
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'approach', 'replay'))
import replay as RP  # noqa: E402
from a9_agreement import L, load_tape  # noqa: E402

GAP = 0.01
MAX_BOXES = 100000
N_RANDOM = 200
MIN_WIDTH = 1e-9                                          # a box narrower than this is set aside (unresolved)
DIVE_STEPS = 60                                           # a dive ends after 60 steps
DIVE = 20                                                 # every 20th box: a depth-first dive


def true_values(T, U):
    """The element's function at source points: U maps source symbol -> numpy array of values."""
    els, eqs = T['elements'], T['eqs']
    memo = {}

    def val(i):
        if i in memo:
            return memo[i]
        e = els[i]
        if e['kind'] == 'root_band':
            v = U[e['symbol']]
        elif e['kind'] == 'root_fixed':
            v = e['ctr']
        elif e['kind'] == 'spec_bound':
            v = val(e['passthrough'])
        else:
            E = eqs[e['eqs'][0]]
            if E['cls'] == 'affine':
                v = E['offset']
                for u, a in zip(E['inputs'], E['coeff']):
                    v = v + a * val(u)
            else:
                ws = dict(E['ws'])
                for u, nm in zip(E['inputs'], E['in_safe']):
                    ws[nm] = val(u)
                v = RP.eval_expr(E['rhs_safe'], ws)
        memo[i] = v
        return v
    return val(T['target'])


def main(tapef, seedsf, use_i, outf):
    T = load_tape(tapef)
    seeds = json.load(open(seedsf, encoding='utf-8')) if os.path.exists(seedsf) else {}
    seeds = seeds.get(T['task'], [])
    S = L(T['R_e']); n = len(S)
    eps = float(T['bound']); kind = T['kind']
    src = {e['symbol']: e for e in T['elements'].values() if e['kind'] == 'root_band'}
    w = {s: sum(abs(v) for v in src[s]['Gval']) for s in src}
    c = {s: src[s]['ctr'] for s in src}
    r1 = RP.replay(T, {})
    colsrc = {cc: e['symbol'] for e in src.values() for cc in e['Gcols']}
    g1 = r1['g_target']
    lin = {s: 0.0 for s in S}
    for cc, v in g1.items():
        if cc in colsrc and colsrc[cc] in lin:
            lin[colsrc[cc]] += abs(v)
    rng = random.Random(20261008)
    verts = np.array(list(itertools.product((-1.0, 1.0), repeat=n))).T if n else np.zeros((0, 1))
    rnd = np.array([[rng.uniform(-1.0, 1.0) for _ in range(N_RANDOM)] for _ in range(n)]).reshape(n, N_RANDOM)
    UNIT = np.concatenate([verts, rnd], axis=1)            # fixed sample pattern on the unit box
    cache = {}
    stats = dict(replays=0, true_evals=0, pruned_i=0, pruned_ii=0, solved=0, split=0, dive=0, unresolved=0)

    def q(k):
        key = tuple(k)
        if key not in cache:
            r = RP.replay(T, dict(zip(S, k))); stats['replays'] += 1
            cache[key] = r['value']
        return cache[key]

    def true_bound(lo):
        U = {s: c[s] + lo[j] * w[s] * UNIT[j] for j, s in enumerate(S)}
        for s in src:                                      # sources outside the program: at the centre
            if s not in U:                                 # (still points of the box: an inner bound)
                U[s] = c[s] + w[s] * np.zeros(UNIT.shape[1])
        v = np.asarray(true_values(T, U), dtype=float); stats['true_evals'] += v.size
        return (v.max() - v.min()) / 2 if kind == 'mag' else v.max()

    t0 = time.perf_counter()
    best, kbest, seed_used = float('inf'), None, None
    for sd in seeds:
        k = [float(sd[s]) for s in S]
        if q(k) <= eps and sum(1 - x for x in k) < best:
            best, kbest, seed_used = sum(1 - x for x in k), k, 'seed'
    heap = [(0.0, 0, [0.0] * n, [1.0] * n)]
    cnt, boxes, status = 1, 0, 'gap_reached'
    unresolved = []

    def process(lo, hi):
        """One box: 'solved' / 'pruned' / the two children (widest coordinate, midpoint)."""
        nonlocal best, kbest, seed_used
        if q(hi) <= eps:
            stats['solved'] += 1
            v = sum(1 - x for x in hi)
            if v < best:
                best, kbest, seed_used = v, list(hi), 'bnb'
            return None
        if use_i and kind == 'mag' and sum(lin[s] * lo[j] for j, s in enumerate(S)) > eps:
            stats['pruned_i'] += 1; return None
        if true_bound(lo) > eps:
            stats['pruned_ii'] += 1; return None
        if max(h - l for h, l in zip(hi, lo)) < MIN_WIDTH:     # neither rule decides it at this width:
            stats['unresolved'] += 1                            # CORA's r_hat > eps at hi, true range <= eps at lo
            unresolved.append(sum(1 - x for x in hi))           # its bound stays in the reported lower bound
            return None
        stats['split'] += 1
        j = max(range(n), key=lambda i: (hi[i] - lo[i], -i))
        m = (lo[j] + hi[j]) / 2
        a_hi = list(hi); a_hi[j] = m
        b_lo = list(lo); b_lo[j] = m
        return (lo, a_hi), (b_lo, hi)

    while heap:
        lb, _, lo, hi = heap[0]
        if best - lb <= GAP:
            break
        if boxes >= MAX_BOXES:
            status = 'box_cap'; break
        heapq.heappop(heap); boxes += 1
        ch = process(lo, hi)
        # search order (the rules above are unchanged): every DIVE-th box is followed depth-first
        # into the child whose upper corner moves inward, until it is solved or pruned; the
        # siblings go to the heap. This finds incumbents where the optimum lies on the boundary.
        dive = boxes % DIVE == 0
        steps = 0
        while ch is not None:
            (alo, ahi), (blo, bhi) = ch
            heapq.heappush(heap, (sum(1 - x for x in bhi), cnt, blo, bhi)); cnt += 1
            if not dive or boxes >= MAX_BOXES or steps >= DIVE_STEPS:
                heapq.heappush(heap, (sum(1 - x for x in ahi), cnt, alo, ahi)); cnt += 1
                break
            boxes += 1; stats['dive'] += 1; steps += 1
            ch = process(alo, ahi)
    lbmin = min([best] + [h[0] for h in heap] + unresolved)
    floor_unres = min(unresolved) if unresolved else None
    out = dict(task=T['task'], kind=kind, eps=eps, sources=S, status=status, boxes=boxes, gap=best - lbmin,
               lower_bound=lbmin, unresolved_lower_bound=floor_unres, incumbent_objective=best, k=dict(zip(S, kbest)) if kbest else None,
               incumbent_from=seed_used, rule_i_used=bool(use_i and kind == 'mag'), wall_s=time.perf_counter() - t0, **stats)
    if kbest:
        r = RP.replay(T, dict(zip(S, kbest)))
        out['replay_value_at_incumbent'] = r['value']
        U = {s: c[s] + kbest[j] * w[s] * UNIT[j] for j, s in enumerate(S)}
        v = np.asarray(true_values(T, U), dtype=float)
        out['true_inner_at_incumbent'] = (v.max() - v.min()) / 2 if kind == 'mag' else v.max()
        out['cora_hw_at_incumbent'] = (r['D'][1] - r['D'][0]) / 2
        out['true_inner_hw_at_incumbent'] = (v.max() - v.min()) / 2
    json.dump(out, open(outf, 'w', encoding='utf-8'), indent=1)
    print({k_: out[k_] for k_ in ('task', 'status', 'incumbent_objective', 'gap', 'boxes', 'wall_s')})


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4])
