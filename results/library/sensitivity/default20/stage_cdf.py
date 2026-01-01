"""A, C, D, F for the full run on the LibraryCorpus systems (commit 3e5ed1fa).
usage: python -B stage_cdf.py jobs     -> jobs.json for mq_jobs.m (D removals of nonlinear quantities, F ordered revisions)
       python -B stage_cdf.py report   -> run_full_C_sampling.csv, run_full_D_removal.csv, run_full_F_nonlinear.csv,
                                          run_full_A_counts.txt and the values for lib_numbers.tex (stage_values.json)"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Fr
from statistics import median

import numpy as np
import sympy as sp
from scipy.optimize import linprog

OUT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[1]
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(OUT, 'tasks.json'), encoding='utf-8'))
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(OUT, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
att = {(int(r['id']), r['run']): r for r in rd('mq_attr.csv')}
score = {(r['library'], r['system_key'], r['quantity']): r for r in rd('run_full_score.csv')}
kmin = {(r['library'], r['system_key'], r['source']): Fr(r['k_min_exact']) for r in rd('kmin.csv')}
F = lambda v: Fr(float(v))  # noqa: E731  the exact binary value of the double (2026-10-24; was Fr(repr(.)), the shortest round-trip decimal)
CHORD = [(Fr(i, 20), Fr(i + 1, 20)) for i in range(20)]


def contrib(t):
    r = att[(t['id'], 'full')]
    a = [abs(F(v)) for v in r['coef'].split(';')]
    return a, (F(r['rem_hi']) - F(r['rem_lo'])) / 2, F(r['g_c']), F(r['rem_lo']), F(r['rem_hi'])


items = []
for t, x in zip(T, Q):
    s = score.get((x['library'], x['system_key'], x['quantity']))
    a, lam, gc, rlo, rhi = contrib(t)
    items.append(dict(t=t, x=x, s=s, a=a, lam=lam, gc=gc, rlo=rlo, rhi=rhi, r=sum(a) + lam,
                      kmin=[kmin[(x['library'], x['system_key'], n)] for n in t['sources']]))
viol = [z for z in items if z['s'] and z['s']['status'] == 'violated']
mix = lambda z: 'multi-source' if len(z['a']) > 1 else 'single-source'  # noqa: E731
tierc = lambda z: z['s']['tier_class'] if z['s'] else ''  # noqa: E731

if MODE == 'jobs':
    jobs = []
    for z in viol:                                       # D: one renewed propagation per removed source (nonlinear)
        if len(z['a']) > 1 and not z['x']['linear']:
            for j in range(len(z['a'])):
                lo = list(z['t']['lo']); hi = list(z['t']['hi'])
                c = (lo[j] + hi[j]) / 2; lo[j] = c; hi[j] = c
                jobs.append(dict(job=len(jobs), kind='eval', tag='D|%d|%d' % (z['t']['id'], j), rhs=z['t']['rhs'], in_safe=z['t']['in_safe'], lo=lo, hi=hi))
    for z in viol:                                       # F: ordered revision of every violated nonlinear quantity
        if not z['x']['linear']:
            order = sorted(range(len(z['a'])), key=lambda j: -z['a'][j])
            jobs.append(dict(job=len(jobs), kind='ordered', tag='F|%d' % z['t']['id'], rhs=z['t']['rhs'], in_safe=z['t']['in_safe'],
                             lo=z['t']['lo'], hi=z['t']['hi'], kmin=[float(v) for v in z['kmin']], order=[o + 1 for o in order],
                             eps=float(z['s']['bound'])))
    json.dump(jobs, open(os.path.join(OUT, 'jobs.json'), 'w', encoding='utf-8'))
    print(len(jobs), 'jobs:', Counter(j['kind'] for j in jobs))
    sys.exit(0)

jobs = {j['tag']: j for j in json.load(open(os.path.join(OUT, 'jobs.json'), encoding='utf-8'))}
jres = {int(r['job']): r for r in rd('mq_jobs.csv')}
V = {}

# ---------------- C: sampling of every nonlinear traced quantity (20 000 random points + all corners, as the earlier Modelica run)
rng = np.random.default_rng(20261020)
crow = []
for z in items:
    if z['x']['linear']:
        continue
    syms = [sp.Symbol(s) for s in z['t']['in_safe']]
    f = sp.lambdify(syms, sp.sympify(z['x']['closed_form'], locals={s.name: s for s in syms}), 'numpy')
    lo = np.array(z['t']['lo']); hi = np.array(z['t']['hi'])
    pts = lo + (hi - lo) * rng.random((20000, len(lo)))
    corners = np.array(np.meshgrid(*[[l, h] for l, h in zip(lo, hi)])).reshape(len(lo), -1).T
    P = np.vstack([pts, corners])
    vals = np.asarray(f(*P.T), dtype=float) * np.ones(len(P))
    raw_lo = float(z['gc'] - sum(z['a']) + z['rlo']); raw_hi = float(z['gc'] + sum(z['a']) + z['rhi'])
    out_raw = int(np.sum((vals < raw_lo) | (vals > raw_hi)))
    # the paper's enclosure: the remainder inflated by delta = tau * M, tau = 1e-12 (taylorRemainder.m:85-88)
    delta = 1e-12 * float(abs(z['gc']) + sum(z['a']) + max(abs(z['rlo']), abs(z['rhi'])))
    enc_lo = raw_lo - delta; enc_hi = raw_hi + delta
    out = int(np.sum((vals < enc_lo) | (vals > enc_hi)))
    shw = (vals.max() - vals.min()) / 2; ehw = (enc_hi - enc_lo) / 2
    tight = (ehw - shw) <= 1e-6 * ehw          # coincides to sampling precision (relative 1e-6)
    crow.append([z['x']['library'], z['x']['system_key'], z['x']['quantity'], len(P), out, out_raw, enc_lo, enc_hi, vals.min(), vals.max(), ehw / shw if shw > 0 else '', 'coincides' if tight else 'wider'])
with open(os.path.join(OUT, 'run_full_C_sampling.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# C: 20 000 uniform random points + all box corners per nonlinear quantity (seed 20261020); enclosure = run (a) taylm model\n')
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'samples', 'outside_enclosure', 'outside_raw_remainder', 'enc_lo', 'enc_hi', 'sample_min', 'sample_max', 'enc_hw_over_sample_hw', 'verdict'])
    w.writerows(crow)
V['sampled'] = len(crow); V['samples_each'] = 20000
V['outside'] = sum(r[4] for r in crow)
V['outside_raw'] = sum(r[5] for r in crow)
V['tight'] = sum(r[11] == 'coincides' for r in crow); V['wider'] = sum(r[11] == 'wider' for r in crow)
ratios = [r[10] for r in crow if r[11] == 'wider' and r[10] != '']
V['ratio_min'] = min(r[10] for r in crow if r[10] != '')
V['wider_ratio_median'] = median(ratios) if ratios else None; V['wider_ratio_max'] = max(ratios) if ratios else None

# ---------------- D: removal of each source in turn, violated quantities
drow = []
for z in viol:
    n = len(z['a']); eps = F(z['s']['bound']); excess = z['r'] - eps
    rp = []
    for j in range(n):
        if z['x']['linear'] or n == 1:
            rp.append(z['r'] - z['a'][j] if z['x']['linear'] else Fr(0))   # affine: exact; one source removed = no width
        else:
            rp.append(F(jres[jobs['D|%d|%d' % (z['t']['id'], j)]['job']]['r']))
    share = [min(Fr(1), max(Fr(0), (z['r'] - v) / excess)) for v in rp]
    best = min(range(n), key=lambda j: rp[j]); top = max(range(n), key=lambda j: z['a'][j])
    best_set = [j for j in range(n) if rp[j] == rp[best]]
    drow.append(dict(z=z, n=n, best_is_top=top in best_set, share_top=share[top], uniform=sum(share) / n,
                     p_uniform_best=Fr(len(best_set), n)))
with open(os.path.join(OUT, 'run_full_D_removal.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# D: remove each source in turn (width 0) and re-propagate; share = (r - r_without)/(r - bound), capped at 1. Linear: exact.\n')
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'source_mix', 'tier_class', 'class', 'n_sources', 'largest_is_most_effective', 'share_removed_by_largest',
                'uniform_expected_share_exact', 'uniform_expected_share', 'p_uniform_hits_best'])
    for d in drow:
        z = d['z']
        w.writerow([z['x']['library'], z['x']['system_key'], z['x']['quantity'], mix(z), tierc(z), 'linear' if z['x']['linear'] else 'nonlinear', d['n'],
                    d['best_is_top'], float(d['share_top']), str(d['uniform']), float(d['uniform']), str(d['p_uniform_best'])])


def dsum(rows):
    if not rows:
        return dict(n=0)
    return dict(n=len(rows), best=sum(d['best_is_top'] for d in rows), median_share=float(median([d['share_top'] for d in rows])),
                median_uniform=float(median([d['uniform'] for d in rows])), mean_uniform=float(sum(d['uniform'] for d in rows) / len(rows)))


V['D'] = {g: dsum([d for d in drow if mix(d['z']) == g]) for g in ('single-source', 'multi-source')}
V['D_tier'] = {g: dsum([d for d in drow if mix(d['z']) == 'multi-source' and tierc(d['z']) == g]) for g in ('all default', 'all standard', 'mixed')}

# ---------------- F: nonlinear violated quantities: shrinking-remainder model (single-rule Eq. 8) vs ordered revision


def shaped(z):
    """single-rule Eq. 8 with the shrinking-remainder rows; exact check; returns k or None (and status)."""
    n = len(z['a']); eps = F(z['s']['bound'])
    nv = n + 2
    A = [[*z['a'], Fr(0), z['lam']]]; b = [eps]
    for j in range(n):
        r = [Fr(0)] * nv; r[j] = Fr(1); r[n] = Fr(-1); A.append(r); b.append(Fr(0))
    for a0, a1 in CHORD:
        r = [Fr(0)] * nv; r[n] = a0 + a1; r[n + 1] = Fr(-1); A.append(r); b.append(a0 * a1)
    lo = list(z['kmin']) + [Fr(0), Fr(0)]; hi = [Fr(1)] * nv
    umin = max(z['kmin']); tmin = max([Fr(0)] + [(a0 + a1) * umin - a0 * a1 for a0, a1 in CHORD])
    if sum(a * k for a, k in zip(z['a'], z['kmin'])) + z['lam'] * tmin > eps:
        return None, 'unrealizable'
    for shrink in (Fr(0), Fr(1, 10 ** 9), Fr(1, 10 ** 6)):
        res = linprog(-np.array([1.0] * n + [0, 0]), A_ub=np.array([[float(v) for v in r] for r in A]),
                      b_ub=np.array([float(v) * (1 - float(shrink)) if i == 0 else float(v) for i, v in enumerate(b)]),
                      bounds=list(zip([float(v) for v in lo], [float(v) for v in hi])), method='highs')
        if res.status != 0:
            continue
        k = [min(max(F(v), lo[j]), Fr(1)) for j, v in enumerate(res.x[:n])]
        u = max(k); t = max([Fr(0)] + [(a0 + a1) * u - a0 * a1 for a0, a1 in CHORD])
        if sum(a * kk for a, kk in zip(z['a'], k)) + z['lam'] * t <= eps:
            return k, 'realizable'
    return None, 'undecided'


confirm = {}
for r in rd('mq_attr_revised.csv'):
    pass
frow = []
for z in viol:
    if z['x']['linear']:
        continue
    ks, st = shaped(z)
    jr = jres[jobs['F|%d' % z['t']['id']]['job']]
    ko = [F(v) for v in jr['k'].split(';')]
    ro = F(jr['r']); eps = F(z['s']['bound'])
    ord_ok = ro <= eps
    ts = None if ks is None else sum(1 - v for v in ks)
    to = sum(1 - v for v in ko) if ord_ok else None
    pick = 'none'
    if ts is not None and (to is None or ts <= to):
        pick = 'shrinking'
    elif to is not None:
        pick = 'ordered'
    frow.append(dict(z=z, shaped=st, ts=ts, ord_ok=ord_ok, to=to, ro=ro, pick=pick, ks=ks, ko=ko, nprop=int(jr['n_prop'])))
json.dump([dict(id=d['z']['t']['id'], pick=d['pick'], k=[float(v) for v in (d['ks'] if d['pick'] == 'shrinking' else d['ko'])] if d['pick'] != 'none' else None)
           for d in frow], open(os.path.join(OUT, 'F_picks.json'), 'w', encoding='utf-8'))
V['F_rows'] = len(frow)
with open(os.path.join(OUT, 'stage_values.json'), 'w', encoding='utf-8') as f:
    json.dump(dict(V=V, frow=[dict(id=d['z']['t']['id'], mix=mix(d['z']), tier=tierc(d['z']), shaped=d['shaped'], ts=None if d['ts'] is None else str(d['ts']),
                                   ord_ok=d['ord_ok'], to=None if d['to'] is None else str(d['to']), ro=float(d['ro']), pick=d['pick'], nprop=d['nprop'],
                                   ks=None if d['ks'] is None else [str(v) for v in d['ks']], ko=[str(v) for v in d['ko']],
                                   lo=d['z']['t']['lo'], hi=d['z']['t']['hi'], rhs=d['z']['t']['rhs'], in_safe=d['z']['t']['in_safe'],
                                   eps=float(d['z']['s']['bound']), quantity=d['z']['x']['quantity'], system_key=d['z']['x']['system_key'],
                                   library=d['z']['x']['library']) for d in frow]), f, default=str)
print('C:', {k: V[k] for k in ('sampled', 'samples_each', 'outside', 'outside_raw', 'tight', 'wider', 'ratio_min', 'wider_ratio_median', 'wider_ratio_max')})
print('D:', V['D']); print('D by tier (multi-source):', V['D_tier'])
print('F:', Counter((d['shaped'], d['ord_ok'], d['pick']) for d in frow))
