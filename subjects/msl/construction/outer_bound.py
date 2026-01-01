"""Rigorous outer bound of an element's range over the box of its interval roots.

Interval arithmetic (mpmath.iv, 30 digits, outward rounding) on the exact expression in the
roots, with two enclosures per box, intersected: the natural interval extension and the
mean-value form f(c) + sum_i D_i(X) (X_i - c_i), D_i = symbolic partials. Branch and bound with
bisection of the widest (relative) coordinate until the bound converges or a budget is hit.

Rigour is relative to the folded expression with its fixed constants as given (double-precision
derived values converted exactly to rationals); root bounds are the overlay's decimal strings.
"""
import heapq, math, time
import sympy as sp
from mpmath import iv, mp
iv.dps = 30

NS = {'mpf': iv.mpf, 'sqrt': iv.sqrt, 'sin': iv.sin, 'cos': iv.cos, 'tan': iv.tan, 'exp': iv.exp,
      'log': iv.log, 'atan': (lambda x: iv.atan2(x, iv.mpf(1))), 'pi': iv.pi, 'Abs': abs, 'mpi': iv.mpf}


def _fn(expr, xs):
    return sp.lambdify(xs, expr, modules=[NS, 'mpmath'])


def _ends(x):
    return float(x.a), float(x.b)


def _enclose(fn, dfns, box, cs):
    """rigorous enclosure [a, b] of f over `box` (list of iv intervals)"""
    W = lambda v: v if hasattr(v, 'a') else iv.mpf(v)      # constants come back as plain numbers
    nat = W(fn(*box))
    fc = W(fn(*[iv.mpf(c) for c in cs]))
    mv = fc
    for d, X, c in zip(dfns, box, cs):
        mv = mv + W(d(*box)) * (X - iv.mpf(c))
    a = max(nat.a, mv.a); b = min(nat.b, mv.b)
    if a > b:                        # cannot happen for a correct enclosure; fall back to the natural one
        a, b = nat.a, nat.b
    return a, b


def outer_bracket(F, key, roots, inner_lo, inner_hi, tol_rel=1e-8, max_boxes=60000, time_limit=90.0):
    e = F.ufull(key)
    xs = [sp.Symbol(sp.sstr(r).replace('.', '__')) for r in roots]
    xs = [sp.Symbol(r.replace('.', '__')) for r in roots]
    fn = _fn(e, xs)
    dfns = [_fn(sp.diff(e, x), xs) for x in xs]
    fl = sp.lambdify(xs, e, 'math')
    lo0 = [float(F.exact(r)) - F.hw(r) for r in roots]
    hi0 = [float(F.exact(r)) + F.hw(r) for r in roots]
    hws = [F.hw(r) for r in roots]
    c_nom = float(fl(*[float(F.exact(r)) for r in roots]))
    tol = tol_rel * max(abs(c_nom), 1e-300)
    out = {}
    for side, sgn in (('upper', 1), ('lower', -1)):
        t0 = time.time()
        box0 = [iv.mpf([l, h]) for l, h in zip(lo0, hi0)]
        cs0 = [0.5 * (l + h) for l, h in zip(lo0, hi0)]
        a, b = _enclose(fn, dfns, box0, cs0)
        best = inner_hi if sgn == 1 else -inner_lo      # value known to be attained (sign-adjusted)
        key_ = (lambda a_, b_: -(b_)) if sgn == 1 else (lambda a_, b_: a_)
        heap = [(key_(a, b), 0, box0, (lo0, hi0), (a, b))]
        n, cnt, bad = 1, 0, False
        while heap:
            _, _, box, (lo, hi), (ea, eb) = heap[0]
            top = eb if sgn == 1 else -ea
            if top - best <= tol or n >= max_boxes or time.time() - t0 > time_limit:
                break
            heapq.heappop(heap)
            # split widest coordinate relative to root half-width
            j = max(range(len(lo)), key=lambda i: (hi[i] - lo[i]) / hws[i] if hws[i] > 0 else 0)
            m = 0.5 * (lo[j] + hi[j])
            for (l2, h2) in ((lo[j], m), (m, hi[j])):
                lo_n, hi_n = list(lo), list(hi); lo_n[j], hi_n[j] = l2, h2
                bx = [iv.mpf([l, h]) for l, h in zip(lo_n, hi_n)]
                cs = [0.5 * (l + h) for l, h in zip(lo_n, hi_n)]
                try:
                    ea2, eb2 = _enclose(fn, dfns, bx, cs)
                except Exception:
                    bad = True; ea2, eb2 = -math.inf, math.inf
                if not (math.isfinite(float(ea2)) and math.isfinite(float(eb2))): bad = True; ea2, eb2 = -math.inf, math.inf
                v = float(fl(*cs)) if not bad else float('nan')
                if v == v: best = max(best, sgn * v)
                cnt += 1
                heapq.heappush(heap, (key_(float(ea2), float(eb2)), cnt, bx, (lo_n, hi_n), (float(ea2), float(eb2))))
                n += 1
        _, _, _, _, (ea, eb) = heap[0]
        bound = eb if sgn == 1 else ea
        # heap[0] is the leaf with the largest upper (or smallest lower) endpoint; it bounds every leaf
        out[side] = float(bound); out[side + '_boxes'] = n; out[side + '_timeout'] = (time.time() - t0 > time_limit) or n >= max_boxes
        out[side + '_domain_problem'] = bad
    ohw = max(out['upper'] - c_nom, c_nom - out['lower'])
    out.update(nominal=c_nom, outer_halfwidth=ohw, tol=tol)
    return out
