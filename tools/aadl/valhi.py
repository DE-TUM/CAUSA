"""Expected results of the value-bound rules valhi(u) under revision (third pass, step 2), without MATLAB.

usage: python -I tools/aadl/valhi.py   -> subjects/aadl/expected_valhi.csv

For every violated valhi rule in variants A and B: D_e = sum_s a_s x_s + constants, x_s in [c_s - r_s, c_s + r_s];
a revision scales every half-width by k_s in [k_min, 1] with k_min = 0 and keeps the centres. Then
  max D_e(k) = C + sum_s |a_s| r_s k_s,   C = sum_s a_s c_s + constants (the nominal value).
Realizable iff max D_e(0) = C <= u. If not, the record says so (the nominal exceeds the bound; no tightening of
uncertainty can help). If realizable, the least-total-tightening revision min sum(1 - k_s) s.t.
sum |a_s| r_s k_s <= u - C is the fractional knapsack of tools/aadl/oracle.least_revision (largest
contributions cut first). Each solution is verified by an LP duality certificate (a feasible dual of
max sum k s.t. sum w k <= b, 0 <= k <= 1 with the same objective value: lambda = 1/w of the marginal source,
mu_s = max(0, 1 - w_s lambda)) and, for n <= 16 sources, by enumerating all LP vertices.
"""
import csv
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from oracle import flatten, least_revision, r6  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
FIELDS = ['subject', 'variant', 'scenario', 'rule', 'element', 'u', 'hi', 'nominal_C', 'realizable', 'reason',
          'n_sources', 'needed_cut_of_width', 'least_revision_k', 'least_revision_total_cut', 'n_revised',
          'revised_views', 'predicted_max_D_e', 'lp_dual_certificate', 'lp_vertex_check', 'order_dependent']


def dual_ok(w, b, k):
    primal = sum(k.get(s, 1.0) for s in w)
    frac = [s for s, x in k.items() if 0 < x < 1]
    cut = [s for s, x in k.items() if x == 0]
    if frac:
        lam = 1.0 / w[frac[0]]
    elif cut:
        lam = 1.0 / min(w[s] for s in cut)       # the smallest fully cut contribution is the marginal one
    else:
        lam = 0.0
    mu = {s: max(0.0, 1.0 - w[s] * lam) for s in w}
    dual = b * lam + sum(mu.values())
    feas = all(w[s] * lam + mu[s] >= 1 - 1e-12 for s in w)
    return feas and abs(dual - primal) <= 1e-9 * max(1.0, primal), primal, dual


def vertices(w, b):
    names = list(w)
    best = -1.0
    for bits in itertools.product([0.0, 1.0], repeat=len(names)):
        for f in [None] + names:
            k = dict(zip(names, bits))
            if f is not None:
                k[f] = (b - sum(w[s] * k[s] for s in names if s != f)) / w[f]
                if not (-1e-12 <= k[f] <= 1 + 1e-12):
                    continue
            if sum(w[s] * k[s] for s in names) <= b + 1e-9:
                best = max(best, sum(k.values()))
    return best


def main():
    rows = []
    for r in csv.DictReader(open(os.path.join(ROOT, 'subjects', 'aadl', 'expected.csv'), encoding='utf-8')):
        if r['kind'] != 'valhi' or r['verdict'] != 'violated':
            continue
        subj = r['subject']
        fn = f'{subj}_mms.json' if r['variant'] == 'A' else f'{subj}_mms_B.json'
        S = {s['scenario_id']: s for s in json.load(open(os.path.join(ROOT, 'subjects', 'aadl', subj, fn)))}
        acc, const, view = flatten(S[r['scenario']], 'e_' + r['element'])
        C = const + sum(a * (x0 + x1) / 2 for a, v, d, x0, x1 in acc.values())
        w = {s: abs(a) * (x1 - x0) / 2 for s, (a, v, d, x0, x1) in acc.items() if x1 > x0 and a != 0}
        views = {s: acc[s][1] for s in w}
        u, hi = float(r['bound']), float(r['hi'])
        assert abs(C + sum(w.values()) - hi) <= 1e-9 * max(1, hi), (r['rule'], C, sum(w.values()), hi)
        row = dict(subject=subj, variant=r['variant'], scenario=r['scenario'], rule=r['rule'], element=r['element'],
                   u=u, hi=r6(hi), nominal_C=r6(C), n_sources=len(w), order_dependent=r['order_dependent'])
        if C > u:
            row.update(realizable='no', reason=f'nominal value {r6(C)} exceeds the bound {u} (max D_e at k=0 = C)')
        else:
            b = u - C
            contrib = {s: (x, views[s], False) for s, x in w.items()}
            k, after = least_revision(contrib, b)
            ok, primal, dual = dual_ok(w, b, k)
            vt = ''
            if len(w) <= 16:
                vt = 'agree' if abs(vertices(w, b) - primal) <= 1e-9 * max(1, primal) else 'DISAGREE'
            row.update(realizable='yes', reason='nominal within the bound',
                       needed_cut_of_width=r6(sum(w.values()) - b),
                       least_revision_k=';'.join(f'{s}={r6(x)}' for s, x in k.items()),
                       least_revision_total_cut=r6(sum(1 - x for x in k.values())), n_revised=len(k),
                       revised_views=';'.join(sorted({views[s] for s in k})),
                       predicted_max_D_e=r6(C + after),
                       lp_dual_certificate=f'{"ok" if ok else "FAIL"} (primal {r6(primal)}, dual {r6(dual)})',
                       lp_vertex_check=vt or f'skipped (n={len(w)} > 16)')
        rows.append(row)
    with open(os.path.join(ROOT, 'subjects', 'aadl', 'expected_valhi.csv'), 'w', newline='', encoding='utf-8') as f:
        wr = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        wr.writeheader()
        for row in rows:
            wr.writerow({k: row.get(k, '') for k in FIELDS})
    from collections import Counter
    print(len(rows), Counter((x['variant'], x['realizable']) for x in rows),
          Counter(x.get('lp_dual_certificate', '')[:4] for x in rows), Counter(x.get('lp_vertex_check', '')[:7] for x in rows))


if __name__ == '__main__':
    main()
