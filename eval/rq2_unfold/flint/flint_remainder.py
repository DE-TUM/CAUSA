"""Independent rigorous check of every remainder bound (DESIGN.md §7.4), outside MATLAB.

For each non-linear equation v = g(u) exported by mmscore.state (<tag>_nl.jsonl),
the module represents v as
    g_c + shift + sum_j grad_j (u_j - c_j) + factor * xi,  |xi| <= 1.
The claim checked here, in ball arithmetic (python-flint / Arb, rigorous
outward rounding), is

    for every u in H*:   g(u) - g_c - sum_j grad_j (u_j - c_j)  in  [shift - factor, shift + factor]

where H* is the input box: the exported hull, widened to the rigorous LP bounds
of each input's D set when <tag>_cert.csv is given (tools/lp_certificate.py).
Every exported float enters Arb exactly. Method: branch and bound; on each box
the error is enclosed by the natural interval extension intersected with the
mean-value form (derivatives by sympy, evaluated in Arb); a box is split along
its widest side until its enclosure lies in the target or the budget is spent.

min / max (user, 2026-10-01; v2.1 wind cap and DeltaIoT): Arb's min and max are
exact on balls, but the natural extension of a hinge remainder overestimates by the
box width next to the kink, so bisection could not close a tight bound. For an
expression containing Min or Max, the error term is therefore built SYMBOLICALLY in
exact rationals, with min(a,b) = (a+b-|a-b|)/2 and max(a,b) = (a+b+|a-b|)/2, and
expanded, so the linear parts cancel exactly; the result is evaluated by the natural
extension (Abs is exact on balls) with the same bisection. The mean-value form is
not used there (no derivative at the kink). Every other expression is unchanged.

Verdicts: verified | violated (a point whose ball lies outside the target) |
unverified (budget spent; never counted as verified) | unparsed.

usage: python flint_remainder.py <tag> [--cert <tag>_cert.csv] [--budget N]
"""
import argparse
import csv
import json
import os
import re
import sys

from fractions import Fraction as Q

import flint
import sympy as sp

HERE = os.path.dirname(os.path.abspath(__file__))
import sys as _sys
_sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'common'))
from prov import out_dir, nocomment, stamp_line  # noqa: E402
OUT = out_dir(__file__)
flint.ctx.prec = 128

FUN = {'sin': 'sin', 'cos': 'cos', 'tan': 'tan', 'exp': 'exp', 'log': 'log', 'sqrt': 'sqrt',
       'atan': 'atan', 'asin': 'asin', 'acos': 'acos', 'sinh': 'sinh', 'cosh': 'cosh', 'tanh': 'tanh'}


def arb_of(x):
    return flint.arb(x) if not isinstance(x, flint.arb) else x


def ev(e, env):
    """Evaluate a sympy expression in Arb ball arithmetic."""
    if e.is_Symbol:
        return env[e.name]
    if e.is_Integer:
        return flint.arb(int(e))
    if e.is_Rational:
        return flint.arb(int(e.p)) / flint.arb(int(e.q))
    if e.is_Float:
        return flint.arb(sp.Rational(e).p) / flint.arb(sp.Rational(e).q)
    if e == sp.pi:
        return flint.arb.pi()
    if e == sp.E:
        return flint.arb(1).exp()
    if e.is_Add:
        s = flint.arb(0)
        for a in e.args:
            s = s + ev(a, env)
        return s
    if e.is_Mul:
        s = flint.arb(1)
        for a in e.args:
            s = s * ev(a, env)
        return s
    if e.is_Pow:
        b, x = e.args
        B = ev(b, env)
        if x.is_Integer:
            n = int(x)
            if n >= 0:
                if n % 2 == 0 and B.contains(0):
                    # even power of a ball containing 0: [0, max^2..] rigorous and tight
                    m = abs(B).upper()
                    return flint.arb(0).union(m ** n)
                return B ** n
            return flint.arb(1) / (B ** (-n))
        if x == sp.Rational(1, 2):
            return B.sqrt()
        return (ev(x, env) * B.log()).exp()
    if e.func.__name__ == 'Abs':
        B = ev(e.args[0], env)
        if B.contains(0):
            # python-flint's abs() of a ball straddling 0 is |mid| +- rad, which reaches
            # below 0; [0, max|x|] is the tight, still rigorous enclosure (as for even powers)
            return flint.arb(0).union(abs(B).upper())
        return abs(B)
    if e.func.__name__ in ('Min', 'Max'):              # exact on balls (monotone)
        v = ev(e.args[0], env)
        for a in e.args[1:]:
            v = v.min(ev(a, env)) if e.func.__name__ == 'Min' else v.max(ev(a, env))
        return v
    name = e.func.__name__
    if name in FUN:
        return getattr(ev(e.args[0], env), FUN[name])()
    raise ValueError('unsupported ' + name)


def parse(expr_safe, names):
    s = expr_safe.replace('.^', '**').replace('.*', '*').replace('./', '/').replace('^', '**')
    # names are replaced by neutral placeholders first: an element may be called
    # like a Python keyword (CoCoME 'lambda'), which sympify cannot parse
    for k, n in sorted(enumerate(names), key=lambda t: -len(t[1])):
        s = re.sub(r'(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])' % re.escape(n), 'zzv%dzz' % k, s)
    loc = {'zzv%dzz' % k: sp.Symbol(n) for k, n in enumerate(names)}
    loc.update({'pi_val': sp.pi, 'g': sp.Rational(981, 100), 'min': sp.Min, 'max': sp.Max})
    return sp.sympify(s, locals=loc)


def lst(x):
    return x if isinstance(x, list) else [x]


def box_ball(lo, hi):
    return flint.arb(lo).union(flint.arb(hi))


class NotRational(Exception):
    pass


def _rmul(a, b):
    p = [a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1]]
    return (min(p), max(p))


def rev(e, env):
    """EXACT rational interval evaluation (Fractions; nothing is rounded) for expressions
    built from + - * integer powers, abs, min, max and rational constants. Anything else
    raises NotRational and the Arb path is used."""
    if e.is_Symbol:
        return env[e.name]
    if e.is_Rational or e.is_Integer or e.is_Float:
        q = sp.Rational(e)
        v = Q(int(q.p), int(q.q))
        return (v, v)
    if e.is_Add:
        lo, hi = Q(0), Q(0)
        for a in e.args:
            x = rev(a, env); lo += x[0]; hi += x[1]
        return (lo, hi)
    if e.is_Mul:
        v = (Q(1), Q(1))
        for a in e.args:
            v = _rmul(v, rev(a, env))
        return v
    if e.is_Pow and e.args[1].is_Integer and int(e.args[1]) >= 0:
        b, n = rev(e.args[0], env), int(e.args[1])
        v = (Q(1), Q(1))
        for _ in range(n):
            v = _rmul(v, b)
        if n % 2 == 0 and b[0] < 0 < b[1]:
            v = (Q(0), v[1])
        return v
    name = e.func.__name__
    if name == 'Abs':
        b = rev(e.args[0], env)
        if b[0] >= 0:
            return b
        if b[1] <= 0:
            return (-b[1], -b[0])
        return (Q(0), max(-b[0], b[1]))
    if name in ('Min', 'Max'):
        v = rev(e.args[0], env)
        for a in e.args[1:]:
            w = rev(a, env)
            v = (min(v[0], w[0]), min(v[1], w[1])) if name == 'Min' else (max(v[0], w[0]), max(v[1], w[1]))
        return v
    raise NotRational(name)


def check_rational(rec, hull_star, budget, err_sym, names):
    """The hinge path in exact rationals: the same claim and bisection as check(), with
    no rounding anywhere, so a bound that touches the remainder exactly CAN verify.
    Only the variables that occur in the error term are split."""
    tlo = Q(rec['shift']) - Q(rec['factor'])
    thi = Q(rec['shift']) + Q(rec['factor'])
    occ = {s.name for s in err_sym.free_symbols}
    split = [j for j, n in enumerate(names) if n in occ]
    rev(err_sym, {n: (Q(lo), Q(lo)) for n, (lo, hi) in zip(names, hull_star)})   # NotRational early
    stack = [[(Q(lo), Q(hi)) for lo, hi in hull_star]]
    n = 0
    while stack:
        ends = stack.pop()
        n += 1
        if n > budget:
            return 'unverified', 'budget %d spent (exact rationals)' % budget, n
        v = rev(err_sym, {nm: e for nm, e in zip(names, ends)})
        if v[0] >= tlo and v[1] <= thi:
            continue
        mid = [(lo + hi) / 2 for lo, hi in ends]
        pv = rev(err_sym, {nm: (m, m) for nm, m in zip(names, mid)})[0]
        if pv < tlo or pv > thi:
            return 'violated', 'at %s err %s target [%s, %s] (exact)' % (
                [float(m) for m in mid], float(pv), float(tlo), float(thi)), n
        if not split:
            return 'violated', 'constant error %s outside the target (exact)' % float(pv), n
        j = max(split, key=lambda k: ends[k][1] - ends[k][0])
        lo, hi = ends[j]
        left, right = list(ends), list(ends)
        left[j] = (lo, mid[j])
        right[j] = (mid[j], hi)
        stack += [left, right]
    return 'verified', 'exact rationals', n


def check(rec, hull_star, budget):
    names = lst(rec['in_safe'])
    try:
        ex = parse(rec['expr_safe'], names)
    except Exception as err:
        return 'unparsed', str(err), 0
    syms = [sp.Symbol(n) for n in names]
    grads = [sp.diff(ex, s) for s in syms]
    gc = flint.arb(rec['g_c'])
    grad = [flint.arb(x) for x in lst(rec['grad'])]
    cen = [flint.arb(x) for x in lst(rec['centre'])]
    sh, fa = flint.arb(rec['shift']), flint.arb(rec['factor'])
    tlo, thi = sh - fa, sh + fa                     # exact balls of the exported floats
    hinge = ex.has(sp.Min) or ex.has(sp.Max)
    if hinge:
        def to_abs(e):
            if isinstance(e, (sp.Min, sp.Max)):
                a = [to_abs(x) for x in e.args]
                v = a[0]
                for b in a[1:]:
                    sgn = 1 if isinstance(e, sp.Max) else -1
                    v = (v + b + sgn * sp.Abs(v - b)) / 2
                return v
            return e.func(*[to_abs(x) for x in e.args]) if e.args else e
        R = lambda x: sp.Rational(x)                 # exact value of the exported float
        err_sym = to_abs(ex) - R(rec['g_c'])
        for s_, g, c in zip(syms, lst(rec['grad']), lst(rec['centre'])):
            err_sym = err_sym - R(g) * (s_ - R(c))
        err_sym = sp.expand(err_sym)
        try:
            return check_rational(rec, hull_star, budget, err_sym, names)
        except NotRational:
            pass                                      # a function outside + - * abs min max: Arb below

    def err_nat(box):
        env = {n: b for n, b in zip(names, box)}
        if hinge:
            return ev(err_sym, env)
        v = ev(ex, env) - gc
        for g, b, c in zip(grad, box, cen):
            v = v - g * (b - c)
        return v

    def err_mv(box):
        mid = [flint.arb(b.mid()) for b in box]   # any point of the box serves
        v = err_nat(mid)
        env = {n: b for n, b in zip(names, box)}
        for dg, g, b, m in zip(grads, grad, box, mid):
            v = v + (ev(dg, env) - g) * (b - m)
        return v

    def inside(v):
        return v.lower() >= tlo.upper() and v.upper() <= thi.lower()

    # a box is a list of exact endpoint pairs (Arb points); the ball over a box
    # is used only for enclosures, never for the point test or the split
    stack = [[(flint.arb(lo), flint.arb(hi)) for lo, hi in hull_star]]
    n = 0
    while stack:
        ends = stack.pop()
        box = [lo.union(hi) for lo, hi in ends]
        n += 1
        if n > budget:
            return 'unverified', 'budget %d spent' % budget, n
        try:
            if inside(err_nat(box)):
                continue
            if not hinge:
                try:
                    if inside(err_mv(box)):
                        continue
                except (ValueError, ZeroDivisionError):
                    pass
        except (ValueError, ZeroDivisionError) as err:
            return 'unparsed', str(err), n
        mid = [(lo + hi) / 2 for lo, hi in ends]          # exact at 128 bits
        pv = err_nat(mid)
        if pv.lower() > thi.upper() or pv.upper() < tlo.lower():
            return 'violated', 'at %s err %s target [%s, %s]' % (
                [float(m.mid()) for m in mid], pv.mid(), float(tlo.mid()), float(thi.mid())), n
        j = max(range(len(ends)), key=lambda k: float((ends[k][1] - ends[k][0]).mid()))
        lo, hi = ends[j]
        m = mid[j]
        left, right = list(ends), list(ends)
        left[j] = (lo, m)
        right[j] = (m, hi)
        stack += [left, right]
    return 'verified', '', n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tag')
    ap.add_argument('--cert', default=None)
    ap.add_argument('--budget', type=int, default=20000)
    a = ap.parse_args()
    cert = {}
    if a.cert:
        for r in csv.DictReader(nocomment(open(a.cert, encoding='utf-8'))):
            if r['max_upper'] and r['min_lower']:
                cert[(r['label'], r['element'])] = (float(r['min_lower']), float(r['max_upper']))
    recs = [json.loads(l) for l in nocomment(open(os.path.join(OUT, a.tag + '_nl.jsonl'), encoding='utf-8'))]
    out = []
    for rec in recs:
        hull = rec['hull'] if isinstance(rec['hull'][0], list) else [rec['hull']]
        star = []
        for inp, (lo, hi) in zip(lst(rec['inputs']), hull):
            c = cert.get((rec['label'], inp))
            star.append((min(lo, c[0]), max(hi, c[1])) if c else (lo, hi))
        v, det, nbox = check(rec, star, a.budget)
        out.append((rec['label'], rec['element'], rec['key'], v, nbox, det))
        print('%-10s %-40s %-18s %6d %s' % (v, rec['label'][:40], rec['element'][:18], nbox, det))
    with open(os.path.join(OUT, a.tag + '_flint.csv'), 'w', newline='', encoding='utf-8') as f:
        f.write(stamp_line([os.path.join(OUT, a.tag + '_nl.jsonl')], 'eval_fix/phase2/flint_remainder.py'))
        w = csv.writer(f)
        w.writerow(['label', 'element', 'key', 'verdict', 'boxes', 'detail'])
        w.writerows(out)
    from collections import Counter
    print(Counter(r[3] for r in out))


if __name__ == '__main__':
    main()
