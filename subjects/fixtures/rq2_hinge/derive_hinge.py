"""Hinge fixtures for the min/max extension of flint_remainder.py (user, 2026-10-01).
Written before the extension. Records use the <tag>_nl.jsonl schema; the claim
checked is  g(u) - g_c - sum grad_j (u_j - c_j) in [shift - factor, shift + factor]
for every u in the hull. Writes ../out/hinge_nl.jsonl and EXPECTED_HINGE.json.

H1: v = min(x, 1), x in [0, 2], the kink AT the operating point x = 1.
    The averaged (central-difference) slope at the kink is (1 - (1 - h))/(2h) = 0.5.
    err(x) = min(x,1) - 1 - 0.5(x - 1) = -|x - 1|/2, so err in [-0.5, 0]: shift -0.25, factor 0.25.
H2: v = q - max(p, h) (DeltaIoT m12->m3 shape), q in [4.5, 5.5], p in [0, 2], h in [0.5, 1.5],
    operating point (5, 1, 1), kink p = h through it. Averaged slopes (1, -0.5, -0.5), g_c = 4.
    err = 1 - max(p,h) + 0.5p + 0.5h - 1 = -|p - h|/2, p - h in [-1.5, 1.5]: err in [-0.75, 0].
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def rec(key, expr, names, hull, centre, g_c, grad, shift, factor):
    return dict(label='hinge', element=key, key=key, expr_safe=expr, in_safe=names, inputs=names, hull=hull,
                centre=centre, g_c=g_c, coef=grad, grad=grad, rem_raw=[shift - factor, shift + factor],
                rem=[shift - factor, shift + factor], shift=shift, factor=factor, tau=0)


H1 = dict(expr='min(x, 1)', names=['x'], hull=[[0, 2]], centre=[1], g_c=1, grad=[0.5])
H2 = dict(expr='q - max(p, h)', names=['q', 'p', 'h'], hull=[[4.5, 5.5], [0, 2], [0.5, 1.5]],
          centre=[5, 1, 1], g_c=4, grad=[1, -0.5, -0.5])
H3 = dict(H2, grad=[1, -0.49999999999, -0.50000000001])   # slopes with numerical noise

cases = [
    ('H1a_exact_tight', H1, -0.25, 0.25, 'verified', 'the true remainder [-0.5, 0], no slack: '
     'the rewrite gives err = -|x-1|/2 exactly'),
    ('H1b_no_remainder', H1, 0, 0, 'violated', 'remainder omitted (the suspected main-session case): '
     'err(0) = -0.5'),
    ('H1c_slightly_short', H1, -0.25, 0.2499, 'violated', 'lower end -0.4999 > -0.5 = err(0) or err(2)'),
    ('H1d_naive_interval', H1, -0.5, 1.0, 'verified', 'naive interval arithmetic over the hull: '
     'min([0,2],1) - 1 - 0.5([0,2]-1) = [-1.5, 0.5]; loose but sound'),
    ('H1e_left_slope_short', dict(H1, grad=[1]), -0.5, 0.4, 'violated',
     'one-sided (left) slope 1: err = -(x-1) on x >= 1, 0 below: [-1, 0]; factor 0.4 too small'),
    ('H1f_left_slope_ok', dict(H1, grad=[1]), -0.5, 0.5, 'verified', 'left slope, [-1, 0] exactly'),
    ('H2a_exact_tight', H2, -0.375, 0.375, 'verified', 'err = -|p-h|/2 in [-0.75, 0]'),
    ('H2b_no_remainder', H2, 0, 0, 'violated', 'remainder omitted: err(p=0, h=1.5) = -0.75'),
    ('H3a_noisy_slopes_inflated', H3, -0.375, 0.375 + 1e-9, 'verified',
     'slopes off by 1e-11: residual linear terms <= 2e-11 << 1e-9 slack'),
    ('H3b_noisy_slopes_tight', H3, -0.375, 0.375, 'violated',
     'no slack: err = -|p-h|/2 - 1e-11 p + 1e-11 h; at the corner p = 2, h = 0.5 it is '
     '-0.75 - 1.5e-11 < -0.75'),
]
out, exp = [], {}
for key, H, sh, fa, want, why in cases:
    out.append(rec(key, H['expr'], H['names'], H['hull'], H['centre'], H['g_c'], H['grad'], sh, fa))
    exp[key] = dict(verdict=want, why=why)
os.makedirs(os.path.join(HERE, '..', 'out'), exist_ok=True)
with open(os.path.join(HERE, '..', 'out', 'hinge_nl.jsonl'), 'w') as f:
    for r in out:
        f.write(json.dumps(r) + '\n')
json.dump(exp, open(os.path.join(HERE, 'EXPECTED_HINGE.json'), 'w'), indent=1)
print('%d hinge records' % len(out))
