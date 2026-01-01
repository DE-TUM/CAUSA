"""RQ3 plan: the LP-based choices (EVAL_DEFINITIONS_ARM2 1-2), computed from the
module's baseline facts (p3_info.m). Every k returned is verified exactly (P-A2
style: an exact point whose dual bounds give r_hat(k) <= eps); an LP optimum
that does not verify is reported 'no_certificate', never used unverified.

usage: python p3_plan.py <info.jsonl> <plan.json> <tasks.json> [scaled|fixed|shaped]

Remainder mode (amendment A6, docs/amendments/A6.md; default 'scaled'): in 'scaled' mode every
remainder column of a separable Xi_e is split into its width-dependent part w_r, scaled by a
variable t_r in [0, 1] with t_r >= k_s for every source s upstream of relation r, and its
padding c_r, held fixed (p3_info.m exports the split). 'fixed' holds the whole remainder, the
behaviour before A6, bit for bit. Programs without a remainder are the same in both modes.

Mode 'shaped' (amendment A8, docs/amendments/A8.md): as 'scaled', but t_r is tied to the width
ratio u_r of the relation's inputs (u_r >= w_{r,j}(k, t)/w_{r,j}(1) for every input j, affine in
k and the upstream t through the inputs' block split exported by p3_info): class T (Taylor model
order 1) t_r >= the chord bound of u_r^2 on 20 segments (error <= 1/1600); class M (min/max) with
the kink at the centre t_r >= u_r; class M with the kink off the centre keeps its remainder fixed.
'fixed' and 'scaled' are unchanged by A8.
"""
import copy
import json
import math
import re
import os
import sys
from fractions import Fraction as Fr

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'unreal'))
from unreal import (Atom, build_lp, decide, dual_bound, inner_lambdas, is_lambda,  # noqa: E402
                    k_candidates, rebuild, solve, verify_feasible)
sys.path.insert(0, HERE)
import prop1  # noqa: E402

MODE = 'scaled'                                      # A6 remainder mode; main() sets it
T_PREFIX = '@t:'                                     # A6: owner of a scaled remainder part (not a source)


def is_t(o):
    return o.startswith(T_PREFIX)


U_PREFIX = '@u:'                                     # A8: width ratio of a relation's inputs (not a source)
CHORD_N = 20                                         # A8: chord segments of u^2, error <= 1/(4 N^2) = 1/1600


def is_aux(o):
    return o.startswith(T_PREFIX) or o.startswith(U_PREFIX)


class Shape:
    """A8 constraint set: rows (coef dict var -> Fraction, rhs Fraction) meaning sum coef x <= rhs,
    and derive(kk), which sets every u_r, t_r to its smallest feasible value for the given k
    (exact, relations in topological order, rounded up to doubles) and returns None if some
    u_r > 1. Passed where A6 passes its link list."""

    def __init__(self, rows, rels):
        self.rows, self.rels = rows, rels             # rels: dicts in topological order

    def derive(self, kk):
        kk = dict(kk)
        q = {x: Fr(v) for x, v in kk.items()}
        for r in self.rels:
            u = Fr(0)
            for (cf, const) in r['ratio']:            # rho_j = sum cf x + const
                u = max(u, const + sum((c * q[x] for x, c in cf.items()), Fr(0)))
            if u > 1:
                return None
            uf = up(u); q[r['u']] = Fr(uf); kk[r['u']] = uf
            if r['class'] == 'T':
                tq = max([Fr(0)] + [(a + b) * Fr(uf) - a * b for a, b in chord_pts()])
            else:
                tq = Fr(uf)
            tf = up(tq); q[r['t']] = Fr(tf); kk[r['t']] = tf
        for cf, rhs in self.rows:                     # every row holds exactly
            if sum((c * q[x] for x, c in cf.items()), Fr(0)) > rhs:
                return None
        return kk


def up(q):
    f = float(q)
    return f if Fr(f) >= q else math.nextafter(f, math.inf)


def chord_pts():
    return [(Fr(i, CHORD_N), Fr(i + 1, CHORD_N)) for i in range(CHORD_N)]


def as_list(x):
    return x if isinstance(x, list) else [x]


def atom_of(rec, t):
    s = rec['sys']
    g = as_list(s['g'])
    own = as_list(s['owner'])
    R = [as_list(r) for r in (s['R'] or [])]
    rhs = as_list(s['rhs']) if R else []
    if t['kind'] == 'mag':
        a = Atom(t['id'], t['element'], 'mag', 2 * Fr(t['eps']), g, R, rhs, own)
    else:
        a = Atom(t['id'], t['element'], 'limit_hi', Fr(t['limit']) - Fr(s['c']), g, R, rhs, own)
    return a


def add_links(lp, srcs, links):
    """A6: the rows k_s - t_r <= 0 (links: [(t_r, s)]), appended after the atom's row.
    A8: a Shape's rows."""
    if isinstance(links, Shape):
        rows, b = [], []
        for cf, rhs in links.rows:
            r = np.zeros(lp['Aub'].shape[1])
            for x, c in cf.items():
                r[srcs.index(x)] = float(c)
            rows.append(r); b.append(float(rhs))
        lp['Aub'] = np.vstack([lp['Aub']] + rows); lp['bub'] = np.concatenate([lp['bub'], np.array(b)])
        return lp
    if not links:
        return lp
    rows = []
    for (tn, sn) in links:
        r = np.zeros(lp['Aub'].shape[1]); r[srcs.index(sn)] = 1.0; r[srcs.index(tn)] = -1.0
        rows.append(r)
    lp['Aub'] = np.vstack([lp['Aub']] + rows); lp['bub'] = np.concatenate([lp['bub'], np.zeros(len(rows))])
    return lp


def raise_t(kk, links):
    """A6: t_r up to the largest linked k_s (snapping can move a k_s above its t_r).
    A8: the Shape's exact derivation (None if infeasible)."""
    if isinstance(links, Shape):
        return links.derive(kk)
    for (tn, sn) in links:
        if kk[sn] > kk[tn]:
            kk[tn] = kk[sn]
    return kk


def lp_max(a, srcs, lo, objective, shrink=0.0, links=(), weights=None):
    """max sum_{s in objective} k_s s.t. the atom's dual rows, lo_s <= k_s <= 1.
    Returns (k dict float, n_lps, status). Exact verification is the caller's.
    shrink > 0 (amendment A1, search only): the rhs is reduced by shrink*|rhs|, so an
    optimum on the boundary lands a hair inside; verification stays against eps."""
    if shrink:
        a = copy.copy(a); a.rhs = a.rhs - abs(a.rhs) * Fr(shrink)
    lp = add_links(build_lp([a], srcs, lo), srcs, links)
    c = np.zeros(len(lp['c']))
    for s in objective:
        c[srcs.index(s)] = -1.0 if weights is None else -float(weights[s])   # A9: weighted objective
    lp['c'] = c
    lp['bounds'][lp['it']] = (0.0, 0.0)                  # no slack: the rows as written
    res = solve(lp)
    if res.status != 0:
        return None, 1, 'lp_infeasible' if res.status == 2 else 'lp_status_%d' % res.status
    return {s: float(v) for s, v in zip(srcs, res.x[:lp['S']])}, 1, 'ok'


def certify_k(a, k, lo, links=()):
    """Exact: some candidate of k (as returned, clipped, snapped) with exact duals
    verifies r_hat(k) <= eps. Returns (k, value) or (None, None); counts LPs."""
    srcs = sorted(k)
    n = 0
    for kk in k_candidates([k[s] for s in srcs], srcs, lo):
        kk = raise_t(kk, links)
        if kk is None:                                    # A8: some u_r > 1
            continue
        kq = {s: Fr(v) for s, v in kk.items()}
        best = {}
        for sg in a.sides:
            opts = inner_lambdas(a, sg, kk) + [[0.0] * len(a.A)]
            n += 1
            best[(0, sg)] = min(((dual_bound(a, sg, kq, l), l) for l in opts), key=lambda t: t[0])[1]
        v = verify_feasible([a], kk, best)
        if v is not None:
            return kk, v[0], n
    return None, None, n


def no_witness(a, R_e):
    d = decide([a], {s: 0.0 for s in R_e})
    if d['outcome'] == 'unrealizable':
        return 'undecided_architecture' if a.lam else 'unrealizable'
    return 'no_certificate'


def rhat_value(a, v):
    return float(v) / 2 if a.kind == 'mag' else float(Fr(v) + Fr(0))


MARGIN = 1e-12
RETRY_MARGIN = 1e-6                                  # A3: one certified retry, joint optimum only


def solve_certified(a, srcs, lo, objective, retry=False, links=(), weights=None):
    """Option (c) (user decision 2026-10-01, found on R-MED-1): the target is always a
    certified INTERIOR point. The untightened LP (C1) only decides whether a witness
    exists at all; the reported k is the optimum of the LP with the rhs reduced by
    MARGIN relative (C2), verified exactly against the ORIGINAL eps; eps is never relaxed.
    A3: one certified retry at eps*(1 - 1e-6) for the joint optimum.
    Review item 2 (pre-registered 099a53b): where no certified interior point is found
    (C2 infeasible, or C2/C3 not verifying), the C1 boundary point itself is certified
    exactly (r_hat(k*) <= eps with k* rational, via the snapped candidates) and reported
    as 'C1_boundary' (delta 0); a C2 point whose certified value equals the bound exactly
    is also reported as 'C1_boundary', never as interior. Only if the boundary point does
    not verify either: undecided (no_certificate).
    Returns (k, value, n_lps, status, candidate)."""
    k1, n, st = lp_max(a, srcs, lo, objective, 0.0, links, weights)
    if k1 is None:
        return None, None, n, st, 'C1'

    def boundary(n, cand):
        kk, val, n2 = certify_k(a, k1, lo, links)
        if kk is not None:
            return kk, val, n + n2, 'ok', 'C1_boundary'
        return None, None, n + n2, 'no_certificate', cand
    k, nlp, st = lp_max(a, srcs, lo, objective, MARGIN, links, weights)
    n += nlp
    if k is None:
        return boundary(n, 'C2_interior')
    kk, val, n2 = certify_k(a, k, lo, links)
    n += n2
    if kk is not None:
        return kk, val, n, 'ok', ('C2_interior' if val < a.rhs else 'C1_boundary')
    if not retry:
        return boundary(n, 'C2_interior')
    # A3 (user, 2026-10-02; pre-registered before the run): the C2 point failed the exact
    # check (the LP solver's feasibility tolerance exceeds the 1e-12 margin). Re-solve ONCE
    # with the bound tightened to eps*(1 - 1e-6) and certify that point exactly against
    # the ORIGINAL eps. Never a relaxation; the gap to the untightened optimum is reported.
    k, nlp, st = lp_max(a, srcs, lo, objective, RETRY_MARGIN, links, weights)
    n += nlp
    if k is None:
        return boundary(n, 'C3_retry_1e-6')
    kk, val, n2 = certify_k(a, k, lo, links)
    n += n2
    if kk is None:
        return boundary(n, 'C3_retry_1e-6')
    return kk, val, n, 'ok', 'C3_retry_1e-6'


def dual_upper_bound(a, srcs, lo, objective, links=(), weights=None):
    """An exact upper bound on max sum_{objective} k_s (user addition 1 to A1): from the
    duals of the UNtightened LP, never from its float primal. For theta >= 0 and
    xi_+, xi_- in Xi_e (exact), every feasible k has theta*(w(k).delta - rhs) <= 0, so
    sum_obj k <= theta*(rhs - const) + sum_s max over [lo_s, 1] of k_s*(o_s - theta*C_s),
    with w(k).delta = const + sum_s C_s k_s. Any theta, xi give a valid bound; the
    box bound |objective| is always one. Returns (bound Fraction, n_lps).
    A6 links (k_s - t_r <= 0, multipliers mu >= 0 from the LP's duals): every feasible point
    has mu (t_r - k_s) >= 0, so the term is added before the box maximisation (coefficient
    +mu on t_r, -mu on k_s); any mu >= 0 keeps the bound valid."""
    best = Fr(len(objective)) if weights is None else sum((Fr(weights[x]) for x in objective), Fr(0))
    lp = add_links(build_lp([a], srcs, lo), srcs, links)
    c = np.zeros(len(lp['c']))
    for x in objective:
        c[srcs.index(x)] = -1.0 if weights is None else -float(weights[x])
    lp['c'] = c
    lp['bounds'][lp['it']] = (0.0, 0.0)
    res = solve(lp)
    if res.status != 0:
        return best, 1
    th = abs(res.ineqlin.marginals[0])
    if th == 0:
        return best, 1
    yE = res.eqlin.marginals
    n = len(a.cols)
    for sgn in (1, -1):
        xis, row, ok = {}, 0, True
        for (j, sg, l0, p0, q0) in lp['blocks']:
            pt = rebuild(a, [sgn * v / th for v in yE[row:row + n]]); row += n
            if pt is None:
                ok = False; break
            xis[sg] = pt
        if not ok:
            continue
        d = [xis[1][i] - (xis[-1][i] if a.kind in ('mag', 'src') else 0) for i in range(n)]
        const, C = Fr(0), {x: Fr(0) for x in srcs}
        for i, (gi, o) in enumerate(zip(a.g, a.owners)):
            if is_lambda(o) or gi == 0:
                const += Fr(gi) * d[i]
            else:
                C[o] += Fr(gi) * d[i]
        thq = Fr(th)
        ub = thq * (a.rhs - const)
        mu = {x: Fr(0) for x in srcs}
        if isinstance(links, Shape):                      # A8: mu (rhs - coef x) >= 0 added
            for i, (cf, rhs) in enumerate(links.rows):
                m = Fr(abs(float(res.ineqlin.marginals[1 + i])))
                ub += m * rhs
                for x, c in cf.items():
                    mu[x] -= m * c
        else:
            for i, (tn, sn) in enumerate(links):
                m = Fr(abs(float(res.ineqlin.marginals[1 + i])))
                mu[tn] += m; mu[sn] -= m
        for x in srcs:
            o_x = (1 if weights is None else Fr(weights[x])) if x in objective else 0
            coef = o_x - thq * C[x] + mu[x]
            ub += max(Fr(lo[x]) * coef, coef)
        best = min(best, ub)
    return best, 1


def prop1_ii(rec, d, lam=False):
    """Proposition 1 on a decided joint revision d (status ok). A failure makes it
    undecided_architecture and keeps the k as k_failed_prop1.
    - A4c (pre-registered 09ca9a4): condition (ii), no nonlinear relation on a revised path.
      It fails when the element holds a remainder (lam).
    - A4/A4b: condition (i), the row condition. Without an origin export it is recorded as
      not run."""
    if lam:
        d['prop1_ii'] = 'fail_lambda_held'; d['k_failed_prop1'] = d.pop('k')
        d['status'] = 'undecided_architecture'
        return
    try:
        fail = prop1.check_revision(rec['sys'], d['k'])
    except KeyError:
        d['prop1_ii'] = 'not_checked_no_origin'; return
    d['prop1_ii'] = 'pass' if not fail else 'fail'
    if fail:
        d['prop1_ii_rows'] = fail; d['k_failed_prop1'] = d.pop('k')
        d['status'] = 'undecided_architecture'


def padding_of(x):
    """A6 padding constant of one remainder (user decision 2026-10-08, after the step-1 STOP):
    c_r = tau M(1) + 2 oiv_r(1), the ulp-rounding part with a factor 2 (at most one power-of-two
    crossing of an intermediate value); never below factor - w, so w + c >= factor."""
    f, w = Fr(x['factor']), Fr(x['w'])
    return max(Fr(x['delta']) + 2 * Fr(x['oiv_round']), f - w)


def scaled_atom(rec, t, srcs):
    """A6: the atom with each remainder column split into w_r (owner '@t:<relation>', scaled
    by t_r) and the padding c_r (the 'lambda:' column, fixed; padding_of). Returns (atom, links,
    kept, reason); atom None keeps the whole remainder fixed (reason says why). kept lists the
    remainder columns left fixed. Rounding: |g_w| is rounded down and |g_c| up; with
    w + c >= factor this gives |g_w| + |g_c| >= |g| exactly (checked), never below the fixed column."""
    split = as_list(rec.get('lambda_split') or [])
    if not split:
        return None, [], [], 'no_split_export'
    s = rec['sys']
    g = [float(x) for x in as_list(s['g'])]
    own = as_list(s['owner'])
    R = [as_list(r) for r in (s['R'] or [])]
    for row in R:                                         # Xi_e separates across blocks
        blk = {own[j] for j, v in enumerate(row) if v != 0}
        if len(blk) > 1 or any(is_lambda(o) for o in blk):
            return None, [], [], 'not_separable'
    by = {x['owner']: x for x in split}
    g2, own2, links, kept, extra_g, extra_o = list(g), list(own), [], [], [], []
    for j, o in enumerate(own):
        if not is_lambda(o) or g[j] == 0:
            continue
        x = by.get(o)
        up = as_list(x.get('upstream') or []) if x else []
        if x is None or not x.get('split_ok') or not x['factor'] > 0 or not (0 <= x['w'] <= x['factor']):
            kept.append(dict(owner=o, reason='no_split')); continue
        if not up or any(u not in srcs for u in up):
            kept.append(dict(owner=o, reason='upstream_source_not_revisable')); continue
        gq = Fr(g[j]); fq = Fr(x['factor']); wq = Fr(x['w']) / fq
        cq = padding_of(x) / fq
        gw = float(abs(gq) * wq)
        if Fr(gw) > abs(gq) * wq:
            gw = math.nextafter(gw, 0.0)
        cneed = max(abs(gq) * cq, abs(gq) - Fr(gw))           # rounding gw down must not lose |g|
        gc = float(cneed)
        if Fr(gc) < cneed:
            gc = math.nextafter(gc, math.inf)
        assert Fr(gw) + Fr(gc) >= abs(gq) and gw >= 0 and gc >= 0
        sg = 1.0 if g[j] > 0 else -1.0
        g2[j] = sg * gc
        tn = T_PREFIX + x['relation']
        extra_g.append(sg * gw); extra_o.append(tn)
        links += [(tn, u) for u in up]
    if not extra_o:
        return None, [], kept, 'no_column_split'
    g2 += extra_g; own2 += extra_o
    R2 = [list(r) + [0] * len(extra_o) for r in R]
    rhs = as_list(s['rhs']) if R else []
    if t['kind'] == 'mag':
        a = Atom(t['id'], t['element'], 'mag', 2 * Fr(t['eps']), g2, R2, rhs, own2)
    else:
        a = Atom(t['id'], t['element'], 'limit_hi', Fr(t['limit']) - Fr(s['c']), g2, R2, rhs, own2)
    tset = set(a.sources())
    links = [(tn, u) for (tn, u) in links if tn in tset]   # a w column of 0 is dropped by Atom
    return a, links, kept, ''


def joint_scaled(rec, a, links, R_e):
    """A6 CAUSA-joint: max sum_s k_s (sources only; t_r is not in the objective) s.t.
    r_hat(k, t) <= eps, t_r >= k_s (links), k, t in [0, 1]; exact certificate and dual bound
    as for the fixed program. Condition (ii) of Proposition 1 is replaced by the A6 lemma
    (checked numerically, step 1); the row condition (i) is checked as before."""
    allv = a.sources()
    real = [x for x in allv if not is_t(x)]
    lo = {x: 0.0 for x in allv}
    kk, val, nlp, st, cand = solve_certified(a, allv, lo, real, retry=True, links=links)
    cj = dict(lps=nlp, candidate=cand, remainder_mode='scaled', links=[list(l) for l in links])
    if st not in ('ok', 'no_certificate'):
        stt = no_witness(a, R_e)
        cj['status'] = 'undecided_architecture' if stt == 'unrealizable' else stt   # a model result only
        cj['lps'] += 2
        return cj
    if kk is None:
        cj['status'] = 'no_certificate'
        return cj
    assert all(Fr(kk[tn]) >= Fr(kk[sn]) for (tn, sn) in links)
    full = {x: kk.get(x, 1.0) for x in R_e}
    ub, n3 = dual_upper_bound(a, allv, lo, real, links)
    ub += len(R_e) - len(real)
    sumq = sum((Fr(v) for v in full.values()), Fr(0))
    cj['lps'] += n3
    cj.update(status='ok', k=full, t={x[len(T_PREFIX):]: kk[x] for x in allv if is_t(x)},
              rhat_cert=(float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val)),
              sum_k=float(sumq), sum_k_upper_bound=float(ub), gap=float(ub - sumq), gap_nonneg=bool(ub >= sumq),
              prop1_cond_ii='A6_scaled_remainder')
    prop1_ii(rec, cj, False)
    return cj


def secondary_scaled(rec, a, links, s):
    """A6 arm-1 secondary: the smallest certified cut on s alone, other sources at 1."""
    allv = a.sources()
    lo = {x: (0.0 if (x == s or is_t(x)) else 1.0) for x in allv}
    kk, val, nlp, st, cand = solve_certified(a, allv, lo, [s], links=links)
    if st not in ('ok', 'no_certificate'):
        return dict(source=s, status='none', lps=nlp, remainder_mode='scaled')
    if kk is None:
        return dict(source=s, status='no_certificate', lps=nlp, remainder_mode='scaled')
    d = dict(source=s, status='ok', k={s: kk[s]}, lps=nlp, candidate=cand, remainder_mode='scaled',
             t={x[len(T_PREFIX):]: kk[x] for x in allv if is_t(x)},
             rhat_cert=float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val),
             prop1_cond_ii='A6_scaled_remainder')
    prop1_ii(rec, d, False)
    for key in ('k', 'k_failed_prop1'):
        if key in d:
            d[key] = d[key][s]
    return d


def kink_offset(x):
    """A8, class M: d = (kinked argument at the centre) - kink, for min/max(arg, constant) or
    min/max(constant, arg); None if the kink is not a constant of that form."""
    m = re.match(r'^\s*(min|max)\s*\((.*)\)\s*$', x['expr_safe'])
    if not m:
        return None, None
    body = m.group(2); depth = 0; cut = None
    for i, ch in enumerate(body):
        depth += ch == '('; depth -= ch == ')'
        if ch == ',' and depth == 0:
            cut = i
    if cut is None:
        return None, None
    a, b = body[:cut].strip(), body[cut + 1:].strip()
    num = r'^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$'
    if re.match(num, b):
        arg, K = a, float(b)
    elif re.match(num, a):
        arg, K = b, float(a)
    else:
        return None, None
    env = {n: float(c) for n, c in zip(as_list(x['in_safe']), as_list(x['centre']))}
    try:
        val = eval(arg.replace('^', '**'), {'__builtins__': {}}, env)
    except Exception:
        return None, None
    return float(Fr(val) - Fr(K)), K


def shaped_atom(rec, t, srcs):
    """A8: the A6 split with t_r tied to the inputs' width ratio u_r (module docstring). Returns
    (atom, Shape, info, reason); atom None keeps every remainder fixed. info: per relation its
    class, regime or fixed reason, and d for class M."""
    split = as_list(rec.get('lambda_split') or [])
    if not split:
        return None, None, [], 'no_split_export'
    s = rec['sys']
    g = [float(x) for x in as_list(s['g'])]
    own = as_list(s['owner'])
    R = [as_list(r) for r in (s['R'] or [])]
    for row in R:                                         # Xi_e separates across blocks
        blk = {own[j] for j, v in enumerate(row) if v != 0}
        if len(blk) > 1 or any(is_lambda(o) for o in blk):
            return None, None, [], 'not_separable'
    by = {x['owner']: x for x in split}
    info, ok = [], {}
    for j, o in enumerate(own):                           # which relations are shaped
        if not is_lambda(o) or g[j] == 0:
            continue
        x = by.get(o)
        row = dict(owner=o, relation=o[len('lambda:'):], cls=(x or {}).get('class'))
        if x is None or not x.get('split_ok') or not x['factor'] > 0 or not (0 <= x['w'] <= x['factor']) or 'blocks' not in x:
            row['regime'] = 'fixed: no_split'
        elif not all(b['separable'] for b in as_list(x['blocks'])):
            row['regime'] = 'fixed: input_not_separable'
        elif x['class'] == 'T':
            row['regime'] = 'T: chord on u^2'
        else:
            d, K = kink_offset(x)
            row['kink'] = K; row['d'] = d
            if d is None:
                row['regime'] = 'fixed: M_kink_not_constant'
            elif abs(d) <= 1e-9 * max(1.0, abs(K)):
                row['regime'] = 'M: regime A, kink at the centre (t = u)'
            else:
                row['regime'] = 'fixed: M_centre_off_kink'
        if not row['regime'].startswith('fixed'):
            ok[o] = x
        info.append(row)
    if not ok:
        return None, None, info, 'no_column_split'
    g2, own2, extra_g, extra_o = list(g), list(own), [], []
    wf, cfr = {}, {}
    for j, o in enumerate(own):
        if o not in ok:
            continue
        x = ok[o]
        gq = Fr(g[j]); fq = Fr(x['factor']); wq = Fr(x['w']) / fq
        cq = padding_of(x) / fq
        gw = float(abs(gq) * wq)
        if Fr(gw) > abs(gq) * wq:
            gw = math.nextafter(gw, 0.0)
        cneed = max(abs(gq) * cq, abs(gq) - Fr(gw))
        gc = float(cneed)
        if Fr(gc) < cneed:
            gc = math.nextafter(gc, math.inf)
        assert Fr(gw) + Fr(gc) >= abs(gq) and gw >= 0 and gc >= 0
        sg = 1.0 if g[j] > 0 else -1.0
        g2[j] = sg * gc
        extra_g.append(sg * gw); extra_o.append(T_PREFIX + x['relation'])
        wf[o] = wq; cfr[o] = cq
    g2 += extra_g; own2 += extra_o
    R2 = [list(r) + [0] * len(extra_o) for r in R]
    rhs = as_list(s['rhs']) if R else []
    if t['kind'] == 'mag':
        a = Atom(t['id'], t['element'], 'mag', 2 * Fr(t['eps']), g2, R2, rhs, own2)
    else:
        a = Atom(t['id'], t['element'], 'limit_hi', Fr(t['limit']) - Fr(s['c']), g2, R2, rhs, own2)
    present = set(a.sources())
    vars_ = set(srcs) | present
    rels, deps = {}, {}
    for o, x in ok.items():
        tn, un = T_PREFIX + x['relation'], U_PREFIX + x['relation']
        if tn not in present:                             # a w column of 0 (Atom drops it)
            continue
        ratio, dep = [], set()
        for b in as_list(x['blocks']):
            if not b['hw'] > 0:
                continue
            h = Fr(b['hw']); cf = {}; const = Fr(0)
            for bo, av in zip(as_list(b['owners']), as_list(b['a'])):
                av = Fr(av)
                if is_lambda(bo) and bo in ok and (T_PREFIX + ok[bo]['relation']) in present:
                    cf[T_PREFIX + ok[bo]['relation']] = cf.get(T_PREFIX + ok[bo]['relation'], Fr(0)) + av * wf[bo] / h
                    const += av * cfr[bo] / h; dep.add(bo)
                elif not is_lambda(bo) and bo in vars_:
                    cf[bo] = cf.get(bo, Fr(0)) + av / h
                else:                                     # fixed source or fixed remainder: k = 1
                    const += av / h
            ratio.append((cf, const))
        rels[o] = dict(u=un, t=tn, cls=x['class'], ratio=ratio)
        deps[o] = dep
    order, done = [], set()
    while len(order) < len(rels):                         # topological: upstream relations first
        nxt = [o for o in sorted(rels) if o not in done and deps[o] <= (done | (set(deps[o]) - set(rels)))]
        if not nxt:
            return None, None, info, 'remainder_cycle'
        for o in nxt:
            order.append(o); done.add(o)
    rows, rl = [], []
    for o in order:
        r = rels[o]
        for cf, const in r['ratio']:                      # rho_j(k, t) - u_r <= 0
            c2 = dict(cf); c2[r['u']] = c2.get(r['u'], Fr(0)) - 1
            rows.append((c2, -const))
        if r['cls'] == 'T':
            for a_, b_ in chord_pts():                    # (a_i + a_i+1) u - t <= a_i a_i+1
                rows.append(({r['u']: a_ + b_, r['t']: Fr(-1)}, a_ * b_))
        else:
            rows.append(({r['u']: Fr(1), r['t']: Fr(-1)}, Fr(0)))
        rl.append(dict(u=r['u'], t=r['t'], ratio=r['ratio'], **{'class': r['cls']}))
    return a, Shape(rows, rl), info, ''


def joint_shaped(rec, a, shape, info, R_e):
    """A8 CAUSA-joint: max sum_s k_s s.t. r_hat(k, t) <= eps and the Shape's rows; exact
    certificate (u_r, t_r derived exactly from k) and dual bound with the rows' multipliers."""
    real = [x for x in a.sources() if not is_aux(x)]
    allv = sorted(set(a.sources()) | {r['u'] for r in shape.rels})
    lo = {x: 0.0 for x in allv}
    kk, val, nlp, st, cand = solve_certified(a, allv, lo, real, retry=True, links=shape)
    cj = dict(lps=nlp, candidate=cand, remainder_mode='shaped', relations=info)
    if st not in ('ok', 'no_certificate'):
        stt = no_witness(a, R_e)
        cj['status'] = 'undecided_architecture' if stt == 'unrealizable' else stt
        cj['lps'] += 2
        return cj
    if kk is None:
        cj['status'] = 'no_certificate'
        return cj
    full = {x: kk.get(x, 1.0) for x in R_e}
    ub, n3 = dual_upper_bound(a, allv, lo, real, shape)
    ub += len(R_e) - len(real)
    sumq = sum((Fr(v) for v in full.values()), Fr(0))
    cj['lps'] += n3
    cj.update(status='ok', k=full, u={x[len(U_PREFIX):]: kk[x] for x in allv if x.startswith(U_PREFIX)},
              t={x[len(T_PREFIX):]: kk[x] for x in allv if x.startswith(T_PREFIX)},
              rhat_cert=(float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val)),
              sum_k=float(sumq), sum_k_upper_bound=float(ub), gap=float(ub - sumq), gap_nonneg=bool(ub >= sumq),
              prop1_cond_ii='A8_shaped_remainder')
    prop1_ii(rec, cj, False)
    return cj


def secondary_shaped(rec, a, shape, s):
    """A8 arm-1 secondary: the smallest certified cut on s alone, other sources at 1."""
    allv = sorted(set(a.sources()) | {r['u'] for r in shape.rels})
    lo = {x: (0.0 if (x == s or is_aux(x)) else 1.0) for x in allv}
    kk, val, nlp, st, cand = solve_certified(a, allv, lo, [s], links=shape)
    if st not in ('ok', 'no_certificate'):
        return dict(source=s, status='none', lps=nlp, remainder_mode='shaped')
    if kk is None:
        return dict(source=s, status='no_certificate', lps=nlp, remainder_mode='shaped')
    d = dict(source=s, status='ok', k={s: kk[s]}, lps=nlp, candidate=cand, remainder_mode='shaped',
             u={x[len(U_PREFIX):]: kk[x] for x in allv if x.startswith(U_PREFIX)},
             t={x[len(T_PREFIX):]: kk[x] for x in allv if x.startswith(T_PREFIX)},
             rhat_cert=float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val),
             prop1_cond_ii='A8_shaped_remainder')
    prop1_ii(rec, d, False)
    for key in ('k', 'k_failed_prop1'):
        if key in d:
            d[key] = d[key][s]
    return d


def zero_source(rec, t, out):
    """No source reaches the element: every revision leaves D_e = {C}, C the nominal value (rec['sys']['c']); there
    is no k to choose. Certificate, exact: for limit_hi the delivered maximum is C for every revision, for mag the
    delivered half-width is 0. Unrealizable iff that value exceeds the bound."""
    C = Fr(rec['sys']['c'])
    if t['kind'] == 'mag':
        val, bound = Fr(0), Fr(t['eps'])
    else:
        val, bound = C, Fr(t['limit'])
    cert = dict(reason='no source reaches the element: every revision leaves D_e = {nominal}',
                nominal=float(C), delivered_under_every_revision=float(val), bound=float(bound),
                exceeds_bound=bool(val > bound))
    st = 'unrealizable' if val > bound else 'not_violated'
    out.update(R_e=[], path=as_list(rec.get('path') or []), coupling_only=[], lambda_held=0, r_e=rec['r_e'],
               causa_joint=dict(status=st, lps=0, zero_source_certificate=cert),
               coef_joint=dict(status=st, lps=0, zero_source_certificate=cert),
               causa=[], affine=[], zero_centre=[], largest_band=dict(status='no_sources'),
               largest_band_evaldefs=dict(status='no_sources'), greedy_order=[], rel_band={}, contrib_order=[],
               causa_secondary=[], models={})
    return out


def plan_task(rec, t):
    out = dict(id=t['id'], element=t['element'], kind=t['kind'])
    if rec.get('D_status') != 'ok':
        out['status'] = 'element_undefined'; return out
    a = atom_of(rec, t)
    R_e = as_list(rec['R_e'])
    if not R_e:                                           # fix: zero-source violated task (2026-10-22)
        return zero_source(rec, t, out)
    srcs = a.sources()                                    # k enters r_hat only through these
    path = as_list(rec.get('path') or [])
    out.update(R_e=R_e, path=path, coupling_only=[s for s in R_e if s not in path],
               lambda_held=int(a.lam), r_e=rec['r_e'])
    S = {s['name']: s for s in as_list(rec['sources'])}
    a6, links, kept, why = (None, [], [], '')
    a8, shape, a8info = None, None, []
    if MODE == 'scaled' and a.lam:                        # A6; never for a program without a remainder
        a6, links, kept, why = scaled_atom(rec, t, srcs)
    elif MODE == 'shaped' and a.lam:                      # A8; never for a program without a remainder
        a8, shape, a8info, why = shaped_atom(rec, t, srcs)
    # ---------------- arm 2: CAUSA-joint (max sum k s.t. r_hat <= eps), exact certificate
    if a6 is not None:
        cj = joint_scaled(rec, a6, links, R_e)
        if kept:
            cj['fixed_remainder_kept'] = kept
        st = 'a6'
    elif a8 is not None:
        cj = joint_shaped(rec, a8, shape, a8info, R_e)
        st = 'a6'
    else:
        kk, val, nlp, st, cand = solve_certified(a, srcs, {s: 0.0 for s in srcs}, srcs, retry=True)
        cj = dict(lps=nlp, candidate=cand)
    if st == 'a6':
        pass
    elif st not in ('ok', 'no_certificate'):
        cj['status'] = no_witness(a, R_e); cj['lps'] += 2
    else:
        if kk is None:
            cj['status'] = 'no_certificate'
        else:
            full = {s: kk.get(s, 1.0) for s in R_e}       # sources r_hat does not see stay at 1
            ub, n3 = dual_upper_bound(a, srcs, {s: 0.0 for s in srcs}, srcs)
            ub += len(R_e) - len(srcs)                       # coupling-only sources sit at 1
            sumq = sum((Fr(v) for v in full.values()), Fr(0))
            cj['lps'] += n3
            cj.update(status='ok', k=full, rhat_cert=(float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val)),
                      sum_k=float(sumq), sum_k_upper_bound=float(ub), gap=float(ub - sumq),
                      gap_nonneg=bool(ub >= sumq))
            prop1_ii(rec, cj, a.lam)
    if MODE == 'scaled' and a.lam and a6 is None:
        cj['remainder_mode'] = 'fixed_fallback'; cj['a6_reason'] = why
    if MODE == 'shaped' and a.lam and a8 is None:
        cj['remainder_mode'] = 'fixed_fallback'; cj['a8_reason'] = why; cj['relations'] = a8info
    out['causa_joint'] = cj
    # ---------------- arm 2: coefficient-joint (L1, no rows), exact
    L1 = {s: sum((abs(Fr(gi)) for gi, o in zip(a.g, a.owners) if o == s), Fr(0)) for s in srcs}
    L1lam = sum((abs(Fr(gi)) for gi, o in zip(a.g, a.owners) if is_lambda(o)), Fr(0))
    bnd = Fr(t['eps']) if a.kind == 'mag' else Fr(t['limit']) - Fr(rec['sys']['c'])
    cap = bnd - L1lam                                     # the real bound on sum L1_s k_s
    cap_t = bnd - abs(bnd) * Fr(MARGIN) - L1lam           # option (c): the interior target
    co = dict(lps=1, candidate='C2_interior')

    def l1_opt(c_):                                       # exact optimum of max sum k s.t. sum L1 k <= c_
        kq_ = {s: Fr(1) for s in srcs}
        ex = sum(L1.values(), Fr(0)) - c_
        for s in sorted(srcs, key=lambda s: (-L1[s], s)):
            if ex <= 0:
                break
            cut = min(Fr(1), ex / L1[s]) if L1[s] > 0 else Fr(0)
            kq_[s] = 1 - cut; ex -= cut * L1[s]
        return kq_
    if cap < 0:
        co['status'] = 'undecided_architecture' if L1lam > 0 else 'unrealizable'
    else:
        if cap_t < 0:                                     # review item 2: no interior target;
            cap_t = cap; co['candidate'] = 'boundary'     # the boundary optimum, verified below
        kq = l1_opt(cap_t)
        ok = sum((L1[s] * kq[s] for s in srcs), Fr(0)) <= cap
        # amendment A2: the module receives doubles; round each exact k DOWN to the
        # nearest double (more cut), so the exact check below holds by construction.
        def down(q):
            f = float(q)
            return f if Fr(f) <= q else math.nextafter(f, -math.inf)
        full = {s: down(kq.get(s, Fr(1))) for s in R_e}
        # the float k must still verify exactly (it is what the module receives): on the
        # L1 bound, and (user, 2026-10-01) on r_hat itself, since rounding a k_s down does
        # not lower r_hat where sources co-deviate. Either failing: undecided.
        okf = sum((L1[s] * Fr(full[s]) for s in srcs), Fr(0)) <= cap
        kr = {s: full[s] for s in srcs}
        kq2 = {s: Fr(v) for s, v in kr.items()}
        best = {}
        for sg in a.sides:
            opts = inner_lambdas(a, sg, kr) + [[0.0] * len(a.A)]
            best[(0, sg)] = min(((dual_bound(a, sg, kq2, l), l) for l in opts), key=lambda t_: t_[0])[1]
        okr = verify_feasible([a], kr, best) is not None
        opt = sum(l1_opt(cap).values(), Fr(0)) + (len(R_e) - len(srcs))
        sumq = sum((Fr(v) for v in full.values()), Fr(0))
        co.update(status='ok' if (ok and okf and okr) else 'no_certificate', k=full, sum_k=float(sumq),
                  verified_l1=bool(okf), verified_rhat=bool(okr), sum_k_optimum_exact=float(opt),
                  gap=float(opt - sumq),
                  rounding_loss=float(sum((kq.get(s, Fr(1)) - Fr(full[s]) for s in srcs), Fr(0))))
        if co['status'] == 'ok':
            prop1_ii(rec, co, a.lam)
    out['coef_joint'] = co
    # ---------------- arm 1 choices
    av = {s: S[s]['a'] for s in R_e}
    top = max(av.values()) if av else 0
    out['causa'] = sorted(s for s in R_e if av[s] == top)
    l1 = {s: S[s]['L1'] for s in R_e}
    t1 = max(l1.values()) if l1 else 0
    out['affine'] = sorted(s for s in R_e if l1[s] == t1)
    zero = sorted(s for s in R_e if S[s]['c'] == 0)
    rel = {s: (S[s]['hw'] / abs(S[s]['c'])) for s in R_e if S[s]['c'] != 0}
    out['zero_centre'] = zero
    if zero:
        out['largest_band'] = dict(status='inapplicable_zero_centre')
        ev = {s: (rel[s] if s in rel else S[s]['hw']) for s in R_e}
        out['largest_band_evaldefs'] = dict(choice=sorted(R_e, key=lambda s: (-ev[s], s))[0],
                                            flagged=[s for s in zero])
        out['greedy_order'] = None
    else:
        order = sorted(R_e, key=lambda s: (-rel[s], s))
        out['largest_band'] = dict(status='ok', choice=order[0])
        out['largest_band_evaldefs'] = dict(choice=order[0], flagged=[])
        out['greedy_order'] = order
    out['rel_band'] = rel
    out['contrib_order'] = sorted(R_e, key=lambda s: (-av[s], s))   # A5 greedy_contrib: a_e(s) desc, ties by name
    # ---------------- arm 1 secondary: smallest certified cut on s* alone (each tied s*)
    sec = []
    for s in out['causa']:
        if s not in srcs:
            sec.append(dict(source=s, status='not_in_r_hat')); continue
        if a6 is not None:                                # A6: the same program, scaled remainder
            sec.append(secondary_scaled(rec, a6, links, s)); continue
        if a8 is not None:                                # A8: the same program, shaped remainder
            sec.append(secondary_shaped(rec, a8, shape, s)); continue
        lo = {x: (0.0 if x == s else 1.0) for x in srcs}
        kk, val, nlp, st, cand = solve_certified(a, srcs, lo, [s])
        if st not in ('ok', 'no_certificate'):
            sec.append(dict(source=s, status='none', lps=nlp)); continue
        if kk is None:
            sec.append(dict(source=s, status='no_certificate', lps=nlp))
        else:
            d = dict(source=s, status='ok', k={s: kk[s]}, lps=nlp, candidate=cand,
                     rhat_cert=float(val) / 2 if a.kind == 'mag' else float(Fr(rec['sys']['c']) + val))
            prop1_ii(rec, d, a.lam)                       # A4d (pre-registered 6798a2e): the secondary is gated too
            for key in ('k', 'k_failed_prop1'):
                if key in d:
                    d[key] = d[key][s]                    # back to the scalar k the batch reads
            sec.append(d)
    out['causa_secondary'] = sec
    out['models'] = {s: S[s]['model'] for s in R_e}
    return out


def main(info, planf, tasksf, mode='scaled'):
    global MODE
    assert mode in ('scaled', 'fixed', 'shaped'), mode
    MODE = mode
    tasks = {t['id']: t for t in json.load(open(tasksf))}
    plans = []
    for line in open(info, encoding='utf-8'):
        if line.startswith('#'):
            continue
        rec = json.loads(line)
        plans.append(plan_task(rec, tasks[rec['task']]))
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'eval', 'common'))
    from prov import stamp_line
    st = stamp_line([info], 'eval_fix/phase3_build/p3_plan.py')[len('# provenance '):].strip()
    hdr = {'provenance': st, 'tasks': plans}
    if mode != 'fixed':
        hdr = {'provenance': st, 'remainder_mode': mode, 'tasks': plans}   # A6
    json.dump(hdr, open(planf, 'w'), indent=1)   # JSON form H
    print('planned %d tasks (remainder mode %s)' % (len(plans), mode))


if __name__ == '__main__':
    main(*sys.argv[1:5])
