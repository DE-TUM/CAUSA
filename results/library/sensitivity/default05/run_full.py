"""CAUSA on the 82 LibraryCorpus systems (commit 3e5ed1fa), stage 1: Characterize, Audit, Unfold (reuse of run (a)),
Score, Adjust (Eq. 8 joint least-tightening LP, k_s in [k_min, 1]; exact rational verification; gamma = proposal
minus exact dual lower bound on the tightening). Inputs are frozen: rules.csv, kmin.csv (frozen.sha256).
Writes run_full_requirements_audit.csv, run_full_score.csv, run_full_adjust.csv, run_full_revisions.csv and
revised_tasks.json (nonlinear revisions to re-propagate in stage 2). usage: python -B run_full.py"""
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from fractions import Fraction as Fr

import numpy as np
from scipy.optimize import linprog

OUT = os.path.dirname(os.path.abspath(__file__))
COMMIT = '3e5ed1facaca955ea3a71e1395ebfc459c6ea866'
for line in open(os.path.join(OUT, 'frozen.sha256'), encoding='utf-8'):
    if line.startswith('frozen'):
        continue
    h, name = line.split()
    assert hashlib.sha256(open(os.path.join(OUT, name.lstrip('*')), 'rb').read()).hexdigest() == h, name + ' changed'

Q = json.load(open(os.path.join(OUT, 'quantities.json'), encoding='utf-8'))['quantities']
T = json.load(open(os.path.join(OUT, 'tasks.json'), encoding='utf-8'))
rows_csv = lambda p: list(csv.DictReader(l for l in open(os.path.join(OUT, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731
att = {(int(r['id']), r['run']): r for r in rows_csv('mq_attr.csv')}
req = {(r['library'], r['system_key'], r['quantity']): r for r in rows_csv('run_full_requirements.csv')}
kmin = {(r['library'], r['system_key'], r['source']): Fr(r['k_min_exact']) for r in rows_csv('kmin.csv')}
srcinfo = {}
for r in rows_csv('sources_intervals.csv'):
    owner = r['owner'] or ''
    n = r['name'] if r['owner_kind'] == 'system' or not owner else owner + '.' + r['name']
    srcinfo[(r['library'], r['system_key'], n)] = dict(owner=owner if r['owner_kind'] != 'system' else '', tier=r['tier'], rule=r['rule'])
CHORD = [(Fr(i, 20), Fr(i + 1, 20)) for i in range(20)]
F = lambda v: Fr(float(v))  # noqa: E731  the exact binary value of the double (2026-10-24; was Fr(repr(.)), the shortest round-trip decimal)

# ---------------- Characterize, Audit, Unfold, Score
items = []
for t, x in zip(T, Q):
    rq = req[(x['library'], x['system_key'], x['quantity'])]
    if not rq['rule_id']:
        continue
    r = att[(t['id'], 'full')]
    a = [abs(F(v)) for v in r['coef'].split(';')]
    lam = (F(r['rem_hi']) - F(r['rem_lo'])) / 2
    eps = F(rq['bound_halfwidth'])
    rr = sum(a) + lam
    m = eps - rr
    status = 'at_bound' if abs(m) <= Fr(1, 10 ** 9) * eps else ('holds' if m > 0 else 'violated')
    tiers = {srcinfo[(x['library'], x['system_key'], s)]['tier'] for s in t['sources']}
    tc = 'all standard' if tiers == {'standard'} else ('all default' if tiers == {'default'} else 'mixed')
    qown = (x['owner'] or '') if x['owner_kind'] != 'system' else ''
    reach = ['own' if srcinfo[(x['library'], x['system_key'], s)]['owner'] == qown and qown else 'other' for s in t['sources']]
    items.append(dict(t=t, x=x, rule=rq['rule_id'], eps=eps, a=a, lam=lam, r=rr, margin=m, status=status, tc=tc,
                      ms='multi-source' if len(a) > 1 else 'single-source', reach=reach, linear=x['linear']))

with open(os.path.join(OUT, 'run_full_requirements_audit.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# Characterize + Audit: requirement = rule applied to a quantity; sources; cross-model reach (own/other component). LibraryCorpus %s\n' % COMMIT)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'rule', 'bound_halfwidth', 'sources', 'reach', 'tiers', 'source_mix', 'class'])
    for z in items:
        w.writerow([z['x']['library'], z['x']['system_key'], z['x']['quantity'], z['rule'], float(z['eps']), ';'.join(z['t']['sources']),
                    ';'.join(z['reach']), ';'.join(z['t']['tier']), z['ms'], 'linear' if z['linear'] else 'nonlinear'])
with open(os.path.join(OUT, 'run_full_score.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# Score: margin = bound - r, r = sum a(s) + a(lambda) from run (a). at_bound: |margin| <= 1e-9 bound. LibraryCorpus %s\n' % COMMIT)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'rule', 'bound', 'r', 'a_lambda', 'margin', 'status', 'tier_class', 'source_mix', 'class'])
    for z in items:
        w.writerow([z['x']['library'], z['x']['system_key'], z['x']['quantity'], z['rule'], float(z['eps']), float(z['r']), float(z['lam']),
                    float(z['margin']), z['status'], z['tc'], z['ms'], 'linear' if z['linear'] else 'nonlinear'])

# ---------------- Adjust: Eq. 8 per system over its violated quantities


def build(viol, shrink=Fr(0)):
    srcs = sorted({s for z in viol for s in z['t']['sources']})
    nl = [i for i, z in enumerate(viol) if not z['linear']]
    var = srcs + ['u%d' % i for i in nl] + ['t%d' % i for i in nl]
    ix = {v: j for j, v in enumerate(var)}
    A, b = [], []
    for i, z in enumerate(viol):
        row = [Fr(0)] * len(var)
        for s, a in zip(z['t']['sources'], z['a']):
            row[ix[s]] += a
        if not z['linear']:
            row[ix['t%d' % i]] += z['lam']
        A.append(row); b.append(z['eps'] * (1 - shrink))
        if not z['linear']:
            for s in z['t']['sources']:                   # u_i >= k_s
                rr = [Fr(0)] * len(var); rr[ix[s]] = Fr(1); rr[ix['u%d' % i]] = Fr(-1); A.append(rr); b.append(Fr(0))
            for a0, a1 in CHORD:                            # t_i >= chord(u_i)
                rr = [Fr(0)] * len(var); rr[ix['u%d' % i]] = a0 + a1; rr[ix['t%d' % i]] = Fr(-1); A.append(rr); b.append(a0 * a1)
    lo = [kmin[(viol[0]['x']['library'], viol[0]['x']['system_key'], s)] for s in srcs] + [Fr(0)] * (2 * len(nl))
    hi = [Fr(1)] * len(var)
    c = [Fr(1)] * len(srcs) + [Fr(0)] * (2 * len(nl))    # maximise sum k_s
    return srcs, nl, var, A, b, lo, hi, c


def exact_ok(A, b, x):
    return all(sum(ai * xi for ai, xi in zip(row, x)) <= bi for row, bi in zip(A, b))


def complete(srcs, nl, viol, k):
    """u, t from k as the shaped derivation: u = max k_s over the quantity's sources, t = max(0, chords(u))."""
    x = list(k)
    us, ts = [], []
    for i in nl:
        u = max(k[srcs.index(s)] for s in viol[i]['t']['sources'])
        us.append(u); ts.append(max([Fr(0)] + [(a0 + a1) * u - a0 * a1 for a0, a1 in CHORD]))
    return x + us + ts


def dual_ub(A, b, lo, hi, c, y):
    """exact upper bound on max c.x s.t. Ax <= b, lo <= x <= hi, for any y >= 0 (weak duality)."""
    ub = sum(bi * yi for bi, yi in zip(b, y))
    for j in range(len(c)):
        red = c[j] - sum(A[i][j] * y[i] for i in range(len(A)))
        ub += red * (hi[j] if red > 0 else lo[j])
    return ub


adj_rows, rev_rows, revised = [], [], []
by_sys = defaultdict(list)
for z in items:
    by_sys[(z['x']['library'], z['x']['system_key'])].append(z)
groups = []
for (L, key), zs in sorted(by_sys.items()):
    viol_all = [z for z in zs if z['status'] == 'violated']
    # groups = connected components of the rule-source graph (rules that share a source), as in the paper
    parent = {}

    def find(u):
        parent.setdefault(u, u)
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u
    for i, z in enumerate(viol_all):
        for s in z['t']['sources']:
            ra, rb = find(('q', i)), find(('s', s))
            if ra != rb:
                parent[ra] = rb
    comp = defaultdict(list)
    for i, z in enumerate(viol_all):
        comp[find(('q', i))].append(z)
    for gi, viol in enumerate(sorted(comp.values(), key=lambda g: g[0]['x']['quantity'])):
        gid = '%s#%d' % (key, gi + 1)
        # per-quantity certificate: rows are monotone, so a row that exceeds its bound at k = k_min stays infeasible
        unreal = []
        for z in viol:
            s1, n1, v1, A1, b1, l1, _, _ = build([z])
            x1 = complete(s1, n1, [z], l1[:len(s1)])
            if sum(A1[0][j] * x1[j] for j in range(len(v1))) > b1[0]:
                unreal.append(z)
        srcs, nl, var, A, b, lo, hi, c = build(viol)
        k, gamma = None, None
        if unreal:
            verdict = 'unrealizable'
            cert = 'exact: %d member rule(s) exceed their bound at k = k_min' % len(unreal)
        else:
            verdict, cert = 'undecided', ''
            for shrink in (Fr(0), Fr(1, 10 ** 9), Fr(1, 10 ** 6), Fr(1, 10 ** 4)):
                _, _, _, As, bs, _, _, _ = build(viol, shrink)
                res = linprog(-np.array([float(v) for v in c]), A_ub=np.array([[float(v) for v in r] for r in As]),
                              b_ub=np.array([float(v) for v in bs]), bounds=list(zip([float(v) for v in lo], [float(v) for v in hi])),
                              method='highs')
                if res.status != 0:
                    continue
                kk = [min(max(F(v), lo[j]), hi[j]) for j, v in enumerate(res.x[:len(srcs)])]
                xx = complete(srcs, nl, viol, kk)
                if exact_ok(A, b, xx):
                    verdict, k = 'realizable', kk
                    y = [max(F(-v), Fr(0)) for v in res.ineqlin.marginals]
                    ub = dual_ub(A, b, lo, hi, c, y + [Fr(0)] * (len(A) - len(y)))
                    gamma = ub - sum(kk)                  # = proposal tightening - exact lower bound on the tightening
                    cert = 'exact: proposal satisfies every row; exact dual bound (shrink %s)' % shrink
                    break
        mixes = Counter(z['ms'] for z in viol)
        tcs = Counter(z['tc'] for z in viol)
        groups.append(dict(gid=gid, L=L, key=key, viol=viol, srcs=srcs, nl=nl, verdict=verdict, k=k, gamma=gamma, unreal=unreal))
        adj_rows.append([L, gid, len(viol), len(srcs), sum(1 for z in viol if not z['linear']), verdict,
                         '' if k is None else float(sum(1 - v for v in k)), '' if gamma is None else float(gamma),
                         '' if gamma is None else str(gamma), cert, ';'.join('%s:%d' % kv for kv in sorted(mixes.items())),
                         ';'.join('%s:%d' % kv for kv in sorted(tcs.items()))])
        for z in viol:
            own_cert = 'own certificate' if z in unreal else ('group unrealizable via another member' if verdict == 'unrealizable' else '')
            if k is not None:
                new = [z['a'][j] * k[srcs.index(s)] for j, s in enumerate(z['t']['sources'])]
                tnew = 0 if z['linear'] else z['lam'] * complete(srcs, nl, viol, k)[len(srcs) + len(nl) + nl.index(viol.index(z))]
                rev_rows.append([L, key, z['x']['quantity'], verdict, z['ms'], z['tc'], 'linear' if z['linear'] else 'nonlinear',
                                 ';'.join(z['t']['sources']), ';'.join('%.12g' % float(k[srcs.index(s)]) for s in z['t']['sources']),
                                 float(z['eps']), float(z['r']), float(sum(new) + tnew),
                                 'exact (linear)' if z['linear'] else 'pending renewed propagation', gid, len(viol), own_cert])
                if not z['linear']:
                    t = z['t']
                    c0 = [(F(l) + F(h)) / 2 for l, h in zip(t['lo'], t['hi'])]
                    hw = [(F(h) - F(l)) / 2 for l, h in zip(t['lo'], t['hi'])]
                    kk = [k[srcs.index(s)] for s in t['sources']]
                    lo_r = [float(cc - kv * h) for cc, kv, h in zip(c0, kk, hw)]
                    hi_r = [float(cc + kv * h) for cc, kv, h in zip(c0, kk, hw)]
                    revised.append(dict(id=t['id'], rhs=t['rhs'], in_safe=t['in_safe'], sources=t['sources'], lo=lo_r, hi=hi_r,
                                        lo_std=lo_r, hi_std=hi_r, eps=float(z['eps']), library=L, system_key=key, quantity=z['x']['quantity']))
            else:
                rev_rows.append([L, key, z['x']['quantity'], verdict, z['ms'], z['tc'], 'linear' if z['linear'] else 'nonlinear',
                                 ';'.join(z['t']['sources']), '', float(z['eps']), float(z['r']), '', 'n/a (no revision)', gid, len(viol), own_cert])
json.dump([dict(gid=g['gid'], L=g['L'], key=g['key'], verdict=g['verdict'], n=len(g['viol']),
                quantities=[z['x']['quantity'] for z in g['viol']], k=None if g['k'] is None else [str(v) for v in g['k']],
                srcs=g['srcs'], gamma=None if g['gamma'] is None else str(g['gamma'])) for g in groups],
          open(os.path.join(OUT, 'run_full_groups.json'), 'w', encoding='utf-8'), indent=1)

with open(os.path.join(OUT, 'run_full_adjust.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# Adjust per group (rules sharing sources): Eq. 8 once per group, k_s in [k_min, 1]; verdict decided in exact rational arithmetic. LibraryCorpus %s\n' % COMMIT)
    w = csv.writer(f)
    w.writerow(['library', 'group', 'violated_quantities', 'sources_in_lp', 'nonlinear_quantities', 'verdict', 'total_tightening',
                'gamma', 'gamma_exact', 'certificate', 'source_mix', 'tier_class'])
    w.writerows(adj_rows)
with open(os.path.join(OUT, 'run_full_revisions.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('# per violated quantity: revision k, r before, r after (model), Proposition 1 status. LibraryCorpus %s\n' % COMMIT)
    w = csv.writer(f)
    w.writerow(['library', 'system_key', 'quantity', 'verdict', 'source_mix', 'tier_class', 'class', 'sources', 'k', 'bound', 'r_before', 'r_after_model', 'counterfactual', 'group', 'group_size', 'unrealizable_by'])
    w.writerows(rev_rows)
json.dump(revised, open(os.path.join(OUT, 'revised_tasks.json'), 'w', encoding='utf-8'))

# ---------------- report
print('LibraryCorpus %s; rules.csv and kmin.csv hashes verified' % COMMIT)
print('Characterize/Audit: %d requirements in %d systems; reach own %d / other %d (source-quantity pairs)' % (
    len(items), len(by_sys), sum(r == 'own' for z in items for r in z['reach']), sum(r == 'other' for z in items for r in z['reach'])))
for key in ('ms', 'tc'):
    for g in sorted({z[key] for z in items}):
        zz = [z for z in items if z[key] == g]
        cnt = Counter(z['status'] for z in zz)
        print('  Score %-14s n=%3d holds %3d at_bound %3d violated %3d' % (g, len(zz), cnt['holds'], cnt['at_bound'], cnt['violated']))
cnt = Counter(z['status'] for z in items)
print('  Score all            n=%3d holds %3d at_bound %3d violated %3d' % (len(items), cnt['holds'], cnt['at_bound'], cnt['violated']))
v = Counter(r[5] for r in adj_rows)
print('Adjust: %d groups (%d with more than one rule): %s' % (len(adj_rows), sum(int(r[2]) > 1 for r in adj_rows), dict(v)))
print('revisions of nonlinear quantities to re-propagate: %d' % len(revised))
