"""Revision search on the library groups with nonlinear rules (LibraryCorpus 3e5ed1fa): the A9 Stage-3 branch and bound
(eval/rq4_adjust/global_search/a9_exact.py, docs/amendments/A9.md) for a GROUP of rules, over k in prod [k_min_s, 1].

  oracle       renewed propagation by the point replay of mmscore.state.taylorRemainder (approach/replay/replay.py,
               taylor_remainder), the library run's own propagation (mq_attr.m): r = sum |coef| + half-width of the raw
               remainder, as run_full_confirm.py; agreement with MATLAB: lib_replay_check.csv
  feasible     every rule of the group meets its bound at the box's upper corner (the box is solved there)
  prune        some rule's true range over the input box at the lower corner, sampled at the 2^|S| vertices and 200
               uniform points (an inner bound; CORA's enclosure contains the true range, which is monotone in k for
               nested boxes), already exceeds its bound
  bound        sum (1 - k_s) >= sum (1 - upper corner); stop at gap 0.01 or 1e5 boxes; boxes narrower than 1e-9
               that neither rule decides are set aside (their bound stays in the lower bound); best first, a
               depth-first dive every 20th box; seed: CAUSA's confirmed revision (run_full_revisions.csv)
usage: python eval/rq4_adjust/baselines/lib_bnb.py <out dir>"""
import csv
import heapq
import itertools
import json
import math
import os
import random
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'replay'))
import replay as RP  # noqa: E402

V = os.path.join(ROOT, 'results', 'library', 'v018')
OUT = sys.argv[1]
GAP, MAX_BOXES, N_RANDOM, MIN_WIDTH, DIVE_STEPS, DIVE = 0.01, 100000, 200, 1e-9, 60, 20
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(V, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
G = json.load(open(os.path.join(V, 'run_full_groups.json'), encoding='utf-8'))
score = {(r['library'], r['system_key'], r['quantity']): float(r['bound']) for r in rd('run_full_score.csv')}
kmin = {(r['library'], r['system_key'], r['source']): float(r['k_min']) for r in rd('kmin.csv')}
rev = {(r['library'], r['system_key'], r['quantity']): r for r in rd('run_full_revisions.csv')}
WS = {'pi': math.pi}                     # MATLAB's built-in pi (mq_attr.m passes no workspace)


def np_fun(rhs, names):
    src = rhs.replace('^', '**')
    src = re.sub(r'\bpi\b', 'np.pi', src)
    return eval('lambda %s: %s' % (', '.join(names) or '_', src), {'np': np})


def run_group(g):
    mem = [(t, x) for t, x in zip(T, Q) if x['system_key'] == g['key'] and x['quantity'] in g['quantities']
           and x['library'] == g['L']]
    S = list(g['srcs']); n = len(S)
    c, w = {}, {}
    for t, x in mem:
        for s, l, h in zip(t['sources'], t['lo'], t['hi']):
            c[s] = (l + h) / 2; w[s] = (h - l) / 2
    km = [kmin[(g['L'], g['key'], s)] for s in S]
    rules = []
    for t, x in mem:
        rules.append(dict(t=t, eps=score[(g['L'], g['key'], x['quantity'])], f=np_fun(t['rhs'], list(t['in_safe'])),
                          q=x['quantity'], E=dict(in_safe=list(t['in_safe']), rhs_safe=t['rhs'], ws=dict(WS))))
    stats = dict(replays=0, true_evals=0, pruned=0, solved=0, split=0, dive=0, unresolved=0)
    cache = {}

    def r_of(rule, kv):
        H = [[c[s] - kv[s] * w[s], c[s] + kv[s] * w[s]] for s in rule['t']['sources']]
        tm = RP.taylor_remainder(rule['E'], H, 1e-12); stats['replays'] += 1
        return sum(abs(v) for v in tm['coef']) + (tm['rem_raw'][1] - tm['rem_raw'][0]) / 2

    def feasible(k):
        key = tuple(k)
        if key not in cache:
            kv = dict(zip(S, k))
            cache[key] = all(r_of(r, kv) <= r['eps'] for r in rules)
        return cache[key]

    rng = random.Random(20261008)
    verts = np.array(list(itertools.product((-1.0, 1.0), repeat=n))).T
    rnd = np.array([[rng.uniform(-1.0, 1.0) for _ in range(N_RANDOM)] for _ in range(n)]).reshape(n, N_RANDOM)
    UNIT = np.concatenate([verts, rnd], axis=1)

    def pruned(lo):
        U = {s: c[s] + lo[j] * w[s] * UNIT[j] for j, s in enumerate(S)}
        for r in rules:
            v = np.asarray(r['f'](*[U[s] for s in r['t']['sources']]), dtype=float) * np.ones(UNIT.shape[1])
            stats['true_evals'] += v.size
            if (v.max() - v.min()) / 2 > r['eps']:
                return True
        return False

    t0 = time.perf_counter()
    seed = {}
    for t, x in mem:
        rr = rev[(g['L'], g['key'], x['quantity'])]
        for s, kk in zip(rr['sources'].split(';'), rr['k'].split(';')):
            seed[s] = min(seed.get(s, 1.0), float(kk))
    kseed = [seed.get(s, 1.0) for s in S]
    best, kbest, src_best = float('inf'), None, None
    if feasible(kseed):
        best, kbest, src_best = sum(1 - x for x in kseed), kseed, 'seed (CAUSA confirmed revision)'
    heap = [(sum(1 - x for x in [1.0] * n), 0, list(km), [1.0] * n)]
    cnt, boxes, status, unresolved = 1, 0, 'gap_reached', []

    def process(lo, hi):
        nonlocal best, kbest, src_best
        if feasible(hi):
            stats['solved'] += 1
            v = sum(1 - x for x in hi)
            if v < best:
                best, kbest, src_best = v, list(hi), 'bnb'
            return None
        if pruned(lo):
            stats['pruned'] += 1; return None
        if max(h - l for h, l in zip(hi, lo)) < MIN_WIDTH:
            stats['unresolved'] += 1; unresolved.append(sum(1 - x for x in hi)); return None
        stats['split'] += 1
        j = max(range(n), key=lambda i: (hi[i] - lo[i], -i))
        m = (lo[j] + hi[j]) / 2
        a_hi = list(hi); a_hi[j] = m
        b_lo = list(lo); b_lo[j] = m
        return (lo, a_hi), (b_lo, hi)

    heap = [(0.0, 0, list(km), [1.0] * n)]
    while heap:
        lb, _, lo, hi = heap[0]
        if best - lb <= GAP:
            break
        if boxes >= MAX_BOXES:
            status = 'box_cap'; break
        heapq.heappop(heap); boxes += 1
        ch = process(lo, hi)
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
    out = dict(group=g['gid'], sources=S, k_min=dict(zip(S, km)), rules=[r['q'] for r in rules], status=status,
               boxes=boxes, gap=best - lbmin, lower_bound=lbmin, incumbent_objective=best,
               k=dict(zip(S, kbest)) if kbest else None, incumbent_from=src_best, seed=dict(zip(S, kseed)),
               seed_objective=sum(1 - x for x in kseed), wall_s=time.perf_counter() - t0, **stats)
    if kbest:
        kv = dict(zip(S, kbest))
        out['rules_at_incumbent'] = [dict(rule=r['q'], r=r_of(r, kv), eps=r['eps'],
                                          lo=[c[s] - kv[s] * w[s] for s in r['t']['sources']],
                                          hi=[c[s] + kv[s] * w[s] for s in r['t']['sources']],
                                          rhs=r['t']['rhs'], in_safe=r['t']['in_safe']) for r in rules]
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    res = []
    for g in G:
        if g['verdict'] != 'realizable':
            continue
        nl = any(not x['linear'] for t, x in zip(T, Q) if x['system_key'] == g['key'] and x['quantity'] in g['quantities'])
        if not nl:
            continue
        o = run_group(g)
        res.append(o)
        print('%-80s %s boxes %6d replays %7d search %.6g seed %.6g lower %.6g wall %.1f s' % (
            g['gid'][-80:], o['status'], o['boxes'], o['replays'], o['incumbent_objective'], o['seed_objective'],
            o['lower_bound'], o['wall_s']))
    json.dump(res, open(os.path.join(OUT, 'lib_bnb.json'), 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
