"""Plain interval arithmetic on the same relations: the natural extension of each relation, evaluated once per
relation in dependency order, every intermediate element replaced by its own interval. A root that reaches an
element along several paths therefore enters each occurrence independently (the dependency problem); nothing
is reused or simplified across relations. Directed-rounding intervals (mpmath.iv, 30 digits); roots are the
overlay's decimal bounds; fixed quantities are the frozen exact constants of the folded relations."""
import sympy as sp
from fractions import Fraction
from mpmath import iv
from outer_bound import NS, _fn
from bracket import _W

iv.dps = 30


def naive_intervals(F):
    """-> dict key -> (lower, upper) for every uncertain element (roots included), or None on a domain problem"""
    s = F.a.s
    out = {}
    for r in F.roots:
        row = s.iv[r]
        out[r] = iv.mpf([iv.mpf(str(row['lower'])).a, iv.mpf(str(row['upper'])).b])
    order, seen = [], set()

    def visit(k):
        if k in seen: return
        seen.add(k)
        f = F.fdefs.get(k)
        if f is not None:
            for a in f['uargs']: visit(a)
        order.append(k)
    for k in list(F.fdefs): visit(k)
    bad = set()
    for k in order:
        f = F.fdefs.get(k)
        if f is None: continue
        xs = [sp.Symbol(a.replace('.', '__')) for a in f['uargs']]
        fn = _fn(f['sym'], xs)
        try:
            v = _W(fn(*[out[a] for a in f['uargs']]))
            if not (abs(float(v.a)) < float('inf') and abs(float(v.b)) < float('inf')): raise ValueError('non-finite')
            out[k] = v
        except Exception:
            bad.add(k)
            out[k] = None
        if any(out.get(a) is None for a in f['uargs']): out[k] = None; bad.add(k)
    return {k: (None if v is None else (float(v.a), float(v.b))) for k, v in out.items()}
