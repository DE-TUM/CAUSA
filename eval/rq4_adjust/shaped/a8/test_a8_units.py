"""A8 unit fixtures (docs/amendments/A8.md), on the tool's own p3_plan.plan_task; expectations
derived by hand before any run.

- L03 (y = x^2, x = 1 + 1 xi; linear 2 xi, remainder factor 1/2 at k = 1, w = 1/2, c = 0; eps 0.4),
  input x with hw 1 (one block, source x). shaped: u >= k, t >= chord(u); on u in [0.15, 0.2]
  the chord is 0.35 u - 0.03, so 2 k + 0.5 (0.35 k - 0.03) = 0.4 gives k = 0.415 / 2.175 =
  0.190804598 (C2 interior: times (1 - 1e-12)); within 0.002 of the hand optimum 0.190890230 and
  below it (the chord lies above u^2).
- L04 (y = min(x, 1.5), x = 1 +- 1; kink off the centre, d = -0.5): shaped falls back to the fixed
  remainder; fixed: 0.75 k + 0.1875 <= 0.2 forces k <= 1/60 ... with the remainder held the
  program is undecided_architecture, never a k (record: rem [-0.25, 0.125], factor 0.1875).
- K01 (y = min(x, 1), x = 1 +- 1; kink at the centre, d = 0; slope 1/2, rem [-0.5, 0], w = 1/4;
  eps 0.3): regime A, t = u = k: 0.5 k + 0.25 k = 0.3 gives k = 0.4.
- L01 (synthetic lambda, no block export): shaped falls back to fixed, undecided (unchanged).
- L02 (control, no lambda): ok, k_u = 1, no A8 field.
"""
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


def sp(owner, factor, w, up, cls, expr, centre, blocks):
    return dict(owner=owner, relation=owner[len('lambda:'):], method='unit', factor=factor, w=w, M=0,
                delta=factor - w, oiv_round=0, upstream=up, split_ok=True, **{'class': cls},
                expr_safe=expr, in_safe=['x'], centre=centre, inputs=['x'], blocks=blocks)


BX = [dict(symbol='x', hw=1.0, owners=['x'], a=[1.0], separable=True, status='ok')]
rows = []


def chk(name, got, exp, tol=None):
    ok = (abs(got - exp) <= tol) if tol is not None else (got == exp)
    rows.append((name, got, exp, ok))


def run(mode, r, t):
    p3_plan.MODE = mode
    return p3_plan.plan_task(r, t)


T3 = dict(id='L03', element='y', kind='mag', eps=0.4)
r3 = rec([2.0, 0.5], ['x', 'lambda:y'], [sp('lambda:y', 0.5, 0.5, ['x'], 'T', 'x^2', 1.0, BX)])
cj = run('shaped', r3, T3)['causa_joint']
chk('L03 shaped status', cj['status'], 'ok')
chk('L03 shaped k_x', cj['k']['x'], 0.415 / 2.175, 1e-9)
chk('L03 shaped |k - 0.190890| <= 0.002', abs(cj['k']['x'] - 0.190890230) <= 0.002, True)
chk('L03 shaped k <= hand optimum', cj['k']['x'] <= 0.190890230, True)
chk('L03 shaped u_y = k', cj['u']['y'], cj['k']['x'], 1e-12)
chk('L03 shaped t_y = chord(u)', cj['t']['y'], 0.35 * cj['u']['y'] - 0.03, 1e-12)
chk('L03 shaped candidate', cj['candidate'], 'C2_interior')
chk('L03 shaped gap >= 0', cj['gap_nonneg'], True)
k = cj['k']['x']
chk('L03 shaped r\'(k) = 2k + k^2/2 <= eps', 2 * k + k * k / 2 <= 0.4, True)
for mode in ('fixed', 'scaled'):                          # unchanged by A8
    cj = run(mode, r3, T3)['causa_joint']
    chk('L03 %s status' % mode, cj['status'], 'undecided_architecture' if mode == 'fixed' else 'ok')
T4 = dict(id='L04', element='y', kind='mag', eps=0.2)
r4 = rec([0.75, 0.1875], ['x', 'lambda:y'], [sp('lambda:y', 0.1875, 0.1875, ['x'], 'M', 'min(x, 1.5)', 1.0, BX)])
cj = run('shaped', r4, T4)['causa_joint']
chk('L04 shaped status', cj['status'], 'undecided_architecture')
chk('L04 shaped mode', cj.get('remainder_mode'), 'fixed_fallback')
chk('L04 shaped relation regime', cj['relations'][0]['regime'], 'fixed: M_centre_off_kink')
chk('L04 shaped d', cj['relations'][0]['d'], -0.5)
chk('L04 shaped returns no k', 'k' in cj, False)
TK = dict(id='K01', element='y', kind='mag', eps=0.3)
rk = rec([0.5, 0.25], ['x', 'lambda:y'], [sp('lambda:y', 0.25, 0.25, ['x'], 'M', 'min(x, 1)', 1.0, BX)])
cj = run('shaped', rk, TK)['causa_joint']
chk('K01 shaped status', cj['status'], 'ok')
chk('K01 shaped regime', cj['relations'][0]['regime'], 'M: regime A, kink at the centre (t = u)')
chk('K01 shaped k_x', cj['k']['x'], 0.4, 1e-9)
chk('K01 shaped t = u', cj['t']['y'], cj['u']['y'], 0)
T1 = dict(id='L01', element='e', kind='mag', eps=1.0)
cj = run('shaped', rec([1.0, 0.25], ['u', 'lambda:e']), T1)['causa_joint']
chk('L01 shaped status', cj['status'], 'undecided_architecture')
chk('L01 shaped mode', cj.get('remainder_mode'), 'fixed_fallback')
T2 = dict(id='L02', element='e', kind='mag', eps=1.0)
cj = run('shaped', rec([1.0], ['u']), T2)['causa_joint']
chk('L02 shaped status', cj['status'], 'ok')
chk('L02 shaped k_u', cj['k']['u'], 1.0, 1e-11)
chk('L02 shaped no A8 field', 'remainder_mode' in cj, False)
bad = 0
for q, got, exp, ok in rows:
    bad += not ok
    print('%-42s got %-28r expected %-28r %s' % (q, got, exp, 'OK' if ok else 'MISMATCH'))
print('mismatches:', bad)
sys.exit(1 if bad else 0)
