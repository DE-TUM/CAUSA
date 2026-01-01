"""A11 step 4: Adjust landscape data for the clearance `overlap` (UncertainTree cps4), rules UT-OV-1
(r_hat <= 2) and UT-OV-2 (r_hat <= 4).

usage: python a11_landscape.py <results/a11 dir> <figure data dir>
Records (tag icsa2027-eval): results_v21/a5/ut/ut_ov_info.jsonl (the element's system: g, owners,
constraint rows), ut_ov_plan.json and ut_ov_runs.jsonl (CAUSA-joint, the certified least-tightening
revision per rule).
r_hat_e(k): eval_fix/phase3_build/p3_landscape.rhat (the counterfactual: exact dual upper bound / 2, and
the LP value / 2) on a 101 x 101 grid k = (k_caliper, k_disc) = (i/100, j/100), i, j = 0..100; checked
against the closed form 5 k_caliper + 3 k_disc in exact rationals (the same binary k) -- any
difference is a STOP (exit 2).
Writes to <results/a11 dir>:
  landscape_grid.csv        i, j, k_caliper, k_disc, r_hat (dual), r_hat_lp, closed_form, equal
  landscape_boundaries.csv  r_hat = 2 and r_hat = 4 inside [0, 1]^2 (end points, exact and float)
  landscape_regions.csv     feasible region r_hat <= eps per rule (polygon vertices, for the shading)
  landscape_points.csv      declared point (1, 1); least-tightening point per rule (record k, r_hat,
                            total tightening, certificate); the line k_caliper = 1
and the same boundary, region and point tables to <figure data dir> (ut_landscape_boundaries.csv,
ut_landscape_regions.csv,
ut_landscape_points.csv) for figures/ut_landscape.tex.
"""
import csv
import json
import math
import os
import subprocess
import sys
from fractions import Fraction as Fr

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'adjust'))
sys.path.insert(0, os.path.join(ROOT, 'eval', 'common'))
import causa_root  # noqa: E402
import p3_landscape as pl  # noqa: E402

TAG = 'icsa2027-eval'
UT = 'results_v21/a5/ut/'
RULES = [('utree/cps4/UT-OV-1', 2), ('utree/cps4/UT-OV-2', 4)]
N = 101
XS, YS = 'caliper_x', 'd_disc'


def show(p):
    return causa_root.record(TAG, p)   # CAUSA: the copied record


def stamp(t):
    return next((l for l in t.splitlines() if l.startswith('#')), '(no stamp)').lstrip('# ')


def jl(t):
    return [json.loads(x) for x in t.splitlines() if x.startswith('{')]


def segment(eps, a, b):
    """end points of a*x + b*y = eps inside [0,1]^2 (exact)."""
    pts = set()
    for x in (Fr(0), Fr(1)):
        y = (eps - a * x) / b
        if 0 <= y <= 1:
            pts.add((x, y))
    for y in (Fr(0), Fr(1)):
        x = (eps - b * y) / a
        if 0 <= x <= 1:
            pts.add((x, y))
    return sorted(pts)


def main(out, figdata):
    try:
        code = subprocess.check_output(['git', '-C', ROOT, 'rev-parse', '--short=12', 'HEAD'],
                                       stderr=subprocess.DEVNULL).decode().strip()
        dirty = subprocess.check_output(['git', '-C', ROOT, 'status', '--porcelain']).decode().strip()
    except (OSError, subprocess.CalledProcessError):   # a plain copy without .git (the unpacked zip)
        code, dirty = 'no-git', ''
    ti, tp, tr = show(UT + 'ut_ov_info.jsonl'), show(UT + 'ut_ov_plan.json'), show(UT + 'ut_ov_runs.jsonl')
    head = ['A11 landscape at %s%s; records at tag %s:' % (code, '+dirty' if dirty else '', TAG),
            '  %sut_ov_info.jsonl  %s' % (UT, stamp(ti)), '  %sut_ov_runs.jsonl  %s' % (UT, stamp(tr)),
            '  %sut_ov_plan.json  %s' % (UT, json.loads(tp).get('provenance', '(no stamp)'))]
    info = {j['task']: j for j in jl(ti)}
    runs = {j['task']: j for j in jl(tr)}
    plan = {t['id']: t for t in pl.L(json.loads(tp)['tasks'])}
    rec = info[RULES[0][0]]
    assert info[RULES[1][0]]['sys'] == rec['sys'], 'the two rules read different systems'
    a, g, own, R, rhs = pl.atom(rec, RULES[0][1])
    stops = []
    if R:
        stops.append('constraint rows present: %r' % R)
    # ---------------- grid
    rows, maxd, maxl = [], 0.0, 0.0
    for i in range(N):
        for j in range(N):
            k = {XS: i / (N - 1), YS: j / (N - 1)}
            ub, lp = pl.rhat(a, k)
            cf = 5 * Fr(k[XS]) + 3 * Fr(k[YS])
            eq = ub == float(cf)
            maxd = max(maxd, abs(ub - float(cf))); maxl = max(maxl, abs(lp - float(cf)))
            if not eq:
                stops.append('grid (%d,%d): r_hat %r != 5 k_c + 3 k_d %r' % (i, j, ub, float(cf)))
            rows.append([i, j, repr(k[XS]), repr(k[YS]), repr(ub), repr(lp), repr(float(cf)), int(eq)])
    with open(os.path.join(out, 'landscape_grid.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write(''.join('# %s\n' % h for h in head))
        f.write('# system: g %r, owners %r, constraint rows %r; closed form 5 k_caliper + 3 k_disc; '
                'max |r_hat - closed form| over the grid: dual %r, LP %r\n' % (g, own, R, maxd, maxl))
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['i', 'j', 'k_caliper', 'k_disc', 'r_hat', 'r_hat_lp', 'closed_form', 'equal'])
        w.writerows(rows)
    # ---------------- boundaries
    coef = {o: abs(Fr(gi)) for gi, o in zip(g, own)}
    bnd = []
    for rid, eps in RULES:
        for x, y in segment(Fr(eps), coef[XS], coef[YS]):
            bnd.append([rid.split('/')[-1], eps, str(x), str(y), repr(float(x)), repr(float(y))])
    # feasible region r_hat <= eps inside [0,1]^2: the boundary end points and the feasible corners,
    # counter-clockwise (for the shading); the closing vertex repeats the first
    reg = []
    for rid, eps in RULES:
        V = segment(Fr(eps), coef[XS], coef[YS]) + [(x, y) for x in (Fr(0), Fr(1)) for y in (Fr(0), Fr(1))
                                                     if coef[XS] * x + coef[YS] * y <= eps]
        V = sorted(set(V))
        cx = sum(float(v[0]) for v in V) / len(V); cy = sum(float(v[1]) for v in V) / len(V)
        V.sort(key=lambda v: math.atan2(float(v[1]) - cy, float(v[0]) - cx))
        for n, (x, y) in enumerate(V + V[:1]):
            reg.append([rid.split('/')[-1], eps, n, repr(float(x)), repr(float(y))])
    # ---------------- points
    pts = [['declared', 'declared', 0, 1, 1, repr(pl.rhat(a, {XS: 1.0, YS: 1.0})[0]), 0, '']]
    for rid, eps in RULES:
        cj = runs[rid]['causa_joint']; pj = plan[rid]['causa_joint']
        kx, ky = float(cj['k'][XS]), float(cj['k'][YS])
        cert = 'candidate %s; gap %r; re-propagated %r; readback_equal %s' % (pj.get('candidate'), pj.get('gap'), cj['value'], cj['readback_equal'])
        pts.append(['least_tightening', rid.split('/')[-1], eps, repr(kx), repr(ky), repr(cj['rhat']), repr(cj['cut']), cert])
    line = [['mount_fixed', 'k_caliper = 1', 1, 0, 1, 1]]
    for path, tabs in ((out, True), (figdata, False)):
        os.makedirs(path, exist_ok=True)
        pre = '' if tabs else 'ut_'
        with open(os.path.join(path, pre + 'landscape_boundaries.csv'), 'w', newline='', encoding='utf-8') as f:
            f.write(''.join('# %s\n' % h for h in head))
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['rule', 'eps', 'k_caliper_exact', 'k_disc_exact', 'k_caliper', 'k_disc']); w.writerows(bnd)
        with open(os.path.join(path, pre + 'landscape_regions.csv'), 'w', newline='', encoding='utf-8') as f:
            f.write(''.join('# %s\n' % h for h in head))
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['rule', 'eps', 'vertex', 'k_caliper', 'k_disc']); w.writerows(reg)
        with open(os.path.join(path, pre + 'landscape_points.csv'), 'w', newline='', encoding='utf-8') as f:
            f.write(''.join('# %s\n' % h for h in head))
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['kind', 'rule', 'eps', 'k_caliper', 'k_disc', 'r_hat', 'total_tightening', 'certificate']); w.writerows(pts)
            f.write('# line\n')
            for l in line:
                f.write('# %s %s from (%s, %s) to (%s, %s)\n' % tuple(l))
    print('grid points %d, max |r_hat - closed form|: dual %r, LP %r; stops %d' % (len(rows), maxd, maxl, len(stops)))
    for b in bnd:
        print('boundary', b)
    for p in pts:
        print('point', p)
    for s in stops[:10]:
        print('STOP', s)
    sys.exit(2 if stops else 0)


if __name__ == '__main__':
    main(*sys.argv[1:3])
