"""E, extended (LibraryCorpus 3e5ed1fa): six strategies per realizable group against CAUSA's proposal.
  causa      reference: linear groups Eq. 8; groups with nonlinear rules the confirmed revision with less tightening of
             (a) the shrinking-remainder Eq. 8 and (b) the ordered revision (per rule, combined by min k per source)
  coef       CAUSA without constraints, as the corpus arm (p3_plan.py coef_joint): Eq. 8 over the coefficient
             magnitudes ||G_e P_s||_1 with no constraint rows and the remainder held at its full size
  greedy     greedy by contribution (stage_e.py); tighten: tighten-all (stage_e.py); exhaustive (stage_e.py)
  band       greedy largest band, as the corpus arm (p3_batch.m greedy()): order by declared band / |nominal|
             (ties by name, as the corpus), remove (k = 0) cumulatively, bisect the first removal that
             meets all rules; cut = removed + (1 - f); inapplicable if a group source has nominal 0
usage: python -B stage_e2.py jobs | report"""
import csv
import json
import os
import sys
from fractions import Fraction as Fr

import numpy as np
from scipy.optimize import linprog

OUT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[1]
Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(OUT, 'tasks.json'), encoding='utf-8'))
G = [g for g in json.load(open(os.path.join(OUT, 'run_full_groups.json'), encoding='utf-8')) if g['verdict'] == 'realizable']
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(OUT, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
att = {(int(r['id']), r['run']): r for r in rd('mq_attr.csv')}
score = {(r['library'], r['system_key'], r['quantity']): r for r in rd('run_full_score.csv')}
kmin = {(r['library'], r['system_key'], r['source']): Fr(r['k_min_exact']) for r in rd('kmin.csv')}
E1 = {r['group']: r for r in rd('run_full_E_strategies.csv')}
F = lambda v: Fr(float(v))  # noqa: E731  the exact binary value of the double (2026-10-24; was Fr(repr(.)), the shortest round-trip decimal)
byq = {(x['library'], x['system_key'], x['quantity']): (t, x) for t, x in zip(T, Q)}


def member(L, key, q):
    t, x = byq[(L, key, q)]
    r = att[(t['id'], 'full')]
    return dict(t=t, x=x, a=[abs(F(v)) for v in r['coef'].split(';')], lam=(F(r['rem_hi']) - F(r['rem_lo'])) / 2,
                eps=F(score[(L, key, q)]['bound']), linear=x['linear'])


plans = []
for gi, g in enumerate(G):
    mem = [member(g['L'], g['key'], q) for q in g['quantities']]
    srcs = g['srcs']
    km = {s: kmin[(g['L'], g['key'], s)] for s in srcs}
    # source centre and half-width (from any member that reads it)
    cen, hw = {}, {}
    for m in mem:
        for s, l, h in zip(m['t']['sources'], m['t']['lo'], m['t']['hi']):
            cen[s] = (F(l) + F(h)) / 2; hw[s] = (F(h) - F(l)) / 2
    contrib = {s: sum(a for m in mem for a, ss in zip(m['a'], m['t']['sources']) if ss == s) for s in srcs}
    # CAUSA without constraints (coef_joint): rows sum a k <= eps - lambda_full, k in [k_min, 1]
    caps = [m['eps'] - (0 if m['linear'] else m['lam']) for m in mem]
    coef, coef_status = None, 'ok'
    if any(sum(a * km[s] for a, s in zip(m['a'], m['t']['sources'])) > c for m, c in zip(mem, caps)):
        coef_status = 'undecided_architecture' if any(not m['linear'] for m in mem) else 'unrealizable'
    else:
        A = [[sum(a for a, ss in zip(m['a'], m['t']['sources']) if ss == s) for s in srcs] for m in mem]
        for shrink in (Fr(0), Fr(1, 10 ** 9), Fr(1, 10 ** 6)):
            res = linprog(-np.ones(len(srcs)), A_ub=np.array([[float(v) for v in r] for r in A]),
                          b_ub=np.array([float(c * (1 - shrink)) for c in caps]), bounds=[(float(km[s]), 1.0) for s in srcs], method='highs')
            if res.status != 0:
                continue
            k = {s: min(max(F(v), km[s]), Fr(1)) for s, v in zip(srcs, res.x)}
            if all(sum(r_[j] * k[s] for j, s in enumerate(srcs)) <= c for r_, c in zip(A, caps)):
                coef = k; break
        if coef is None:
            coef_status = 'undecided'
    # greedy largest band
    zero = [s for s in srcs if cen[s] == 0]
    order = sorted(srcs, key=lambda s: (-(hw[s] / abs(cen[s])) if cen[s] != 0 else 0, s))   # corpus tie rule: name only (p3_plan.py)
    plans.append(dict(gi=gi, g=g, mem=mem, srcs=srcs, km=km, cen=cen, hw=hw, coef=coef, coef_status=coef_status,
                      band_ok=not zero, order=order, nl=any(not m['linear'] for m in mem)))


def box(m, k):
    lo, hi = [], []
    for s, l, h in zip(m['t']['sources'], m['t']['lo'], m['t']['hi']):
        c, w = (l + h) / 2, (h - l) / 2
        lo.append(c - float(k[s]) * w); hi.append(c + float(k[s]) * w)
    return lo, hi


if MODE == 'jobs':
    ev, bj = [], []
    for p in plans:
        if p['coef'] is not None:
            for mi, m in enumerate(p['mem']):
                if not m['linear']:
                    lo, hi = box(m, p['coef'])
                    ev.append(dict(job=len(ev), kind='eval', tag='C|%d|%d' % (p['gi'], mi), rhs=m['t']['rhs'], in_safe=m['t']['in_safe'], lo=lo, hi=hi))
        if p['band_ok'] and p['nl']:
            rules = []
            for m in p['mem']:
                idx = [p['srcs'].index(s) + 1 for s in m['t']['sources']]
                rules.append(dict(linear=bool(m['linear']), idx=idx, a=[float(v) for v in m['a']], eps=float(m['eps']),
                                  rhs=m['t']['rhs'], in_safe=m['t']['in_safe'], lo=m['t']['lo'], hi=m['t']['hi']))
            bj.append(dict(job=p['gi'], order=[p['srcs'].index(s) + 1 for s in p['order']], rules=rules))
    json.dump(ev, open(os.path.join(OUT, 'jobs_e2_eval.json'), 'w', encoding='utf-8'))
    json.dump(bj, open(os.path.join(OUT, 'jobs_e2_band.json'), 'w', encoding='utf-8'))
    print('coef status:', {s: sum(p['coef_status'] == s for p in plans) for s in {p['coef_status'] for p in plans}})
    print('band applicable: %d of %d groups; MATLAB band jobs %d; eval jobs %d' % (sum(p['band_ok'] for p in plans), len(plans), len(bj), len(ev)))
    sys.exit(0)

evj = {j['tag']: j for j in json.load(open(os.path.join(OUT, 'jobs_e2_eval.json'), encoding='utf-8'))}
evr = {int(r['job']): r for r in rd('mq_jobs_e2.csv')}
bnd = {int(r['job']): r for r in rd('mq_band_e2.csv')} if os.path.exists(os.path.join(OUT, 'mq_band_e2.csv')) else {}

rows = []
for p in plans:
    e1 = E1[p['g']['gid']]
    t_eq8, t_gr = F(e1['eq8_tightening']), F(e1['greedy_tightening'])
    ok_eq8, ok_gr = e1['eq8_meets_all'] == 'True', e1['greedy_meets_all'] == 'True'
    if p['nl'] and ok_gr and t_gr < t_eq8:
        ref, ref_from = t_gr, 'ordered revision'
    else:
        ref, ref_from = t_eq8, 'Eq. 8'
    rec = dict(group=p['g']['gid'], library=p['g']['L'], rules=len(p['mem']), sources=len(p['srcs']), nonlinear=p['nl'],
               causa=(ref, True, True), causa_from=ref_from)
    # coef
    if p['coef'] is None:
        rec['coef'] = (None, False, False)
    else:
        ok = True
        for mi, m in enumerate(p['mem']):
            r = (sum(a * p['coef'][s] for a, s in zip(m['a'], m['t']['sources'])) if m['linear']
                 else F(evr[evj['C|%d|%d' % (p['gi'], mi)]['job']]['r']))
            ok = ok and r <= m['eps']
        rec['coef'] = (sum(1 - v for v in p['coef'].values()), True, ok)
    rec['coef_status'] = p['coef_status']
    for s, col in (('greedy', 'greedy'), ('tight', 'tighten_all'), ('exhaustive', 'exhaustive')):
        rec[s] = (F(e1[col + '_tightening']), True, e1[col + '_meets_all'] == 'True')
    # band
    if not p['band_ok']:
        rec['band'] = (None, False, False)
    elif p['nl']:
        b = bnd[p['gi']]
        rec['band'] = (F(b['cut']), True, b['status'] == 'ok')
    else:
        k = {s: Fr(1) for s in p['srcs']}
        cut, met = None, False
        for o, s in enumerate(p['order']):
            k[s] = Fr(0)
            if all(sum(a * k[ss] for a, ss in zip(m['a'], m['t']['sources'])) <= m['eps'] for m in p['mem']):
                f = Fr(1)                                 # exact largest f for the last source
                for m in p['mem']:
                    al = sum(a for a, ss in zip(m['a'], m['t']['sources']) if ss == s)
                    rest = sum(a * k[ss] for a, ss in zip(m['a'], m['t']['sources']) if ss != s)
                    if al > 0:
                        f = min(f, (m['eps'] - rest) / al)
                f = max(Fr(0), f)
                k[s] = f
                cut, met = o + (1 - f), all(sum(a * k[ss] for a, ss in zip(m['a'], m['t']['sources'])) <= m['eps'] for m in p['mem'])
                break
        rec['band'] = (cut, cut is not None, met)
    rows.append(rec)

STR = [('causa', 'CAUSA (reference)'), ('coef', 'CAUSA w/o constraints'), ('greedy', 'greedy by contribution'),
       ('tight', 'tighten all uniformly'), ('band', 'greedy largest band'), ('exhaustive', 'exhaustive search')]
summ = {}
for s, name in STR:
    app = [r for r in rows if r[s][1] and r[s][0] is not None]
    tot = sum(r[s][0] for r in app); ref = sum(r['causa'][0] for r in app)
    more = sum(1 for r in app if r[s][0] > r['causa'][0] * (1 + Fr(1, 10 ** 9)) + Fr(1, 10 ** 15))
    ratios = [r[s][0] / r['causa'][0] for r in app if r['causa'][0] > 0]
    summ[s] = dict(name=name, applicable=len(app), groups=len(rows), total=float(tot), ratio_to_causa=float(tot / ref) if ref else None,
                   more_than_causa=more, max_ratio=float(max(ratios)) if ratios else None, failing=sum(1 for r in app if not r[s][2]))
with open(os.path.join(OUT, 'run_full_E_strategies6.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# E with six strategies per realizable group; tightening sum(1 - k_s); meets = re-propagated revision meets every rule\n')
    w = csv.writer(f)
    w.writerow(['group', 'library', 'rules', 'sources', 'nonlinear', 'causa_from', 'coef_status'] +
               [x for s, _ in STR for x in (s + '_tightening', s + '_applicable', s + '_meets_all')])
    for r in rows:
        w.writerow([r['group'], r['library'], r['rules'], r['sources'], r['nonlinear'], r['causa_from'], r['coef_status']] +
                   [x for s, _ in STR for x in ('' if r[s][0] is None else float(r[s][0]), r[s][1], r[s][2])])
json.dump(summ, open(os.path.join(OUT, 'run_full_E6_summary.json'), 'w', encoding='utf-8'), indent=1)
print('reference from: %s' % {k: sum(r['causa_from'] == k for r in rows) for k in ('Eq. 8', 'ordered revision')})
for s, _ in STR:
    d = summ[s]
    print('%-24s applicable %2d/%d  total %8.4f  ratio %.4f  more than CAUSA %2d  max ratio %8.4g  failing %d' % (
        d['name'], d['applicable'], d['groups'], d['total'], d['ratio_to_causa'] or 0, d['more_than_causa'], d['max_ratio'] or 0, d['failing']))
