"""Amendment A9, Stage 1 (docs/amendments/A9.md): point replay of the module's re-propagation for the
operations of the inventory (items 1-8): CORA's order-1 Taylor models with 'bnb' bounding, the
reciprocal priv_inverse (with its global-bounds fallback), CORA's interval class, taylorRemainder's
post-processing (tau M padding, shift, factor) and compute.m's affine forms, cancellation and
closed-form D. It re-executes CORA's own algorithm in the same order, in round-to-nearest as CORA
does (directed rounding would change CORA's data-dependent branch and stop decisions); min/max
relations, constraint rows and several equations per element are not covered (NotCovered).

Tape: eval_fix/a9/a9_tape.m exports the scenario structure at k = 1.
replay(tape, k) -> dict(value (the rule's quantity: hw(D_e) for 'mag', hi(D_e) for 'limit_hi'),
D, fallback_count (priv_inverse global-bounds fallback firings)).
"""
import ast
import re
import math

INF = math.inf


class NotCovered(Exception):
    pass


# ----------------------------------------------------------------------------- CORA interval
class CI:
    __slots__ = ('inf', 'sup')

    def __init__(self, inf, sup=None):
        self.inf = float(inf); self.sup = float(inf if sup is None else sup)

    def __repr__(self):
        return 'CI[%r, %r]' % (self.inf, self.sup)


def ci_plus(a, b):                                        # plus.m (interval + interval / numeric)
    if isinstance(a, CI) and isinstance(b, CI):
        return CI(a.inf + b.inf, a.sup + b.sup)
    if isinstance(a, CI):
        return CI(a.inf + b, a.sup + b)
    return CI(b.inf + a, b.sup + a)


def ci_minus(a, b):                                       # minus.m
    if isinstance(a, CI):
        if isinstance(b, CI):
            return CI(a.inf - b.sup, a.sup - b.inf)
        return CI(a.inf - b, a.sup - b)
    return CI(a - b.sup, a - b.inf)


def ci_uminus(a):
    return CI(-a.sup, -a.inf)


def _nz(x):
    return 0.0 if math.isnan(x) else x


def ci_mtimes_scalar(a, b):                               # mtimes.m aux_mtimes_scalar
    if not isinstance(a, CI):
        if a == 0:
            return CI(0.0)
        p = [a * b.inf, a * b.sup]
    elif not isinstance(b, CI):
        if b == 0:
            return CI(0.0)
        p = [a.inf * b, a.sup * b]
    else:
        p = [a.inf * b.inf, a.inf * b.sup, a.sup * b.inf, a.sup * b.sup]
    return CI(min(p), max(p))


def ci_times(a, b):                                       # times.m (scalars: via mtimes)
    if not isinstance(a, CI) or not isinstance(b, CI):
        return ci_mtimes_scalar(a, b)
    r1, r2, r3, r4 = (_nz(a.inf * b.inf), _nz(a.inf * b.sup), _nz(a.sup * b.inf), _nz(a.sup * b.sup))
    return CI(min(r1, min(r2, min(r3, r4))), max(r1, max(r2, max(r3, r4))))


def ci_matrix_scalar(a, c):                               # mtimes.m aux_mtimes_matrix_scalar (column x scalar)
    if c < 0:
        return CI(c * a.sup, c * a.inf)
    if c > 0:
        return CI(c * a.inf, c * a.sup)
    return CI(0.0)


def ci_rdiv_num(n, d):                                    # rdivide.m numeric ./ interval
    lo = min(n / d.sup if d.sup != 0 else math.copysign(INF, n), n / d.inf if d.inf != 0 else math.copysign(INF, n))
    hi = max(n / d.sup if d.sup != 0 else math.copysign(INF, n), n / d.inf if d.inf != 0 else math.copysign(INF, n))
    if d.inf == 0 and d.sup == 0:
        raise NotCovered('division by [0, 0]')
    if d.sup == 0:
        lo, hi = -INF, n / d.inf
    if d.inf < 0 and d.sup > 0:
        lo, hi = -INF, INF
    return CI(lo, hi)


def ci_rdiv(a, b):                                        # rdivide.m
    if isinstance(a, CI) and not isinstance(b, CI):
        x, y = a.inf / b, a.sup / b
        if b == 0:
            return CI(-INF, INF)
        return CI(min(x, y), max(x, y))
    if not isinstance(a, CI):
        return ci_rdiv_num(a, b)
    return ci_times(a, ci_rdiv_num(1.0, b))


def ci_power_int(a, e):                                   # power.m, scalar integer exponent >= 0
    t1, t2 = a.inf ** e, a.sup ** e
    r = CI(min(t1, t2), max(t1, t2))
    if e % 2 == 0 and e != 0 and a.inf < 0 and a.sup > 0:
        r.inf = 0.0
    return r


def ci_center(a):
    return 0.5 * (a.inf + a.sup)


def ci_rad(a):
    return 0.5 * (a.sup - a.inf)


# ----------------------------------------------------------------------------- CORA taylm (order 1)
class TM:
    __slots__ = ('c', 'm', 'names', 'rem', 'max_order', 'eps', 'tol')

    def __init__(self, c, m, names, rem, max_order=1, eps=1e-3, tol=5e-324):
        self.c, self.m, self.names, self.rem = list(c), [tuple(r) for r in m], list(names), rem
        self.max_order, self.eps, self.tol = max_order, eps, tol

    def copy(self):
        return TM(self.c, self.m, self.names, CI(self.rem.inf, self.rem.sup), self.max_order, self.eps, self.tol)


REALMIN = 2.2250738585072014e-308


def tm_var(lo, hi, name):                                 # taylm(interval(lo,hi),1,name,'bnb',1e-3,realmin)
    I = CI(lo, hi)
    return TM([ci_center(I), ci_rad(I)], [(0, 0), (1, 1)], [name], CI(0.0), 1, 1e-3, REALMIN)


def rescale_dim(t1, t2):                                  # priv_rescale_dim.m
    n1, n2 = t1.names, t2.names
    k, united, ud = [], [], len(n1)
    for nm in n2:
        if nm in n1:
            k.append(n1.index(nm))
        else:
            united.append(nm); k.append(ud); ud += 1
    names = n1 + united                                   # flipud of a row cell keeps its order
    def remap(t, cols):
        out = []
        for r in t.m:
            ex = [0] * ud
            for i, v in enumerate(r[1:]):
                ex[cols[i]] += v
            out.append(tuple([sum(ex)] + ex))
        return out
    a, b = t1.copy(), t2.copy()
    a.m = remap(t1, list(range(len(n1)))); a.names = list(names)
    b.m = remap(t2, k); b.names = list(names)
    return a, b


def merge(res, a, b):                                     # priv_mergeProperties.m
    res.max_order = max(a.max_order, b.max_order); res.eps = min(a.eps, b.eps); res.tol = min(a.tol, b.tol)


def compress(t):                                          # priv_compress.m -> (res, rest)
    order = sorted(range(len(t.m)), key=lambda i: t.m[i])     # sortrows (stable)
    e = [t.m[i] for i in order]; c = [t.c[i] for i in order]
    c2, e2 = [], []                                       # aux_addCoefficients
    for ci_, ei in zip(c, e):
        if e2 and e2[-1] == ei:
            c2[-1] = c2[-1] + ci_
        else:
            c2.append(ci_); e2.append(ei)
    keep_c, keep_e, rc, re_ = [], [], [], []              # aux_removeCoefficients
    for ci_, ei in zip(c2, e2):
        if (t.tol < abs(ci_) or ei[0] == 0) and ei[0] <= t.max_order:
            keep_c.append(ci_); keep_e.append(ei)
        else:
            rc.append(ci_); re_.append(ei)
    if not rc:
        rest = CI(0.0)
    else:
        r = TM(rc, re_, t.names, CI(0.0), t.max_order, t.eps, t.tol)
        rest = opt_bnb(r)
    names = list(t.names)                                 # aux_removeZeroVar
    if keep_e:
        width = len(keep_e[0])
        ind = [any(row[j] != 0 for row in keep_e) for j in range(width)]
        if not all(ind):
            names = [n for n, f in zip(t.names, ind[1:]) if f]
            keep_e = [tuple(v for v, f in zip(row, ind) if f) for row in keep_e]
            if not names:                                 # CORA: a dummy variable, e = [0, 0]
                names = ['dummy']; keep_e = [(0, 0)]
    res = TM(keep_c, keep_e, names, t.rem, t.max_order, t.eps, t.tol)
    return res, rest


def _row_int(dom_row, ex):                                # prod(dom.^exp, 2) for one row
    vals = [ci_power_int(dom_row[v], ex[v]) for v in range(len(ex))]
    res = vals[0]
    for v in vals[1:]:
        res = ci_times(res, v)
    return res


def _poly_int(dom, t):
    out = None
    for ci_, mono in zip(t.c, t.m):
        ex = mono[1:]
        col = [ci_matrix_scalar(_row_int(row, ex), ci_) for row in dom]
        out = col if out is None else [ci_plus(o, x) for o, x in zip(out, col)]
    if out is None:
        out = [CI(0.0) for _ in dom]
    return out


def opt_bnb(t):                                           # optBnb.m
    nv = len(t.names)
    dom = [[CI(-1.0, 1.0) for _ in range(nv)]]
    ints = _poly_int(dom, t)
    int_u = CI(min(i.inf for i in ints), max(i.sup for i in ints)) if len(ints) > 1 else ints[0]
    while True:
        sups = [i.sup for i in ints]; infs = [i.inf for i in ints]
        mx = sups.index(max(sups)); mn = infs.index(min(infs))
        def halve(dom, ib, iv):
            m = ci_center(dom[ib][iv])
            lower = [CI(x.inf, x.sup) for x in dom[ib]]; upper = [CI(x.inf, x.sup) for x in dom[ib]]
            lower[iv] = CI(dom[ib][iv].inf, m); upper[iv] = CI(m, dom[ib][iv].sup)
            return dom[:ib] + [lower, upper] + dom[ib + 1:]
        def widest(row):
            r = [ci_rad(x) for x in row]
            return r.index(max(r))
        if mx == mn:
            dom = halve(dom, mx, widest(dom[mx]))
        else:
            dom = halve(dom, mx, widest(dom[mx]))
            dom = halve(dom, mn, widest(dom[mn]))         # CORA: the original index, after the insert
        prev = int_u
        ints = _poly_int(dom, t)
        int_u = CI(min(i.inf for i in ints), max(i.sup for i in ints))
        w = abs(prev.sup - prev.inf)
        if abs(prev.sup - int_u.sup) <= t.eps * w and abs(int_u.inf - prev.inf) <= t.eps * w:
            break
    return ci_plus(int_u, t.rem)


def tm_interval(t):
    return opt_bnb(t)


def add_const(t, const):                                  # plus.m aux_addConst
    r = t.copy()
    if not r.m or r.m[0][0] != 0:
        raise NotCovered('constant added to a model without constant term (CORA error path)')
    r.c[0] = r.c[0] + const
    return r


def tm_plus(a, b):
    if isinstance(a, TM) and isinstance(b, TM):
        x, y = rescale_dim(a, b)
        res = TM(x.c + y.c, x.m + y.m, x.names, x.rem)
        merge(res, x, y)
        res, rest = compress(res)
        res.rem = ci_plus(ci_plus(x.rem, y.rem), rest)
        return res
    if isinstance(a, TM):
        return add_const(a, b) if not isinstance(b, CI) else _rem_add(a, b)
    if isinstance(b, TM):
        return add_const(b, a) if not isinstance(a, CI) else _rem_add(b, a)
    return a + b


def _rem_add(t, I):
    r = t.copy(); r.rem = ci_plus(r.rem, I); return r


def tm_uminus(a):
    if isinstance(a, TM):
        r = a.copy(); r.c = [-x for x in r.c]; r.rem = ci_uminus(r.rem); return r
    return -a


def tm_minus(a, b):
    if isinstance(a, TM) and isinstance(b, TM):
        x, y = rescale_dim(a, b)
        res = TM(x.c + [-v for v in y.c], x.m + y.m, x.names, x.rem)
        merge(res, x, y)
        res, _ = compress(res)                            # CORA keeps only the first output here
        res.rem = ci_minus(x.rem, y.rem)
        return res
    if isinstance(a, TM):                                 # aux_substractConst
        r = a.copy()
        if not r.m or r.m[0][0] != 0:
            raise NotCovered('constant subtracted from a model without constant term')
        r.c[0] = r.c[0] - b
        return r
    if isinstance(b, TM):                                 # aux_substractFromConst
        r = b.copy()
        if not r.m or r.m[0][0] != 0:
            raise NotCovered('model without constant term subtracted from a constant')
        r.c = [-v for v in b.c]; r.c[0] = r.c[0] + a; r.rem = ci_uminus(b.rem)
        return r
    return a - b


def times_tt(a, b):                                       # times.m aux_s_times_tt
    x, y = rescale_dim(a, b)
    c, e = [], []
    for j in range(len(y.c)):
        for i in range(len(x.c)):
            c.append(x.c[i] * y.c[j]); e.append(tuple(p + q for p, q in zip(x.m[i], y.m[j])))
    res = TM(c, e, x.names, x.rem)
    merge(res, x, y)
    res, rest = compress(res)
    r1, r2 = x.rem, y.rem
    x0, y0 = x.copy(), y.copy(); x0.rem = CI(0.0); y0.rem = CI(0.0)
    rem2 = ci_mtimes_scalar(tm_interval(x0), r2)
    rem3 = ci_mtimes_scalar(tm_interval(y0), r1)
    rem4 = ci_mtimes_scalar(r1, r2)
    res.rem = ci_plus(ci_plus(ci_plus(rest, rem2), rem3), rem4)
    return res


def tm_times(a, b):                                       # .*
    if isinstance(a, TM) and isinstance(b, TM):
        return times_tt(a, b)
    if isinstance(a, TM):
        r = a.copy(); r.c = [v * b for v in r.c]; r.rem = ci_mtimes_scalar(r.rem, b); return r
    if isinstance(b, TM):
        r = b.copy(); r.c = [v * a for v in r.c]; r.rem = ci_mtimes_scalar(a, r.rem); return r
    return a * b


def tm_mtimes(a, b):                                      # mtimes.m, scalars: T = 0 + a .* b
    if not isinstance(a, TM) and not isinstance(b, TM):
        return a * b
    return tm_plus(0.0, tm_times(a, b))


STATS = {'fallback': 0}


def inverse(t):                                           # private/priv_inverse.m
    if not t.m:
        raise NotCovered('inverse of a remainder-only model')
    c_f = t.c[0] if t.m[0][0] == 0 else None
    if c_f is None or c_f == 0:
        raise NotCovered('inverse: no or zero constant term')
    T = tm_minus(t, c_f)
    c_f = 1.0 / c_f
    rem = tm_interval(T)
    temp = ci_plus(rem, 1.0 / c_f)
    if temp.inf <= 0 <= temp.sup:
        raise NotCovered('inverse: 0 in the range')
    T1 = c_f; Tf = c_f
    for i in range(1, t.max_order + 1):
        Tf = tm_times(tm_times(Tf, T), c_f)
        T1 = tm_plus(T1, tm_times((-1.0) ** i, Tf))
    rem = tm_interval(T)
    Tf = Tf.copy(); Tf.max_order = Tf.max_order + T.max_order
    remPow = tm_interval(tm_times(tm_times(Tf, T), c_f))
    X = ci_plus(ci_times(ci_times(CI(0.0, 1.0), rem), c_f), 1.0)
    LagRem = ci_rdiv(ci_times(ci_times((-1.0) ** (t.max_order + 1), remPow), 1.0), ci_power_int(X, t.max_order + 2))
    remReal = ci_plus(rem, 1.0 / c_f)
    tmp = ci_rdiv_num(1.0, remReal)
    if LagRem.inf < tmp.inf and LagRem.sup > tmp.sup:
        STATS['fallback'] += 1
        LagRem = _global_bounds(1.0 / c_f, t.max_order, remReal, t.eps)
    res = T1.copy() if isinstance(T1, TM) else T1
    res.rem = ci_plus(res.rem, LagRem)
    return res


def _calc_rem(x0, n, x):                                  # aux_calculateRemainder, x an interval
    rem = ci_minus(1.0 / x0, ci_rdiv_num(1.0, x))          # (1./x0 - 1./x)
    for i in range(1, n + 1):
        # 1/(1+i) * (x-x0).^i ./ x0.^(i+1) - i/(i+1) * rem
        a = ci_rdiv(ci_mtimes_scalar(1.0 / (1 + i), ci_power_int(ci_minus(x, x0), i)), x0 ** (i + 1))
        rem = ci_minus(a, ci_mtimes_scalar(i / (i + 1), rem))
    return ci_mtimes_scalar(ci_mtimes_scalar(rem, (-1.0) ** (n + 1)), n + 1)   # rem * (-1)^(n+1) * (n+1)


def _global_min(func, dom, tol):
    doms, ints = [dom], [func(dom)]
    minval, cut = INF, INF
    while doms:
        d, it = doms[0], ints[0]
        cut = min(cut, it.sup)
        if ci_rad(it) < tol:
            minval = min(minval, it.inf)
        if it.inf > cut or ci_rad(it) < tol:
            doms, ints = doms[1:], ints[1:]
        else:
            d1, d2 = CI(d.inf, ci_center(d)), CI(ci_center(d), d.sup)
            i1, i2 = func(d1), func(d2)
            if i1.inf < i2.inf:
                doms[0], ints[0] = d1, i1; doms.append(d2); ints.append(i2)
            else:
                doms[0], ints[0] = d2, i2; doms.append(d1); ints.append(i1)
    return minval


def _global_bounds(x0, n, dom, tol):
    mn = _global_min(lambda x: _calc_rem(x0, n, x), dom, tol)
    mx = _global_min(lambda x: ci_uminus(_calc_rem(x0, n, x)), dom, tol)
    return CI(mn, -mx)


def tm_rdivide(a, b):                                     # ./ and / (scalar)
    if isinstance(b, TM):
        return tm_times(a, inverse(b))
    if isinstance(a, TM):
        return tm_times(a, 1.0 / b)
    return a / b


def tm_power(base, e):                                   # mpower.m (scalar) -> power.m aux_s_power
    if not isinstance(base, TM):
        return base ** e
    if e != int(e):
        raise NotCovered('non-integer power')
    e = int(e)
    if e == 0:
        return 1.0
    if e < 0:
        return tm_power(inverse(base), -e)
    res = base
    for _ in range(e - 1):
        res = tm_times(res, base)
    return res


# ----------------------------------------------------------------------------- expression evaluation
def eval_expr(src, ws):
    # identifiers get a prefix so that names such as 'lambda' parse in Python
    src = re.sub(r'(?<![0-9.])\b([A-Za-z_]\w*)\b', r'zz_\1', src.strip())
    src = src.replace('.^', '**').replace('^', '**')     # MATLAB power binds tighter than * (as Python's **)
    ws = {'zz_' + k: v for k, v in ws.items()}
    node = ast.parse(src, mode='eval').body

    def ev(n):
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Add):
                return tm_plus(a, b)
            if isinstance(n.op, ast.Sub):
                return tm_minus(a, b)
            if isinstance(n.op, ast.Mult):
                return tm_mtimes(a, b)
            if isinstance(n.op, ast.Div):
                return tm_rdivide(a, b)
            if isinstance(n.op, ast.Pow):
                return tm_power(a, b)
            raise NotCovered('operator %s' % type(n.op).__name__)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return tm_uminus(ev(n.operand))
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.Name):
            if n.id not in ws:
                raise NotCovered('name %s' % n.id)
            return ws[n.id]
        raise NotCovered('expression node %s' % type(n).__name__)
    return ev(node)


def taylor_remainder(E, H, tau):
    """taylorRemainder.m on hull H (list of [lo, hi]); returns dict as tm."""
    m = len(E['in_safe'])
    ws = dict(E['ws'])
    rad = [0.0] * m; centre = [0.0] * m
    for j in range(m):
        lo, hi = H[j]
        centre[j] = (lo + hi) / 2; rad[j] = (hi - lo) / 2
        ws[E['in_safe'][j]] = tm_var(lo, hi, E['in_safe'][j]) if hi > lo else lo
    t = eval_expr(E['rhs_safe'], ws)
    coef = [0.0] * m
    if isinstance(t, TM):
        cons = [c for c, mo in zip(t.c, t.m) if mo[0] == 0]     # sum(c(deg == 0))
        g_c = 0.0
        for i, c in enumerate(cons):
            g_c = c if i == 0 else g_c + c
        rlo, rhi = t.rem.inf, t.rem.sup
        for c, mo in zip(t.c, t.m):
            if mo[0] >= 2:
                rlo -= abs(c); rhi += abs(c)
        for c, mo in zip(t.c, t.m):
            if mo[0] == 1:
                v = list(mo[1:]).index(1)
                j = E['in_safe'].index(t.names[v])
                coef[j] = coef[j] + c
    elif isinstance(t, float):
        g_c, rlo, rhi = t, 0.0, 0.0
    else:
        raise NotCovered('result type %s' % type(t).__name__)
    if not all(math.isfinite(x) for x in [rlo, rhi, g_c] + coef):
        raise NotCovered('remainder_unbounded')
    grad = [coef[j] / rad[j] if rad[j] > 0 else 0.0 for j in range(m)]
    sabs = 0.0
    for c in coef:
        sabs = sabs + abs(c)
    M = abs(g_c) + sabs + max(abs(rlo), abs(rhi))
    d = tau * M
    lo, hi = rlo - d, rhi + d
    shift = (lo + hi) / 2
    f = max(hi - shift, shift - lo)
    while shift + f < hi or shift - f > lo:
        f = f + math.ulp(f)
    return dict(g_c=g_c, coef=coef, grad=grad, centre=centre, rem_raw=[rlo, rhi], shift=shift, factor=f, M=M)


# ----------------------------------------------------------------------------- compute.m (subset)
EPS = 2.220446049250313e-16


def _cancel(g, Mg):
    for c in list(g):
        if g[c] != 0 and abs(g[c]) <= 8 * EPS * Mg.get(c, 0.0):
            g[c] = 0.0
    return g


def replay(tape, kv):
    """kv: {source symbol: k}; unlisted sources keep k = 1."""
    STATS['fallback'] = 0
    els = tape['elements']; eqs = tape['eqs']; tau = tape['tau']
    form, D, TMS = {}, {}, {}

    def get(i):
        if i in form:
            return form[i]
        e = els[i]
        kind = e['kind']
        if kind == 'root_fixed':
            f = dict(g={}, k=e['ctr'], Mg={}, Mk=abs(e['ctr']))
            D[i] = (e['ctr'], e['ctr'])
        elif kind == 'root_band':
            ks = kv.get(e['symbol'], 1.0)
            g = {c: v * ks for c, v in zip(e['Gcols'], e['Gval'])}
            f = dict(g=g, k=e['ctr'], Mg={c: abs(v) for c, v in g.items()}, Mk=abs(e['ctr']))
            D[i] = _closed(f)
        elif kind == 'spec_bound':
            f = get(e['passthrough']); D[i] = D[e['passthrough']]
        elif kind == 'target':
            if len(e['eqs']) != 1:
                raise NotCovered('element %s: %d equations' % (e['symbol'], len(e['eqs'])))
            E = eqs[e['eqs'][0]]
            if E['cls'] == 'affine':
                g, Mg = {}, {}; k = E['offset']; Mk = abs(E['offset'])
                for u, a in zip(E['inputs'], E['coeff']):
                    fu = get(u)
                    for c, v in fu['g'].items():
                        g[c] = g.get(c, 0.0) + a * v
                    for c, v in fu['Mg'].items():
                        Mg[c] = Mg.get(c, 0.0) + abs(a) * v
                    k = k + a * fu['k']; Mk = Mk + abs(a) * fu['Mk']
            elif E['cls'] == 'nonlinear':
                if 'min(' in E['rhs_safe'] or 'max(' in E['rhs_safe']:
                    raise NotCovered('min/max relation (item 9)')
                H = []
                for u in E['inputs']:
                    get(u); H.append(list(D[u]))
                tm = taylor_remainder(E, H, tau)
                TMS[e['eqs'][0]] = tm
                g, Mg = {}, {}
                k = tm['g_c'] + tm['shift']; Mk = abs(tm['g_c']) + abs(tm['shift'])
                for jj, u in enumerate(E['inputs']):
                    a = tm['grad'][jj]
                    if a == 0:
                        continue
                    fu = form[u]
                    for c, v in fu['g'].items():
                        g[c] = g.get(c, 0.0) + a * v
                    for c, v in fu['Mg'].items():
                        Mg[c] = Mg.get(c, 0.0) + abs(a) * v
                    k = k + a * (fu['k'] - tm['centre'][jj])
                    Mk = Mk + abs(a) * (fu['Mk'] + abs(tm['centre'][jj]))
                g[E['lamCol']] = tm['factor']; Mg[E['lamCol']] = tm['factor']
            else:
                raise NotCovered('equation class %s' % E['cls'])
            g = _cancel(g, Mg)
            f = dict(g=g, k=k, Mg=Mg, Mk=Mk)
            D[i] = _closed(f)
        else:
            raise NotCovered('element kind %s' % kind)
        form[i] = f
        return f

    t = tape['target']
    get(t)
    lo, hi = D[t]
    val = (hi - lo) / 2 if tape['kind'] == 'mag' else hi
    return dict(value=val, D=(lo, hi), fallback_count=STATS['fallback'], D_all=D, tm=TMS, g_target=dict(form[t]['g']))


def _closed(f):
    s = 0.0
    for c in sorted(f['g']):
        if f['g'][c] != 0:
            s = s + abs(f['g'][c])
    return (f['k'] - s, f['k'] + s)
