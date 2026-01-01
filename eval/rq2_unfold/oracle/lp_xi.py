"""LP over the source factors xi only, scaled (eval_fix/lp_scaling/PREREG.md §1).

    max / min  w.v + off   s.t.  A v = b,  |v_j| <= 1 for j not free,  v_j free otherwise

1. SUBSTITUTE. The free (unbounded) variables are eliminated exactly, in
   rational arithmetic, by Gauss-Jordan with a FIXED pivot order: free columns
   in ascending index; for each, the first unused row (ascending index) with a
   non-zero entry in that column. Every row not used as a pivot keeps no free
   entry and stays as a constraint row over xi -- so a second equation of an
   unknown is a constraint, never dropped.
2. SCALE. The objective and every remaining row (with its rhs) are divided by
   their own largest absolute entry, exactly, then converted to float. A row
   that is identically 0 is dropped if its rhs is 0, and makes the system empty
   otherwise. The optimum is multiplied back by the objective's factor.

`to_xi` returns the exact xi-space instance, which tools/lp_certificate.py
certifies against the same data.
"""
from fractions import Fraction as Fr
from scipy.optimize import linprog


def is_zero(r, m):
    """Amendment A1 (PREREG.md): the right-hand side r of a row whose
    coefficients cancelled exactly counts as 0 iff it passes the §3 comparison
    rule against 0 at the magnitude m of the terms that cancelled:
        |r| <= 1e-9 * max(1, m)   and   |r| <= 1e-6 * m + 1e-15."""
    return abs(r) <= 1e-9 * max(1.0, m) and abs(r) <= 1e-6 * m + 1e-15


def to_xi(w, off, A, b, n, free_cols=None):
    """Exact xi-space instance: (g, const, Axi, bxi, box_cols, status).
    g, const: objective over the box columns; Axi, bxi: remaining rows.
    box_cols: the non-free column indices, in order. status 'ok' or
    'unbounded' (a free variable the objective depends on is not determined)."""
    free = sorted(set(free_cols or []))
    N = len(w)
    R = [[Fr(x) for x in row] + [Fr(bi)] for row, bi in zip(A or [], b or [])]
    # M[i]: magnitude of the terms that row i is built from (its original
    # entries and rhs, and |f| * M of every pivot row combined into it). A row
    # whose coefficients cancel is judged against THIS magnitude (amendment A1).
    M = [max((abs(x) for x in row), default=Fr(0)) for row in R]
    obj = [Fr(x) for x in w] + [Fr(0)]            # objective row, last entry = constant
    used = set()
    for fc in free:
        piv = next((i for i in range(len(R)) if i not in used and R[i][fc] != 0), None)
        if piv is None:
            if obj[fc] != 0:
                return None, None, None, None, None, 'unbounded'
            continue
        used.add(piv)
        p = R[piv]
        inv = 1 / p[fc]
        p = [x * inv for x in p]
        R[piv] = p
        M[piv] = M[piv] * abs(inv)
        for i in range(len(R)):
            if i != piv and R[i][fc] != 0:
                f = R[i][fc]
                R[i] = [a - f * c for a, c in zip(R[i], p)]
                M[i] = max(M[i], abs(f) * M[piv])
        if obj[fc] != 0:
            f = obj[fc]
            # w.v with v_fc = p_rhs - sum_{j != fc} p_j v_j :  obj - f*p, constant += f*p_rhs
            obj = [a - f * c for a, c in zip(obj[:-1], p[:-1])] + [obj[-1] + f * p[-1]]
    box = [j for j in range(N) if j not in free]
    g = [obj[j] for j in box]
    const = obj[-1] + Fr(off)
    Axi, bxi = [], []
    for i, row in enumerate(R):
        if i in used:
            continue
        assert all(row[j] == 0 for j in free), 'free entry left in a constraint row'
        coeffs = [row[j] for j in box]
        if all(x == 0 for x in coeffs) and row[-1] != 0 and is_zero(float(row[-1]), float(M[i])):
            continue    # amendment A1: rhs is rounding of the data, not a contradiction
        Axi.append(coeffs)
        bxi.append(row[-1])
    return g, const, Axi, bxi, box, 'ok'


def scale_rows(g, Axi, bxi):
    """Exact per-row scaling; returns (g_s, s, A_s, b_s, r, status)."""
    s = max((abs(x) for x in g), default=Fr(0))
    g_s = [x / s for x in g] if s != 0 else list(g)
    A_s, b_s, r = [], [], []
    for row, bi in zip(Axi, bxi):
        m = max((abs(x) for x in row), default=Fr(0))
        if m == 0:
            if bi != 0:
                return None, None, None, None, None, 'empty'
            continue
        A_s.append([x / m for x in row]); b_s.append(bi / m); r.append(m)
    return g_s, s, A_s, b_s, r, 'ok'


def solve_scaled(g_s, A_s, b_s, nb, sense):
    """One scaled LP in float; returns the scipy result."""
    c = [float(x) * (-1 if sense == 'max' else 1) for x in g_s]
    kw = dict(bounds=[(-1.0, 1.0)] * nb, method='highs')
    if A_s:
        kw.update(A_eq=[[float(x) for x in row] for row in A_s], b_eq=[float(x) for x in b_s])
    return linprog(c, **kw)


def lp_range_xi(w, off, A, b, n, free_cols=None):
    """Drop-in for oracle_cz.lp_range: (lo, hi, status)."""
    g, const, Axi, bxi, box, st = to_xi(w, off, A, b, n, free_cols)
    if st != 'ok':
        return None, None, 'solver_failure'
    g_s, s, A_s, b_s, r, st = scale_rows(g, Axi, bxi)
    if st == 'empty':
        return None, None, 'empty'
    if s == 0:
        # constant objective: still decide feasibility
        res = solve_scaled([Fr(0)] * len(box), A_s, b_s, len(box), 'min')
        if res.status == 2:
            return None, None, 'empty'
        if not res.success:
            return None, None, 'solver_failure'
        return float(const), float(const), 'ok'
    r1 = solve_scaled(g_s, A_s, b_s, len(box), 'min')
    r2 = solve_scaled(g_s, A_s, b_s, len(box), 'max')
    if r1.status == 2 or r2.status == 2:
        return None, None, 'empty'
    if not (r1.success and r2.success):
        return None, None, 'solver_failure'
    lo = r1.fun * float(s) + float(const)
    hi = -r2.fun * float(s) + float(const)
    return lo, hi, 'ok'
