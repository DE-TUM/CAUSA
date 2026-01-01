"""Soundness reference for an element f(roots): a bracket [inner, outer] on the exact half-width.

Model function: the exact expression in the roots (`F.ufull`) with fixed constants as given
(double-precision derived values taken as exact rationals). Root box: the overlay's decimal bounds.

INNER (guaranteed under-approximation of the true range):
  candidate points are found by corner enumeration, a coarse grid, bounded local optimisation and
  20 000 random points, all evaluated in floating point only to *choose* a few points. Each chosen
  point is clipped strictly inside the exact box (one ulp inward of the decimal bounds) and then
  evaluated with directed-rounding interval arithmetic (mpmath.iv, 30 digits) as a point. If
  f(p) in [a, b] is guaranteed and p is in the box, then sup f >= a and inf f <= b, so
      inner_upper = max_p a(p)  <=  sup f     and     inner_lower = min_p b(p)  >=  inf f.
  Hence inner range subset of true range regardless of how the points were found.

OUTER (guaranteed over-approximation): branch and bound on the box (initial box widened one ulp
  outward of the decimal bounds) with two interval enclosures per sub-box intersected: the natural
  interval extension and the mean-value form f(c) + sum_i D_i(X)(X_i - c_i), D_i symbolic partials
  (the first-order Taylor form with its remainder absorbed by evaluating the derivative over the
  whole sub-box). Every leaf's enclosure contains f over the leaf, leaves cover the box, so
      outer_upper = max over leaves of enclosure upper  >=  sup f   (and symmetrically for the lower).
  Termination uses only interval information (the best rigorous point-evaluation lower bound found
  from leaf centres), not the inner range, so the outer bound is independent of the inner one.

  true half-width (deviation from the nominal value c = f(nominal), itself enclosed by interval
  arithmetic) satisfies  inner_hw <= true_hw <= outer_hw  with
      inner_hw = max(inner_upper - c_hi, c_lo - inner_lower),  outer_hw = max(outer_upper - c_lo, c_hi - outer_lower).
"""
import heapq, itertools, math, time
from fractions import Fraction
import numpy as np
import sympy as sp
from mpmath import iv
from scipy.optimize import minimize
from outer_bound import NS, _fn

iv.dps = 30


def _W(v):
    return v if hasattr(v, 'a') else iv.mpf(v)


def _down(x): return float(np.nextafter(x, -np.inf))
def _up(x): return float(np.nextafter(x, np.inf))


def box_of(F, roots):
    """exact decimal bounds -> (outer_lo, outer_hi, inner_lo, inner_hi, nominal_exact) as float lists"""
    s = F.a.s
    olo, ohi, ilo, ihi, nom = [], [], [], [], []
    for r in roots:
        row = s.iv[r]
        if 'lower' in row and row['lower'] not in ('', None):
            lo_f, hi_f = Fraction(str(row['lower'])), Fraction(str(row['upper']))
        else:
            raise ValueError('no decimal bounds for ' + r)
        lo_d, hi_d = float(lo_f), float(hi_f)
        olo.append(_down(lo_d)); ohi.append(_up(hi_d)); ilo.append(_up(lo_d)); ihi.append(_down(hi_d))
        nom.append(Fraction(str(row['value'])))
    return olo, ohi, ilo, ihi, nom


def model(F, key, roots):
    e = F.ufull(key)
    xs = [sp.Symbol(r.replace('.', '__')) for r in roots]
    return xs, e, _fn(e, xs), [_fn(sp.diff(e, x), xs) for x in xs], sp.lambdify(xs, e, 'numpy')


def nominal_enclosure(F, xs, e, nom):
    """f(nominal) with the nominal roots as exact rationals: interval division keeps it rigorous"""
    fn = _fn(e, xs)
    pts = [iv.mpf(n.numerator) / iv.mpf(n.denominator) for n in nom]
    v = _W(fn(*pts))
    return float(v.a), float(v.b)


def inner_outer(F, key, roots, tol_rel=1e-8, max_boxes=60000, time_limit=90.0, n_random=20000, seed=0):
    xs, e, fn, dfns, fnp = model(F, key, roots)
    olo, ohi, ilo, ihi, nom = box_of(F, roots)
    c_lo, c_hi = nominal_enclosure(F, xs, e, nom)
    k = len(roots)
    # ---------------- inner: choose points (float), certify with interval point evaluation
    rng = np.random.default_rng(seed)
    cand = []
    corners = list(itertools.product(*[(ilo[i], ihi[i]) for i in range(k)]))
    cand += [list(c) for c in corners]
    cand.append([0.5 * (ilo[i] + ihi[i]) for i in range(k)])
    if k <= 6:
        grid = itertools.product(*[np.linspace(ilo[i], ihi[i], 5) for i in range(k)])
        cand += [list(g) for g in grid]
    R = rng.uniform(ilo, ihi, size=(n_random, k))
    cand += [list(x) for x in R]
    vals = []
    for p in cand:
        try:
            v = float(fnp(*p))
        except Exception:
            v = float('nan')
        vals.append(v)
    vals = np.array(vals, float)
    fin = bool(np.all(np.isfinite(vals)))
    bnds = list(zip(ilo, ihi))
    order = np.argsort(np.where(np.isfinite(vals), vals, np.nan))
    ok = [i for i in order if np.isfinite(vals[i])]
    starts_hi = [cand[i] for i in ok[-8:]]
    starts_lo = [cand[i] for i in ok[:8]]
    chosen = [cand[i] for i in ok[-3:] + ok[:3]]
    for sign, starts in ((1, starts_hi), (-1, starts_lo)):
        for x0 in starts:
            try:
                res = minimize(lambda x: sign * float(fnp(*x)), x0, bounds=bnds, method='L-BFGS-B')
                chosen.append([min(max(res.x[i], ilo[i]), ihi[i]) for i in range(k)])
            except Exception:
                pass
    up_cert, lo_cert = -math.inf, math.inf
    for p in chosen:
        p = [min(max(p[i], ilo[i]), ihi[i]) for i in range(k)]          # strictly inside the exact box
        try:
            v = _W(fn(*[iv.mpf(x) for x in p]))
        except Exception:
            continue
        up_cert = max(up_cert, float(v.a)); lo_cert = min(lo_cert, float(v.b))
    inner_hw = max(up_cert - c_hi, c_lo - lo_cert)
    # ---------------- outer: interval branch and bound, independent of the inner range
    out = {}
    tol = tol_rel * max(abs(c_lo), abs(c_hi), 1e-300)
    hws = [ohi[i] - olo[i] for i in range(k)]

    def enclose(lo, hi):
        box = [iv.mpf([lo[i], hi[i]]) for i in range(k)]
        cs = [0.5 * (lo[i] + hi[i]) for i in range(k)]
        nat = _W(fn(*box))
        fc = _W(fn(*[iv.mpf(c) for c in cs]))
        mv = fc
        for d, X, c in zip(dfns, box, cs):
            mv = mv + _W(d(*box)) * (X - iv.mpf(c))
        a = max(nat.a, mv.a); b = min(nat.b, mv.b)
        if a > b: a, b = nat.a, nat.b
        return float(a), float(b), float(fc.a), float(fc.b)

    for side, sg in (('upper', 1), ('lower', -1)):
        t0 = time.time()
        a, b, fa, fb = enclose(olo, ohi)
        best = fa if sg == 1 else -fb          # rigorous point-evaluation bound on sup (resp. -inf), from centres
        key_ = (lambda ea, eb: -eb) if sg == 1 else (lambda ea, eb: ea)
        heap = [(key_(a, b), 0, olo, ohi, a, b)]
        n, cnt, bad = 1, 0, False
        while heap:
            top = heap[0][5] if sg == 1 else -heap[0][4]
            if top - best <= tol or n >= max_boxes or time.time() - t0 > time_limit:
                break
            _, _, lo, hi, ea, eb = heapq.heappop(heap)
            j = max(range(k), key=lambda i: (hi[i] - lo[i]) / hws[i] if hws[i] > 0 else 0)
            m = 0.5 * (lo[j] + hi[j])
            for (l2, h2) in ((lo[j], m), (m, hi[j])):
                lo_n, hi_n = list(lo), list(hi); lo_n[j], hi_n[j] = l2, h2
                try:
                    ea2, eb2, fa2, fb2 = enclose(lo_n, hi_n)
                except Exception:
                    bad = True; ea2, eb2, fa2, fb2 = -math.inf, math.inf, -math.inf, math.inf
                if not (math.isfinite(ea2) and math.isfinite(eb2)):
                    bad = True; ea2, eb2 = -math.inf, math.inf
                best = max(best, fa2 if sg == 1 else -fb2)
                cnt += 1
                heapq.heappush(heap, (key_(ea2, eb2), cnt, lo_n, hi_n, ea2, eb2))
                n += 1
        bound = heap[0][5] if sg == 1 else heap[0][4]
        out[side] = bound; out[side + '_boxes'] = n
        out[side + '_converged'] = (heap[0][5] - best <= tol if sg == 1 else -heap[0][4] - best <= tol) and not bad
        out[side + '_domain_problem'] = bad
    outer_hw = max(out['upper'] - c_lo, c_hi - out['lower'])
    return dict(nominal_lo=c_lo, nominal_hi=c_hi, inner_lower=lo_cert, inner_upper=up_cert, inner_hw=inner_hw,
                outer_lower=out['lower'], outer_upper=out['upper'], outer_hw=outer_hw,
                outer_boxes=out['upper_boxes'] + out['lower_boxes'],
                outer_converged=out['upper_converged'] and out['lower_converged'],
                outer_domain_problem=out['upper_domain_problem'] or out['lower_domain_problem'],
                sampling_all_finite=fin, n_points=len(cand), n_certified=len(chosen))
