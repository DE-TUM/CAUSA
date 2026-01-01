"""A4c unit fixtures L01-L02 (expectations pre-registered in EVAL_DEFINITIONS_ARM2.md A4c,
09ca9a4). Calls the tool's own p3_plan.plan_task."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import p3_plan  # noqa: E402


def rec(g, own):
    src = [s for s in own if not s.startswith('lambda:')]
    return dict(task='L', element='e', D_status='ok', R_e=src, path=src, a_lambda=0, r_e=sum(map(abs, g)),
                sources=[dict(name=s, c=1.0, hw=abs(x), model='M', a=abs(x), L1=abs(x))
                         for s, x in zip(own, g) if not s.startswith('lambda:')],
                sys=dict(c=0, g=g, R=[], rhs=[], owner=own, origin=[]))


rows, bad = [], 0
p = p3_plan.plan_task(rec([1.0, 0.25], ['u', 'lambda:e']), dict(id='L01', element='e', kind='mag', eps=1.0))
for s in ('causa_joint', 'coef_joint'):
    rows += [('L01 %s status' % s, p[s]['status'], 'undecided_architecture'),
             ('L01 %s prop1_ii' % s, p[s].get('prop1_ii'), 'fail_lambda_held')]
p = p3_plan.plan_task(rec([1.0], ['u']), dict(id='L02', element='e', kind='mag', eps=1.0))
for s in ('causa_joint', 'coef_joint'):
    rows += [('L02 %s status' % s, p[s]['status'], 'ok'),
             ('L02 %s k_u within 1e-11 of 1' % s, abs(p[s]['k']['u'] - 1.0) <= 1e-11, True)]
for q, got, exp in rows:
    ok = got == exp
    bad += not ok
    print('%-40s got %-26r expected %-26r %s' % (q, got, exp, 'OK' if ok else 'MISMATCH'))
print('mismatches:', bad)
