"""Unrealizability check, magnitude case (DESIGN_UNREAL.md).

Decides, for conjunctions of mag_arr(eps) atoms (and the validation atom
limit_hi), whether some k in [k_min, 1]^S satisfies them under the counterfactual
r_hat_e(k) = hw{g_e W(k) xi : xi in Xi_e}, W(k) = P_rest + sum_s k_s P_s (lambda
block unscaled). The LP in k and the duals (pre-registration 3.2) is search only;
every decision is an exact rational certificate (P-A2):
  realizable    <=> a point (k, lambda) whose dual bounds verify exactly;
  unrealizable  <=> a Farkas vector on the assembled dualized system verifies
                    exactly (checked in the generic form and the reduced pair form;
                    a disagreement is an error);
  undecided     <=> neither.
"""
import copy
from fractions import Fraction as Fr

import numpy as np
from scipy.optimize import linprog

LAMBDA_PREFIXES = ('lambda:', '@lambda')
OOS_ORDER = ('disjunctive', 'nondeg', 'ret')


class Defect(Exception):
    pass


def is_lambda(owner):
    return owner.startswith(LAMBDA_PREFIXES)


# ----------------------------------------------------------------------------- atoms
class Atom:
    """One universal constraint on element e: kind 'mag' (both sides, rhs 2 eps)
    or 'limit_hi' (upper side, rhs L_hi - c). Columns are global indices."""

    def __init__(self, rule, element, kind, rhs, g, A, b, owners, lam=None):
        self.rule, self.element, self.kind = rule, element, kind
        cols = [i for i in range(len(g)) if g[i] != 0 or any(row[i] != 0 for row in A)]
        self.cols = cols
        self.g = [g[i] for i in cols]
        rows = [([row[i] for i in cols], bi) for row, bi in zip(A, b) if any(row[i] != 0 for i in cols)]
        self.A = [r for r, _ in rows]
        self.b = [bi for _, bi in rows]
        self.owners = [owners[i] for i in cols]
        self.rhs = Fr(rhs)                               # exact (2 eps, or L_hi - c)
        self.sides = (1, -1) if kind in ('mag', 'src') else (1,)
        # src: g is the masked row; lambda_held is the element's (a_e(s) itself is held)
        self.lam = lam if lam is not None else any(is_lambda(o) and gi != 0 for o, gi in zip(self.owners, self.g))

    def sources(self):
        return sorted({o for o, gi in zip(self.owners, self.g) if gi != 0 and not is_lambda(o)})

    def w(self, k):
        """w(k) over the atom's columns, exact; k: dict source -> Fraction."""
        return [Fr(gi) * (k[o] if (gi != 0 and not is_lambda(o)) else 1) for gi, o in zip(self.g, self.owners)]


# ----------------------------------------------------------------------------- LP (search)
def build_lp(atoms, srcs, kmin, scale=None):
    """max t over x = (k, [lam, mu+, mu-] per atom-side, t). Returns the pieces."""
    S = len(srcs); sidx = {s: i for i, s in enumerate(srcs)}
    blocks, nv = [], S
    for j, a in enumerate(atoms):
        for sg in a.sides:
            m, n = len(a.A), len(a.cols)
            blocks.append((j, sg, nv, nv + m, nv + m + n))
            nv += m + 2 * n
    it = nv; nv += 1
    Aeq, beq, Aub, bub = [], [], [], []
    for (j, sg, l0, p0, q0) in blocks:
        a = atoms[j]; s_j = scale[j] if scale else 1.0
        for i in range(len(a.cols)):
            row = np.zeros(nv)
            for r in range(len(a.A)):
                row[l0 + r] = a.A[r][i]
            row[p0 + i] = 1; row[q0 + i] = -1
            gi = a.g[i] / s_j; o = a.owners[i]
            if is_lambda(o) or gi == 0:
                rhs = sg * gi
            else:
                row[sidx[o]] = -sg * gi; rhs = 0.0
            Aeq.append(row); beq.append(rhs)
    for j, a in enumerate(atoms):
        row = np.zeros(nv); s_j = scale[j] if scale else 1.0
        for (jj, sg, l0, p0, q0) in blocks:
            if jj != j:
                continue
            for r in range(len(a.A)):
                row[l0 + r] = a.b[r]
            row[p0:p0 + len(a.cols)] = 1; row[q0:q0 + len(a.cols)] = 1
        row[it] = 1
        Aub.append(row); bub.append(float(a.rhs) / s_j)
    bounds = [(kmin[s], 1.0) for s in srcs]
    for (j, sg, l0, p0, q0) in blocks:
        a = atoms[j]
        bounds += [(None, None)] * len(a.A) + [(0, None)] * (2 * len(a.cols))
    bounds.append((None, None))
    c = np.zeros(nv); c[it] = -1
    return dict(c=c, Aeq=np.array(Aeq) if Aeq else None, beq=np.array(beq) if beq else None,
                Aub=np.array(Aub), bub=np.array(bub), bounds=bounds, blocks=blocks, S=S, it=it)


def solve(lp):
    res = linprog(lp['c'], A_ub=lp['Aub'], b_ub=lp['bub'], A_eq=lp['Aeq'], b_eq=lp['beq'],
                  bounds=lp['bounds'], method='highs')
    return res


# ----------------------------------------------------------------------------- exact pieces
def dual_bound(a, sg, k, lam):
    """b.lam + |sg w(k) - A^T lam|_1, exact: a valid upper bound on max sg w(k) xi."""
    w = a.w(k)
    lam = [Fr(v) for v in lam]
    val = sum((Fr(bi) * l for bi, l in zip(a.b, lam)), Fr(0))
    for i in range(len(a.cols)):
        r = sg * w[i] - sum((Fr(a.A[r_][i]) * lam[r_] for r_ in range(len(a.A))), Fr(0))
        val += abs(r)
    return val


def inner_lambdas(a, sg, kf):
    """Duals of max sg w(k) xi over Xi at fixed float k: both signs (search)."""
    if not a.A:
        return [[]]
    w = np.array([gi * (kf[o] if (gi != 0 and not is_lambda(o)) else 1.0) for gi, o in zip(a.g, a.owners)])
    res = linprog(-sg * w, A_eq=np.array(a.A, float), b_eq=np.array(a.b, float),
                  bounds=[(-1, 1)] * len(a.cols), method='highs')
    if res.status != 0:
        return []
    y = res.eqlin.marginals
    return [list(y), list(-y)]


def rebuild(a, x):
    """Exact point of Xi_a from the float x (snap within 1e-9 of +-1, solve the rest
    in rationals), or None."""
    n = len(x)
    xi = [None] * n
    for j, v in enumerate(x):
        if abs(v - 1) <= 1e-9:
            xi[j] = Fr(1)
        elif abs(v + 1) <= 1e-9:
            xi[j] = Fr(-1)
    rest = [j for j in range(n) if xi[j] is None]
    R = []
    for row, bi in zip(a.A, a.b):
        rhs = Fr(bi) - sum((Fr(row[j]) * xi[j] for j in range(n) if xi[j] is not None), Fr(0))
        R.append([Fr(row[j]) for j in rest] + [rhs])
    piv, r = [], 0
    for cc in range(len(rest)):
        p = next((i for i in range(r, len(R)) if R[i][cc] != 0), None)
        if p is None:
            continue
        R[r], R[p] = R[p], R[r]
        inv = 1 / R[r][cc]
        R[r] = [v * inv for v in R[r]]
        for i in range(len(R)):
            if i != r and R[i][cc] != 0:
                f = R[i][cc]
                R[i] = [u - f * v for u, v in zip(R[i], R[r])]
        piv.append(cc); r += 1
    for i in range(r, len(R)):
        if R[i][-1] != 0:
            return None
    nonpiv = [cc for cc in range(len(rest)) if cc not in piv]
    for cc in nonpiv:
        xi[rest[cc]] = Fr(min(1.0, max(-1.0, x[rest[cc]])))
    for t_, cc in enumerate(piv):
        xi[rest[cc]] = R[t_][-1] - sum((R[t_][c2] * xi[rest[c2]] for c2 in nonpiv), Fr(0))
    if any(abs(v) > 1 for v in xi):
        return None
    for row, bi in zip(a.A, a.b):
        if sum((Fr(row[j]) * xi[j] for j in range(n)), Fr(0)) != Fr(bi):
            return None
    return xi


def k_candidates(kx, srcs, kmin):
    out = []
    for snap in (False, True):
        k = {}
        for i, s in enumerate(srcs):
            v = min(1.0, max(kmin[s], float(kx[i])))
            if snap:
                if abs(v - kmin[s]) < 1e-12:
                    v = kmin[s]
                if abs(v - 1) < 1e-12:
                    v = 1.0
            k[s] = v
        out.append(k)
    return out


def verify_feasible(atoms, k, lams_per):
    """k: dict float; lams_per: {(j, sg): lambda list}. Exact check; returns the
    per-atom certified values (sum of side bounds) or None."""
    kq = {s: Fr(v) for s, v in k.items()}
    vals = []
    for j, a in enumerate(atoms):
        tot = Fr(0)
        for sg in a.sides:
            tot += dual_bound(a, sg, kq, lams_per[(j, sg)])
        if tot > a.rhs:
            return None
        vals.append(tot)
    return vals


def reduced_pair(atoms, srcs, kmin, theta, xis):
    """min over the box of F(k) = sum_j theta_j [w_j(k).delta_j - rhs_j], exact."""
    const = Fr(0); C = {s: Fr(0) for s in srcs}
    for j, a in enumerate(atoms):
        th = theta[j]
        if th == 0:
            continue
        d = [xis[(j, 1)][i] - (xis[(j, -1)][i] if a.kind in ('mag', 'src') else 0) for i in range(len(a.cols))]
        for i, (gi, o) in enumerate(zip(a.g, a.owners)):
            if is_lambda(o) or gi == 0:
                const += th * Fr(gi) * d[i]
            else:
                C[o] += th * Fr(gi) * d[i]
        const -= th * a.rhs
    return const + sum((min(C[s] * Fr(kmin[s]), C[s]) for s in srcs), Fr(0))


def generic_farkas(atoms, srcs, kmin, theta, xis):
    """The assembled system (rows E_j,sg; I_j; box), the Farkas vector built from
    (theta, xi); returns f'y + h'z if it verifies (free cols 0, mu cols >= 0), else None."""
    sidx = {s: i for i, s in enumerate(srcs)}
    kcol = [Fr(0)] * len(srcs)               # (E^T y)_k
    total = Fr(0)
    for j, a in enumerate(atoms):
        th = theta[j]
        if th < 0:
            return None
        for sg in a.sides:
            y = [-th * v for v in xis[(j, sg)]]
            # lambda columns: A^T in E rows, b in I_j
            for r in range(len(a.A)):
                v = sum((Fr(a.A[r][i]) * y[i] for i in range(len(a.cols))), Fr(0)) + th * Fr(a.b[r])
                if v != 0:
                    return None
            for i in range(len(a.cols)):
                if y[i] + th < 0 or -y[i] + th < 0:      # mu+ and mu- columns
                    return None
                o = a.owners[i]; gi = Fr(a.g[i])
                if is_lambda(o) or gi == 0:
                    total += sg * gi * y[i]               # f = sg g_rest
                else:
                    kcol[sidx[o]] += -sg * gi * y[i]      # k column coefficient -sg g
        total += th * a.rhs                           # z_I * h_I
    for s in srcs:                                        # box multipliers
        v = kcol[sidx[s]]
        if v > 0:
            total += -Fr(kmin[s]) * v                     # z_lo = v on -k <= -kmin
        else:
            total += -v                                   # z_up = -v on k <= 1
    return total


# ----------------------------------------------------------------------------- decision
def decide(atoms, kmin_all):
    """Decide one clause (conjunction). Returns dict with outcome, witness, certificates."""
    srcs = sorted({s for a in atoms for s in a.sources()})
    kmin = {s: float(kmin_all.get(s, 0.0)) for s in srcs}
    out = dict(outcome='undecided', reason='no_certificate', witness=None, cert_vals=None,
               farkas=None, lambda_held=any(a.lam for a in atoms), t_float=None)
    scales = [None, [max(max((abs(g) for g in a.g), default=1.0), abs(float(a.rhs)), 1e-300) for a in atoms]]
    feas = infeas = None
    for sc in scales:
        lp = build_lp(atoms, srcs, kmin, sc)
        res = solve(lp)
        if res.status != 0:
            continue
        if out['t_float'] is None:
            out['t_float'] = -res.fun
        x = res.x
        # ---- realizable candidates
        if feas is None:
            for k in k_candidates(x[:lp['S']], srcs, kmin):
                cands = []
                lp_l = {}
                for (j, sg, l0, p0, q0) in lp['blocks']:
                    s_j = sc[j] if sc else 1.0
                    lp_l[(j, sg)] = [v * s_j for v in x[l0:p0]]
                cands.append(lp_l)
                inner = {}
                for j, a in enumerate(atoms):
                    for sg in a.sides:
                        inner[(j, sg)] = inner_lambdas(a, sg, k)
                best = {}
                for j, a in enumerate(atoms):          # F2: the best exact inner dual per side
                    for sg in a.sides:
                        opts = inner[(j, sg)] + [[0.0] * len(a.A)]
                        vals = [(dual_bound(a, sg, {s: Fr(v) for s, v in k.items()}, l), l) for l in opts]
                        best[(j, sg)] = min(vals, key=lambda t: t[0])[1]
                cands.append(best)
                cands.append({(j, sg): [0.0] * len(atoms[j].A) for j, a in enumerate(atoms) for sg in a.sides})
                for lam in cands:
                    v = verify_feasible(atoms, k, lam)
                    if v is not None:
                        feas = dict(k=k, vals=v)
                        break
                if feas:
                    break
        # ---- unrealizable candidates (Farkas from the duals)
        if infeas is None:
            z = res.ineqlin.marginals
            yE = res.eqlin.marginals if lp['Aeq'] is not None else np.zeros(0)
            thf = [abs(v) for v in z]
            ssum = sum(thf)
            if ssum > 0:
                for sgn in (1, -1):
                    theta = [Fr(v / ssum) for v in thf]
                    if sc:
                        theta = [th / Fr(sc[j]) for j, th in enumerate(theta)]
                    xis = {}; ok = True; row = 0
                    for (j, sg, l0, p0, q0) in lp['blocks']:
                        n = len(atoms[j].cols)
                        seg = yE[row:row + n]; row += n
                        thj = thf[j]
                        if thj == 0:
                            xis[(j, sg)] = [Fr(0)] * n          # theta_j = 0: the block drops out
                            continue
                        pt = rebuild(atoms[j], [sgn * v / thj for v in seg])
                        if pt is None:
                            ok = False; break
                        xis[(j, sg)] = pt
                    if not ok:
                        continue
                    red = reduced_pair(atoms, srcs, kmin, theta, xis)
                    gen = generic_farkas(atoms, srcs, kmin, theta, xis)
                    if gen is None:
                        raise Defect('pair verified points but the generic Farkas check failed')
                    if gen != -red:
                        raise Defect('generic Farkas value %s != -reduced %s' % (gen, -red))
                    if red > 0:
                        infeas = dict(theta=theta, margin=red)
                        break
        if feas or infeas:
            break
    if feas and infeas:
        raise Defect('both directions certified')
    if feas:
        out.update(outcome='realizable', reason='', witness=feas['k'], cert_vals=feas['vals'])
    elif infeas:
        out.update(outcome='unrealizable', reason='', farkas=infeas)
    return out


def min_bracket(atom, kmin_all):
    """Certified bracket of min_k r_hat (mag) or min_k upsilon - c (limit), via the
    single-atom LP with rhs 0: upper from an exact point, lower from an exact pair."""
    a = copy.copy(atom); a.rhs = Fr(0)
    srcs = a.sources(); kmin = {s: float(kmin_all.get(s, 0.0)) for s in srcs}
    lp = build_lp([a], srcs, kmin); res = solve(lp)
    if res.status != 0:
        return None, None
    hi = lo = None
    for k in k_candidates(res.x[:lp['S']], srcs, kmin):
        kq = {s: Fr(v) for s, v in k.items()}
        tot = Fr(0)
        for sg in a.sides:
            opts = inner_lambdas(a, sg, k) + [[0.0] * len(a.A)]
            tot += min(dual_bound(a, sg, kq, l) for l in opts)
        hi = tot if hi is None else min(hi, tot)
    yE = res.eqlin.marginals if lp['Aeq'] is not None else np.zeros(0)
    for sgn in (1, -1):
        xis = {}; row = 0; ok = True
        for (j, sg, l0, p0, q0) in lp['blocks']:
            n = len(a.cols); pt = rebuild(a, [sgn * v for v in yE[row:row + n]]); row += n
            if pt is None:
                ok = False; break
            xis[(0, sg)] = pt
        if ok:
            v = reduced_pair([a], srcs, kmin, [Fr(1)], xis)
            lo = v if lo is None else max(lo, v)
    div = 2 if a.kind in ('mag', 'src') else 1
    return (lo / div if lo is not None else None), (hi / div if hi is not None else None)


# ----------------------------------------------------------------------------- rules
def classify(phi, out=None):
    """Collect atoms and out-of-scope reasons from a rule formula."""
    if out is None:
        out = dict(atoms=[], reasons=set())
    op = phi['op']
    if op == 'or':
        out['reasons'].add('disjunctive')
        for a in phi['args']:
            classify(a, out)
    elif op == 'and':
        for a in phi['args']:
            classify(a, out)
    elif op == 'nondeg':                     # in scope since 2026-10-01 (arr only)
        if phi.get('k') == 'ret':
            out['reasons'].add('ret')
        else:
            out['atoms'].append(('nondeg', None))
    elif op == 'src':
        eps = phi['eps']
        items = eps.items() if isinstance(eps, dict) else [(x['source'], x['eps']) for x in eps]
        for s, e in items:
            out['atoms'].append(('src', (s, e)))
    elif op == 'mag':
        if phi.get('k') == 'ret':
            out['reasons'].add('ret')
        else:
            out['atoms'].append(('mag', phi['eps']))
    elif op == 'limit':
        out['atoms'].append(('limit_hi', None))
    else:
        raise ValueError('unknown op %s' % op)
    return out


def reason_str(rs):
    return ';'.join('out_of_scope:' + r for r in OOS_ORDER if r in rs)
