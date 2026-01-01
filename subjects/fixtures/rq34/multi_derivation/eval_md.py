"""Evaluate the additional-determining-relation fixtures (run_md.m output): per case the Proposition 1 verdict of
CAUSA's checker (approach/adjust/prop1.check_revision on the exported system), the counterfactual half-width
r_hat_e(k) (the exported Xi_e kept fixed, generator columns of revised sources scaled by k: an LP, max and min of
c + g K xi over Xi_e = {xi in [-1, 1]^n : R xi = rhs}), and the renewed propagation of the revised model.
usage: python eval_md.py <CAUSA root> <dir>"""
import json
import os
import sys

import numpy as np
from scipy.optimize import linprog

C, D = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(C, 'approach', 'adjust'))
import prop1  # noqa: E402

lst = lambda x: x if isinstance(x, list) else [x]  # noqa: E731


def hw(sys_, k):
    own = lst(sys_['owner'])
    g = np.array(lst(sys_['g']), float) * np.array([k.get(o, 1.0) for o in own])
    R = sys_.get('R') or []
    R = [r if isinstance(r, list) else [r] for r in lst(R)] if R else []
    rhs = np.array(lst(sys_.get('rhs')) if R else [], float)
    n = len(own)
    A = np.array(R, float) if R else None
    lo = linprog(g, A_eq=A, b_eq=rhs if R else None, bounds=[(-1, 1)] * n, method='highs')
    hi = linprog(-g, A_eq=A, b_eq=rhs if R else None, bounds=[(-1, 1)] * n, method='highs')
    return (-hi.fun - lo.fun) / 2


print('%-3s %-30s %-6s %-40s %-10s %-10s %-10s %s' % ('id', 'revision', 'prop1', 'failing row reason', 'baseline', 'r_hat(k)', 'renewed', 'agree'))
rows = []
for l in open(os.path.join(D, 'md_out.jsonl'), encoding='utf-8'):
    x = json.loads(l)
    s = x['rec']['sys']
    k = x['k']
    fail = prop1.check_revision(s, k)
    eq = [r for r in prop1.classify(s) if r['origin'] == 'equation']
    rh = hw(s, k)
    agree = abs(rh - x['renewed_hw']) <= 1e-9 * max(1, abs(rh))
    verdict = 'fail -> undecided' if fail else 'pass'
    why = '; '.join(f['why'] for f in fail)
    rows.append(dict(id=x['id'], k=k, equation_rows=[dict(sources=r['sources'], rhs=r['rhs']) for r in eq], prop1=verdict,
                     why=why, baseline_hw=x['baseline_hw'], baseline_hw_lp=hw(s, {}), r_hat=rh, renewed=x['renewed_hw'],
                     agree=agree, v_D=x['v_D'], v_D_renewed=x['v_D_renewed']))
    print('%-3s %-30s %-6s %-40s %-10.6g %-10.6g %-10.6g %s' % (x['id'], json.dumps(k), 'fail' if fail else 'pass', why[:40],
                                                            x['baseline_hw'], rh, x['renewed_hw'], agree))
    print('    equation rows:', [(r['sources'], r['rhs']) for r in eq], '| v: D', x['v_D'], '-> renewed', x['v_D_renewed'])
json.dump(rows, open(os.path.join(D, 'md_results.json'), 'w'), indent=1)
