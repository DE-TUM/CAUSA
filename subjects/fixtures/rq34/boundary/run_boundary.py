"""Review item 2 unit fixtures B01-B03 (expectations pre-registered in
eval_fix/phase3/REVIEW_ITEMS_PREREG.md, 099a53b). Calls the tool's own p3_plan code."""
import os
import sys
from fractions import Fraction as Fr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import p3_plan  # noqa: E402
from unreal import Atom  # noqa: E402


def rec(g, own):
    return dict(task='B', element='e', D_status='ok', R_e=own, path=own, a_lambda=0, r_e=sum(map(abs, g)),
                sources=[dict(name=s, c=1.0, hw=abs(x), model='M', a=abs(x), L1=abs(x)) for s, x in zip(own, g)],
                sys=dict(c=0, g=g, R=[], rhs=[], owner=own, origin=[]))


rows, bad = [], 0
# B01: eps = 0, one source, box: only k = 0
p = p3_plan.plan_task(rec([1.0], ['s']), dict(id='B01', element='e', kind='mag', eps=0.0))
cj, co = p['causa_joint'], p['coef_joint']
rows += [('B01 causa status', cj['status'], 'ok'), ('B01 causa k_s', cj.get('k', {}).get('s'), 0.0),
         ('B01 coef status', co['status'], 'ok'), ('B01 coef k_s', co.get('k', {}).get('s'), 0.0)]
# B02: k_min on the bound; eps 0.5, g = [1, 1], k_min 0.25 each: only (0.25, 0.25)
a = Atom('B02', 'e', 'mag', 2 * Fr('0.5'), [1.0, 1.0], [], [], ['s1', 's2'])
kk, val, n, st, cand = p3_plan.solve_certified(a, ['s1', 's2'], {'s1': 0.25, 's2': 0.25}, ['s1', 's2'], retry=True)
rows += [('B02 status', st, 'ok'), ('B02 candidate', cand, 'C1_boundary'), ('B02 k', kk, {'s1': 0.25, 's2': 0.25}),
         ('B02 certified 2*r_hat == 2*eps exactly', val == a.rhs, True)]
# B03: control, k_min 0: interior exists
kk3, val3, n3, st3, cand3 = p3_plan.solve_certified(a, ['s1', 's2'], {'s1': 0.0, 's2': 0.0}, ['s1', 's2'], retry=True)
d3 = (2 - sum(kk3.values())) - 1.5
rows += [('B03 status', st3, 'ok'), ('B03 candidate', cand3, 'C2_interior'),
         ('B03 delta in [6e-13, 5e-12]', 6e-13 <= d3 <= 5e-12, True)]
for q, got, exp in rows:
    ok = got == exp
    bad += not ok
    print('%-42s got %-30r expected %-30r %s' % (q, got, exp, 'OK' if ok else 'MISMATCH'))
print('B03 delta =', d3)
print('mismatches:', bad)
