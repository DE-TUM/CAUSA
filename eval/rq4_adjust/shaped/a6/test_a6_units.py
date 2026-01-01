"""A6 unit fixtures (docs/amendments/A6.md, step 4), on the tool's own p3_plan.plan_task.

Expectations are derived by hand in A6.md before any run:
- L01 (EVAL_DEFINITIONS_ARM2 A4c): columns u (g = 1) and lambda (g = 0.25), box Xi, mag(1).
  fixed mode: undecided_architecture, prop1_ii fail_lambda_held (unchanged).
  scaled mode without a split export: fixed_fallback, the same verdict.
  scaled mode, lambda all width-dependent (w = 0.25, c = 0, upstream u):
    r_hat(k, t) = k_u + 0.25 t, t >= k_u; optimum k_u = t = 0.8 (C2 interior point 0.8 (1 - 1e-12)),
    total tightening 0.2.
  scaled mode with padding (w = 0.2, c = 0.05): k_u + 0.2 t + 0.05 <= 1, so k_u = 0.95 / 1.2.
- L02 (control, no lambda): ok, k_u = 1, in both modes.
- L03 (y = x^2, Taylor order 1, x = 1 + 1 xi): linear part 2 xi, remainder xi^2 in [0, 1], so the
  lambda factor is 1/2 at k = 1 (w = 1/2, c = 0 in this analytic record), eps = 0.4.
  fixed: 2 k + 0.5 <= 0.4 has no solution -> undecided_architecture.
  scaled: 2 k + 0.5 t <= 0.4, t >= k -> k = t = 0.16, total tightening 0.84.
  re-propagation: r'(k) = 2 k + k^2 / 2, so the true optimum is k* = -2 + sqrt(4.8) = 0.190890;
  the LP returns k = 0.16 <= k* (over-tightening 0.030890), and r'(0.16) = 0.3328 <= 0.4.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'phase3_build'))
import p3_plan  # noqa: E402


def rec(g, own, split=None):
    src = [s for s in own if not s.startswith('lambda:')]
    r = dict(task='L', element='e', D_status='ok', R_e=src, path=src, a_lambda=0, r_e=sum(map(abs, g)),
             sources=[dict(name=s, c=1.0, hw=abs(x), model='M', a=abs(x), L1=abs(x))
                      for s, x in zip(own, g) if not s.startswith('lambda:')],
             sys=dict(c=0, g=g, R=[], rhs=[], owner=own, origin=[]))
    if split is not None:
        r['lambda_split'] = split
    return r


def sp(owner, factor, w, up):
    return dict(owner=owner, relation=owner[len('lambda:'):], method='unit', factor=factor, w=w,
                M=0, delta=factor - w, oiv_round=0, upstream=up, split_ok=True)


rows = []


def chk(name, got, exp, tol=None):
    ok = (abs(got - exp) <= tol) if tol is not None else (got == exp)
    rows.append((name, got, exp, ok))


def run(mode, r, t):
    p3_plan.MODE = mode
    return p3_plan.plan_task(r, t)


T1 = dict(id='L01', element='e', kind='mag', eps=1.0)
p = run('fixed', rec([1.0, 0.25], ['u', 'lambda:e']), T1)
chk('L01 fixed status', p['causa_joint']['status'], 'undecided_architecture')
chk('L01 fixed prop1_ii', p['causa_joint'].get('prop1_ii'), 'fail_lambda_held')
chk('L01 fixed no A6 field', 'remainder_mode' in p['causa_joint'], False)
p = run('scaled', rec([1.0, 0.25], ['u', 'lambda:e']), T1)
chk('L01 scaled, no split: status', p['causa_joint']['status'], 'undecided_architecture')
chk('L01 scaled, no split: mode', p['causa_joint'].get('remainder_mode'), 'fixed_fallback')
p = run('scaled', rec([1.0, 0.25], ['u', 'lambda:e'], [sp('lambda:e', 0.25, 0.25, ['u'])]), T1)
cj = p['causa_joint']
chk('L01 scaled: status', cj['status'], 'ok')
chk('L01 scaled: k_u', cj['k']['u'], 0.8, 1e-11)
chk('L01 scaled: t_e', cj['t']['e'], 0.8, 1e-11)
chk('L01 scaled: t >= k', cj['t']['e'] >= cj['k']['u'], True)
chk('L01 scaled: gap >= 0', cj['gap_nonneg'], True)
chk('L01 scaled: gap', cj['gap'], 0.0, 1e-9)
chk('L01 scaled: rhat_cert <= eps', cj['rhat_cert'] <= 1.0, True)
p = run('scaled', rec([1.0, 0.25], ['u', 'lambda:e'], [sp('lambda:e', 0.25, 0.2, ['u'])]), T1)
cj = p['causa_joint']
chk('L01 scaled, padding 0.05: k_u', cj['k']['u'], 0.95 / 1.2, 1e-11)
chk('L01 scaled, padding 0.05: gap', cj['gap'], 0.0, 1e-9)
T2 = dict(id='L02', element='e', kind='mag', eps=1.0)
for mode in ('fixed', 'scaled'):
    p = run(mode, rec([1.0], ['u']), T2)
    chk('L02 %s status' % mode, p['causa_joint']['status'], 'ok')
    chk('L02 %s k_u' % mode, p['causa_joint']['k']['u'], 1.0, 1e-11)
    chk('L02 %s no A6 field' % mode, 'remainder_mode' in p['causa_joint'], False)
T3 = dict(id='L03', element='y', kind='mag', eps=0.4)
r3 = rec([2.0, 0.5], ['x', 'lambda:y'], [sp('lambda:y', 0.5, 0.5, ['x'])])
p = run('fixed', r3, T3)
chk('L03 fixed status', p['causa_joint']['status'], 'undecided_architecture')
p = run('scaled', r3, T3)
cj = p['causa_joint']
chk('L03 scaled status', cj['status'], 'ok')
chk('L03 scaled k_x', cj['k']['x'], 0.16, 1e-11)
chk('L03 scaled t_y', cj['t']['y'], 0.16, 1e-11)
kstar = -2 + math.sqrt(4.8)
chk('L03 k <= k* (conservative)', cj['k']['x'] <= kstar, True)
chk('L03 over-tightening', kstar - cj['k']['x'], kstar - 0.16, 1e-11)
k = cj['k']['x']
chk('L03 r\'(k) = 2k + k^2/2 <= eps', 2 * k + k * k / 2 <= 0.4, True)
bad = 0
for q, got, exp, ok in rows:
    bad += not ok
    print('%-42s got %-24r expected %-24r %s' % (q, got, exp, 'OK' if ok else 'MISMATCH'))
print('mismatches:', bad)
sys.exit(1 if bad else 0)
