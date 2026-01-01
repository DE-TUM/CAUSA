"""Revision search for R-WIND-1 (v2.1 corpus, wind_turbine, P_elec, mag_arr 2000): the A9 Stage-3 branch and bound
(eval/rq4_adjust/global_search/a9_exact.py) with renewed propagation by the module itself as the oracle, because the
point replay does not cover the min relation P_elec = min(eta_dt*P_aero, 15000) (docs/amendments/A9.md, Stage 1).

  oracle       p3_measure(p3_revise(sc0, names, k), 'P_elec', 'mag') in one MATLAB Engine session (CAUSA startup)
  feasible     q(upper corner) <= eps; prune: the true range of the declared model function
               P_elec = min(eta_dt * (a_rho rho_air + a_cp Cp_op + a_v v_hub + b), 15000) (declared affine coefficients
               of P_aero, the min relation) over the input box at the lower corner, sampled at the 16 vertices and 200
               uniform points, has half-width > eps (an inner bound; the module's D_e encloses the true range)
  bound        sum (1 - upper corner); stop at gap 0.01, 1e5 boxes or 1500 propagations; boxes narrower than 1e-9 that
               neither rule decides are set aside; best first, a depth-first dive every 20th box
  seeds        CAUSA's confirmed revision (ordered revision, results/rq4_adjust/data/a5/v21/v21_runs.jsonl) and the A9
               refined revision from the A8 seed (results/rq4_adjust/data/global_search/refined_stage2c/refined.jsonl)
Run with a Python that has the MATLAB Engine (matlab.engine), under the MATLAB lock.
usage: python wind_bnb.py <CAUSA root> <out json>"""
import heapq
import itertools
import json
import os
import random
import sys
import time

import numpy as np
import matlab.engine

ROOT, OUTF = sys.argv[1], sys.argv[2]
GAP, MAX_BOXES, MAX_PROP, N_RANDOM, MIN_WIDTH, DIVE_STEPS, DIVE = 0.01, 100000, 1500, 200, 1e-9, 60, 20
FILE, SID, EL, EPS = 'data/CPS-MMS-dataset/wind_turbine_fatigue_mms.json', 'wind_mms_01_full_turbine_system', 'P_elec', 2000.0

info = [json.loads(l) for l in open(os.path.join(ROOT, 'results/rq4_adjust/data/a5/v21/v21_info.jsonl'), encoding='utf-8')
        if l.startswith('{') and 'R-WIND-1' in l][0]
S = sorted(s['name'] for s in info['sources'])                         # Cp_op, eta_dt, rho_air, v_hub
c = {s['name']: float(s['c']) for s in info['sources']}
w = {s['name']: float(s['hw']) for s in info['sources']}                # hull half-width of the source's own set
sc = json.load(open(os.path.join(ROOT, 'subjects/corpus', FILE), encoding='utf-8'))
sc = sc[0] if isinstance(sc, list) else sc
els = {e['id']: e for m in sc['models'] for e in m['elements']}
sym = {k: v.get('symbol') for k, v in els.items()}
coef, off = {}, 0.0
for r in sc['consistency_relations']:
    if sym[r['to_element_id']] == 'P_aero' and r['operator'] == 'affine':
        coef[sym[r['from_element_id']]] = float(r['affine_coeff'][0] if isinstance(r['affine_coeff'], list) else r['affine_coeff'])
        off += float(r.get('affine_offset') or 0.0)
assert set(coef) == {'rho_air', 'Cp_op', 'v_hub'}, coef


def model(U):
    p_aero = off + sum(coef[s] * U[s] for s in coef)
    return np.minimum(U['eta_dt'] * p_aero, 15000.0)


eng = matlab.engine.start_matlab()
eng.cd(ROOT, nargout=0)
eng.eval("run('startup.m');", nargout=0)
eng.eval("sc0 = load_mms_scenario(causa_subject('%s'), '%s');" % (FILE, SID), nargout=0)
stats = dict(propagations=0, true_evals=0, pruned=0, solved=0, split=0, dive=0, unresolved=0)
cache = {}


def q(k):
    key = tuple(k)
    if key not in cache:
        eng.workspace['kk'] = matlab.double([list(k)])
        eng.workspace['nn'] = S
        cache[key] = float(eng.eval("p3_measure(p3_revise(sc0, nn, kk), '%s', 'mag')" % EL)); stats['propagations'] += 1
    return cache[key]


n = len(S)
rng = random.Random(20261008)
verts = np.array(list(itertools.product((-1.0, 1.0), repeat=n))).T
UNIT = np.concatenate([verts, np.array([[rng.uniform(-1.0, 1.0) for _ in range(N_RANDOM)] for _ in range(n)])], axis=1)


def true_hw(lo):
    U = {s: c[s] + lo[j] * w[s] * UNIT[j] for j, s in enumerate(S)}
    v = model(U); stats['true_evals'] += v.size
    return (v.max() - v.min()) / 2


t0 = time.perf_counter()
check = dict(model_at_centre=float(model({s: np.array([c[s]]) for s in S})[0]), q_at_1=q([1.0] * n),
             true_hw_at_1=true_hw([1.0] * n), D_at_1=info['D'])
runs = [json.loads(l) for l in open(os.path.join(ROOT, 'results/rq4_adjust/data/a5/v21/v21_runs.jsonl'), encoding='utf-8')
        if l.startswith('{') and 'R-WIND-1' in l][0]
gc = runs['greedy_contrib']
seed_causa = {s: 1.0 for s in S}
for s in gc['removed']:
    seed_causa[s] = 0.0
seed_causa[gc['last']] = gc['bisect']['f_lo']
ref = [json.loads(l) for l in open(os.path.join(ROOT, 'results/rq4_adjust/data/global_search/refined_stage2c/refined.jsonl'), encoding='utf-8')
       if l.startswith('{') and 'R-WIND-1' in l and '"A8 shaped"' in l][0]
seed_ref = dict(zip(ref['sources'], ref['k']))
best, kbest, src_best = float('inf'), None, None
for name, sd in (('CAUSA confirmed (ordered revision)', seed_causa), ('A9 refined (A8 seed)', seed_ref)):
    k = [float(sd[s]) for s in S]
    if q(k) <= EPS and sum(1 - x for x in k) < best:
        best, kbest, src_best = sum(1 - x for x in k), k, name
heap = [(0.0, 0, [0.0] * n, [1.0] * n)]
cnt, boxes, status, unresolved = 1, 0, 'gap_reached', []


def process(lo, hi):
    global best, kbest, src_best
    if q(hi) <= EPS:
        stats['solved'] += 1
        v = sum(1 - x for x in hi)
        if v < best:
            best, kbest, src_best = v, list(hi), 'bnb'
        return None
    if true_hw(lo) > EPS:
        stats['pruned'] += 1; return None
    if max(h - l for h, l in zip(hi, lo)) < MIN_WIDTH:
        stats['unresolved'] += 1; unresolved.append(sum(1 - x for x in hi)); return None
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
    if stats['propagations'] >= MAX_PROP:
        status = 'propagation_cap'; break
    heapq.heappop(heap); boxes += 1
    ch = process(lo, hi)
    dive = boxes % DIVE == 0
    steps = 0
    while ch is not None:
        (alo, ahi), (blo, bhi) = ch
        heapq.heappush(heap, (sum(1 - x for x in bhi), cnt, blo, bhi)); cnt += 1
        if not dive or boxes >= MAX_BOXES or steps >= DIVE_STEPS or stats['propagations'] >= MAX_PROP:
            heapq.heappush(heap, (sum(1 - x for x in ahi), cnt, alo, ahi)); cnt += 1
            break
        boxes += 1; stats['dive'] += 1; steps += 1
        ch = process(alo, ahi)
lbmin = min([best] + [h[0] for h in heap] + unresolved)
out = dict(task='v21/wind_turbine/R-WIND-1', kind='mag', eps=EPS, sources=S, status=status, boxes=boxes, gap=best - lbmin,
           lower_bound=lbmin, incumbent_objective=best, k=dict(zip(S, kbest)) if kbest else None, incumbent_from=src_best,
           seed_causa=seed_causa, seed_causa_objective=sum(1 - v for v in seed_causa.values()), seed_refined=seed_ref,
           q_at_incumbent=q(kbest) if kbest else None, checks=check, wall_s=time.perf_counter() - t0, **stats)
json.dump(out, open(OUTF, 'w', encoding='utf-8'), indent=1)
print({k_: out[k_] for k_ in ('status', 'incumbent_objective', 'seed_causa_objective', 'lower_bound', 'gap', 'boxes',
                              'propagations', 'wall_s', 'incumbent_from', 'checks')})
eng.quit()
