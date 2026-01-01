"""Phase 2 fixtures P01-P11: writes the scenario files and EXPECTED.json.

Hand derivation in exact rational arithmetic (fractions.Fraction). No LP, no
MMSCORE or oracle code, and no implementation of the Phase-2 module is used.
Every value below is the closed-form result of substituting the equations by
hand (DESIGN.md §5 gives the derivation per fixture); this script only does the
arithmetic and the independent sample checks of the tight nonlinear values.

    python derive.py      (writes P*.json and EXPECTED.json next to this file)
"""
import json
import os
import random
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20260930
N_SAMPLES = 200_000


def num(x):
    x = F(x)
    return int(x) if x.denominator == 1 else float(x)


# ---------------------------------------------------------------- scenario builders
def band(sym, c, G, A=None, b=None, cat="parametric"):
    G = [F(g) for g in G]
    A = A if A is not None else [[0] * len(G)]
    b = b if b is not None else [0] * len(A)
    return {"id": "e_" + sym, "name": sym, "symbol": sym, "unit": "-",
            "classification": {"uncertainty_category": cat, "source_domain": "fixture"},
            "uncertainty": {"type": "interval", "source": "Phase-2 hand fixture",
                            "zonotope": {"type": "constrained_zonotope", "center": num(c),
                                         "G": [num(g) for g in G], "A": A, "b": b}}}


def fixed(sym, v):
    return {"id": "e_" + sym, "name": sym, "symbol": sym, "unit": "-",
            "fixed_value": num(v),
            "classification": {"uncertainty_category": "fixed", "source_domain": "fixture"}}


def bare(sym):
    """No band, no value (neither field)."""
    return {"id": "e_" + sym, "name": sym, "symbol": sym, "unit": "-",
            "classification": {"uncertainty_category": "derived", "source_domain": "fixture"}}


def affine(rid, target, terms, offset, expr):
    """One equation, one relation per input slot; the offset sits on the first slot."""
    out = []
    for k, (src, coeff) in enumerate(terms):
        out.append({"id": f"{rid}{k + 1}", "from_element_id": "e_" + src,
                    "to_element_id": "e_" + target, "operator": "affine",
                    "upr_type": "parametric", "expression": expr,
                    "affine_coeff": [num(coeff)], "affine_offset": num(offset if k == 0 else 0),
                    "description": "Phase-2 fixture"})
    return out


def nonlin(rid, target, inputs, expr):
    """Expression only, no coefficient fields (CoCoME / MSL convention)."""
    return [{"id": f"{rid}{k + 1}", "from_element_id": "e_" + src,
             "to_element_id": "e_" + target, "operator": "parametric",
             "upr_type": "parametric", "expression": expr,
             "description": "Phase-2 fixture"} for k, src in enumerate(inputs)]


def rule_edge(rid, bounded, bound, op):
    return [{"id": rid, "from_element_id": "e_" + bounded, "to_element_id": "e_" + bound,
             "operator": op, "upr_type": "constraint_based",
             "expression": f"{bounded} {op} {bound}", "description": "Phase-2 fixture rule edge"}]


def scenario(fid, desc, elements, relations, correlations=None):
    s = {"scenario_id": fid, "name": fid, "description": desc,
         "models": [{"id": "M", "name": "M", "elements": elements}],
         "consistency_relations": relations}
    if correlations:
        s["correlations"] = correlations
    return [s]


def iv(c, h):
    return [num(F(c) - F(h)), num(F(c) + F(h))]


EXPECTED = {}
SCEN = {}


def ok(D=None, B=None, **extra):
    """An element expectation. D/B are [lo, hi] or a status string."""
    e = {}
    if D is not None:
        e["D"] = D
    if B is not None:
        e["B"] = B
    e.update(extra)
    return e


# ---------------------------------------------------------------- P01 free intermediates
# x in [0,2], y in [0,2]; m = x - 0.5 y + 1 (declared band [1.4,1.6], an estimate);
# e = 3 m - 2 (band [0,10]).
# D_m = 1.5 +- 1.5; D_e = 3*1.5 - 2 +- 3*1.5 = 2.5 +- 4.5; B_e = [0,10] n [-2,7] = [0,7].
# Old reading (m clipped to its band): D_e = 3*[1.4,1.6] - 2 = [2.2,2.8].
SCEN["P01_free_intermediate"] = scenario(
    "P01_free_intermediate",
    "Intermediate m's declared band [1.4,1.6] must not enter D_e (12.1: intermediates are free).",
    [band("x", 1, [1]), band("y", 1, [1]),
     band("m", F("1.5"), [F("0.1")], cat="derived"), band("e", 5, [5], cat="derived")],
    affine("A", "m", [("x", 1), ("y", F("-0.5"))], 1, "m = x - 0.5*y + 1")
    + affine("B", "e", [("m", 3)], -2, "e = 3*m - 2"))
EXPECTED["P01_free_intermediate"] = {
    "rule": "12.1 intermediates are free variables; their declared bands do not enter D_e",
    "elements": {
        "m": ok(D=iv(F("1.5"), F("1.5")), B=[num(F("1.4")), num(F("1.6"))]),
        "e": ok(D=iv(F("2.5"), F("4.5")), B=[0, 7]),
    },
    "must_not": {"e.D": [num(F("2.2")), num(F("2.8"))]},
}

# ---------------------------------------------------------------- P02 source (A,b) rows
# s = 10 + 2 xi1 + 0.8 xi2 with xi1 + xi2 = 0 -> s = 10 + 1.2 xi1 -> [8.8, 11.2]
# (dropping the row: [7.2, 12.8]). t in [-1,1].
# e = 3 s + t - 30: centre 0, hw 3*1.2 + 1 = 4.6. (Without the row: 3*2.8 + 1 = 9.4.)
# L_e = 0 + 3 z1 + 1 z2 with z1 + z2 = 0 -> 2 z1 -> [-2,2] (hull [-4,4]).
# B_e = [-2,2] n [-4.6,4.6] = [-2,2].
SCEN["P02_source_Ab_rows"] = scenario(
    "P02_source_Ab_rows",
    "Root s declares G=[2,0.8] with xi1+xi2=0: its set is 10 +- 1.2, not 10 +- 2.8. "
    "e's own band also carries an A row.",
    [band("s", 10, [2, F("0.8")], A=[[1, 1]], b=[0]), band("t", 0, [1]),
     band("e", 0, [3, 1], A=[[1, 1]], b=[0], cat="derived")],
    affine("A", "e", [("s", 3), ("t", 1)], -30, "e = 3*s + t - 30"))
EXPECTED["P02_source_Ab_rows"] = {
    "rule": "12.1 source sets include their own (A,b) rows; L_e includes e's own (A,b)",
    "elements": {
        "s": ok(D=iv(10, F("1.2")), B=iv(10, F("1.2"))),
        "e": ok(D=iv(0, F("4.6")), B=[-2, 2]),
    },
    "must_not": {"s.D": iv(10, F("2.8")), "e.D": iv(0, F("9.4")), "e.B": [-4, 4]},
}

# ---------------------------------------------------------------- P03 joint equations
# x, y in [-1,1]. e has two determinations: e = x + y + 1 and e = x - y + 1.
# Jointly (one xi): x + y + 1 = x - y + 1 -> y = 0 -> e = x + 1 in [0,2].
# Intersecting separately computed ranges: [-1,3] n [-1,3] = [-1,3].
# f = y + e (descendant): its closure carries both equations of e jointly -> y = 0,
# f = x + 1 in [0,2]. Using only e's first equation: f = x + 2y + 1 in [-2,4].
SCEN["P03_joint_equations"] = scenario(
    "P03_joint_equations",
    "e has two equations; imposed jointly they pin y = 0 inside e's and f's closures.",
    [band("x", 0, [1]), band("y", 0, [1]),
     band("e", 1, [5], cat="derived"), band("f", 1, [10], cat="derived")],
    affine("P", "e", [("x", 1), ("y", 1)], 1, "e = x + y + 1")
    + affine("Q", "e", [("x", 1), ("y", -1)], 1, "e = x - y + 1")
    + affine("R", "f", [("y", 1), ("e", 1)], 0, "f = y + e"))
EXPECTED["P03_joint_equations"] = {
    "rule": "12.1 several equations for e are imposed jointly on one xi",
    "elements": {
        "e": ok(D=[0, 2], B=[0, 2]),
        "f": ok(D=[0, 2], B=[0, 2]),
        "y": ok(D=[-1, 1], B=[-1, 1]),
    },
    "must_not": {"e.D": [-1, 3], "f.D": [-2, 4]},
    "note": "y's own state is its declared set: the pinning y = 0 holds inside e's and f's "
            "systems only (ancestor closure), not in y's.",
}

# ---------------------------------------------------------------- P04 correlated sources
# s1, s2, s3 in [-1,1]; C1 {s1,s2} rho 0.5 sign -1; C2 {s2,s3} rho 0.5 sign +1 (11.1).
# s1 = .5 p1 + .5 a1 ; s2 = 0*p2 + .5 a2 + .5 b2 ; s3 = .5 p3 + .5 b3 ;
# rows a1 + a2 = 0 (C1, sign -1), b2 - b3 = 0 (C2, sign +1).
# e = s1 + s2 = .5 p1 + .5 b2 (a1, a2 cancel)          -> [-1, 1]  (independent: [-2,2])
# g = s1 - s2 = .5 p1 + a1 - .5 b2                     -> [-2, 2]
# h = s1 + s3 = .5 p1 + .5 a1 + .5 p3 + .5 b3; a1 = -a2 and b3 = b2 are different
#     columns, so all four are free                    -> [-2, 2]
# k = s2 + s3 = .5 a2 + b2 + .5 p3                     -> [-2, 2]
# Marginals: s1, s2, s3 each [-1,1] (11.1 marginal preservation).
cor = [{"id": "C1", "sources": ["s1", "s2"], "rho": 0.5, "sign": -1},
       {"id": "C2", "sources": ["s2", "s3"], "rho": 0.5, "sign": 1}]
SCEN["P04_correlated_sources"] = scenario(
    "P04_correlated_sources",
    "Two declared correlations sharing s2 (sum rho = 1, allowed by 11.2).",
    [band("s1", 0, [1]), band("s2", 0, [1]), band("s3", 0, [1])]
    + [band(n, 0, [10], cat="derived") for n in ("e", "g", "h", "k")],
    affine("E", "e", [("s1", 1), ("s2", 1)], 0, "e = s1 + s2")
    + affine("G", "g", [("s1", 1), ("s2", -1)], 0, "g = s1 - s2")
    + affine("H", "h", [("s1", 1), ("s3", 1)], 0, "h = s1 + s3")
    + affine("K", "k", [("s2", 1), ("s3", 1)], 0, "k = s2 + s3"),
    cor)
EXPECTED["P04_correlated_sources"] = {
    "rule": "12.1 / 12.7 declared correlations belong to the joint system, closed transitively",
    "elements": {
        "s1": ok(D=[-1, 1]), "s2": ok(D=[-1, 1]), "s3": ok(D=[-1, 1]),
        "e": ok(D=[-1, 1], B=[-1, 1]),
        "g": ok(D=[-2, 2], B=[-2, 2]),
        "h": ok(D=[-2, 2], B=[-2, 2]),
        "k": ok(D=[-2, 2], B=[-2, 2]),
    },
    "must_not": {"e.D": [-2, 2]},
    "closure": {"h": "C1 and C2 both admitted (transitively via s2); D_h unchanged by them"},
}

# ---------------------------------------------------------------- P05 own band only in B_e
# x in [0,4], y in [0,2]; e = x + y, L_e = [2.5,3.5] (narrower than D_e = [0,6]).
# f = e - y (descendant of e): e is an intermediate for f, so L_e does not enter:
# f = x in [0,4]. (Old reading, e clipped to L_e inside f's system: x + y in [2.5,3.5]
# with y in [0,2] gives x in [0.5,3.5], so D_f = [0.5,3.5].)
# d = x + 10, L_d = [0,1]: D_d = [10,14], B_d empty.
SCEN["P05_own_band_only_in_B"] = scenario(
    "P05_own_band_only_in_B",
    "e's band [2.5,3.5] is narrower than D_e; it enters B_e only, never D_e or a descendant.",
    [band("x", 2, [2]), band("y", 1, [1]),
     band("e", 3, [F("0.5")], cat="derived"), band("f", 2, [10], cat="derived"),
     band("d", F("0.5"), [F("0.5")], cat="derived")],
    affine("A", "e", [("x", 1), ("y", 1)], 0, "e = x + y")
    + affine("B", "f", [("e", 1), ("y", -1)], 0, "f = e - y")
    + affine("C", "d", [("x", 1)], 10, "d = x + 10"))
EXPECTED["P05_own_band_only_in_B"] = {
    "rule": "12.1 e's own declared band enters only B_e = L_e n D_e; rho_e = hw(B_e)",
    "elements": {
        "e": ok(D=[0, 6], B=[num(F("2.5")), num(F("3.5"))], r_e=3, rho_e=num(F("0.5"))),
        "f": ok(D=[0, 4], B=[0, 4]),
        "d": ok(D=[10, 14], B="empty", rho_e="undefined"),
    },
    "must_not": {"f.D": [num(F("0.5")), num(F("3.5"))], "e.D": [num(F("2.5")), num(F("3.5"))]},
}

# ---------------------------------------------------------------- P06 closure: rule edges, non-ancestors
# s1, s2 in [-1,1]; x = s1 + s2 (band [-10,10]); y = 2 x (band [-0.5,0.5], a DESCENDANT);
# rule edges x <= x_max (fixed 1) and y >= y_min (fixed -1).
# D_x = [-2,2]: neither y's band nor either rule edge enters (12.2, 12.3).
# D_y = [-4,4], B_y = [-0.5,0.5].
SCEN["P06_ancestor_closure"] = scenario(
    "P06_ancestor_closure",
    "A descendant's tight band and two rule edges must not narrow D_x.",
    [band("s1", 0, [1]), band("s2", 0, [1]),
     band("x", 0, [10], cat="derived"), band("y", 0, [F("0.5")], cat="derived"),
     fixed("x_max", 1), fixed("y_min", -1)],
    affine("A", "x", [("s1", 1), ("s2", 1)], 0, "x = s1 + s2")
    + affine("B", "y", [("x", 2)], 0, "y = 2*x")
    + rule_edge("CR1", "x", "x_max", "<=") + rule_edge("CR2", "y", "y_min", ">="))
EXPECTED["P06_ancestor_closure"] = {
    "rule": "12.2 ancestor closure (no descendant or non-ancestor set) and 12.3 rule edges excluded",
    "elements": {
        "x": ok(D=[-2, 2], B=[-2, 2]),
        "y": ok(D=[-4, 4], B=[num(F("-0.5")), num(F("0.5"))]),
        # AMENDED 2026-10-01 (user decision OQ-3/4, before any code ran): a spec
        # bound passes r, rho and a(s) through from the bounded quantity, so
        # x_max reads x's state, not its own fixed value.
        "x_max": ok(D=[-2, 2], B=[-2, 2], status="spec_bound pass-through of x"),
    },
    "must_not": {"x.D": [num(F("-0.25")), num(F("0.25"))]},
}

# ---------------------------------------------------------------- P07 bilinear, symmetric exact remainder
# a in [1.5,2.5] (c 2, h .5), b in [2,4] (c 3, h 1); v = a*b.
# Taylor order 1 at the hull centre (2,3): v = 6 + 3(a-2) + 2(b-3) + R,
# R = (a-2)(b-3) in [-0.5, 0.5] exactly (attained at corners). shift 0, r_v = 0.5.
# D_v = 6 +- (3*.5 + 2*1 + .5) = [2, 10]. Exact image of a*b: [3, 10].
# w = v - 3a (affine): w = 6 + 3da + 2db + .5 xi_v - 6 - 3da = 2 db + .5 xi_v -> [-2.5, 2.5].
# a_w(a) = 0 (cancels exactly), a_w(b) = 2, a_w(lambda) = 0.5; r_w = 2.5 = sum.
SCEN["P07_bilinear_remainder"] = scenario(
    "P07_bilinear_remainder",
    "v = a*b: one lambda factor, exact symmetric remainder; w = v - 3a cancels a exactly.",
    [band("a", 2, [F("0.5")]), band("b", 3, [1]),
     band("v", 6, [5], cat="derived"), band("w", 0, [5], cat="derived")],
    nonlin("N", "v", ["a", "b"], "v = a * b")
    + affine("A", "w", [("v", 1), ("a", -3)], 0, "w = v - 3*a"))
EXPECTED["P07_bilinear_remainder"] = {
    "rule": "12.1 (2nd) one factor per non-linear relation; Taylor order 1 at the hull centre; "
            "r_e includes lambda",
    "elements": {
        "v": ok(D=[2, 10], B=[2, 10], linear_part={"const": 6, "a": 3, "b": 2},
                remainder_exact=[num(F("-0.5")), num(F("0.5"))],
                remainder_required="equal to [-0.5, 0.5] under the 3.3 rule (IA of (a-2)(b-3) is exact)"),
        "w": ok(D=[num(F("-2.5")), num(F("2.5"))], a={"a": 0, "b": 2, "lambda": num(F("0.5"))}),
    },
    "samples": "every sampled true v, w inside D (seeded check in derive.py)",
}

# ---------------------------------------------------------------- P08 asymmetric remainder
# x in [0.5,1.5] (c 1, h .5); v = x^2 = 1 + 2(x-1) + (x-1)^2, R in [0, 0.25] exactly.
# Asymmetric rule: shift 0.125, factor 0.125: D_v = 1.125 +- (1 + 0.125) = [0, 2.25].
# Symmetric rule (forbidden): 1 +- 1.25 = [-0.25, 2.25]. Exact image [0.25, 2.25].
# Any rigorous [lo,hi] with [0,0.25] c [lo,hi] c [-0.25,0.25] is admissible;
# then D_v = 1 + (lo+hi)/2 +- (1 + (hi-lo)/2)  (checked as a formula).
SCEN["P08_asymmetric_remainder"] = scenario(
    "P08_asymmetric_remainder",
    "v = x^2: remainder [0,0.25] is a centre shift 0.125 plus one factor 0.125.",
    [band("x", 1, [F("0.5")]), band("v", 1, [5], cat="derived")],
    nonlin("N", "v", ["x"], "v = x^2"))
EXPECTED["P08_asymmetric_remainder"] = {
    "rule": "12.1 (2nd) asymmetric remainder = centre shift (lo+hi)/2 plus one factor (hi-lo)/2",
    "elements": {
        "v": ok(D_tight=[0, num(F("2.25"))], linear_part={"const": 1, "x": 2},
                remainder_true=[0, num(F("0.25"))],
                remainder_admissible_outer=[num(F("-0.25")), num(F("0.25"))],
                D_formula="1 + (lo+hi)/2 +- (1 + (hi-lo)/2)"),
    },
    "must_not": {"v.D (symmetric rule, if [lo,hi]=[0,0.25])": [num(F("-0.25")), num(F("2.25"))]},
    "unit_check": {"input": [0, num(F("0.25"))], "shift": num(F("0.125")), "factor": num(F("0.125"))},
}

# ---------------------------------------------------------------- P09 nonlinear chain, two factors
# x in [1.5,2.5], y in [2,4]; u = x*y (as P07: D_u = [2,10], R_u = [-0.5,0.5]);
# v = u^2 over the hull of D_u = [2,10] (INCLUDING lambda_u; without it [2.5,9.5]):
#   centre 6, h 4: v = 36 + 12(u-6) + (u-6)^2, R_v in [0,16]: shift 8, factor 8.
#   u - 6 = 3 dx + 2 dy + .5 xi_u  ->  v = 44 + 36 dx + 24 dy + 6 xi_u + 8 xi_v
#   hw_v = 36*.5 + 24*1 + 6 + 8 = 56  ->  D_v = [-12, 100]. Exact image of (xy)^2: [9, 100].
# w = v - 12 u (affine): w = 36 + 8 + 12(u-6) + 8 xi_v - 12 u = -28 + 8 xi_v -> [-36, -20]
#   (= the exact range of (u-6)^2 - 36 over u in [3,10]).
# General, for an admissible R_v = [lo,hi]:
#   D_v = 36 + (lo+hi)/2 +- (48 + (hi-lo)/2)  [ERRATUM E1: was 48 + 6];  D_w = -36 + (lo+hi)/2 +- (hi-lo)/2.
SCEN["P09_nonlinear_chain"] = scenario(
    "P09_nonlinear_chain",
    "u = x*y then v = u^2: two lambda factors; v's input hull includes lambda_u (topological order).",
    [band("x", 2, [F("0.5")]), band("y", 3, [1]),
     band("u", 6, [5], cat="derived"), band("v", 40, [80], cat="derived"),
     band("w", -28, [20], cat="derived")],
    nonlin("N", "u", ["x", "y"], "u = x * y")
    + nonlin("M", "v", ["u"], "v = u^2")
    + affine("A", "w", [("v", 1), ("u", -12)], 0, "w = v - 12*u"))
EXPECTED["P09_nonlinear_chain"] = {
    "rule": "12.1 (2nd) input hull over D sets in topological order; upstream lambda enters it",
    "elements": {
        "u": ok(D=[2, 10], remainder_exact=[num(F("-0.5")), num(F("0.5"))]),
        "v": ok(D_tight=[-12, 100], input_hull={"u": [2, 10]},
                remainder_true=[0, 16], remainder_admissible_outer=[-16, 16],
                # ERRATUM E1 (2026-10-01, user decision): was "54 + (hi-lo)/2".
                # The fixture's own pre-code derivation above gives the linear
                # half-width 36*.5 + 24*1 + 6 = 48 (hw_v = 18 + 24 + 6 + 8 = 56 =
                # 48 + factor 8); 54 counted lambda_u's 6 twice.
                D_formula="36 + (lo+hi)/2 +- (48 + (hi-lo)/2)"),
        "w": ok(D_tight=[-36, -20], D_formula="-36 + (lo+hi)/2 +- (hi-lo)/2",
                a_tight={"x": 0, "y": 0, "lambda_u": 0, "lambda_v": 8}),
    },
    "must_not": {"v.input_hull.u (lambda_u omitted)": [num(F("2.5")), num(F("9.5"))]},
}

# ---------------------------------------------------------------- P10 symbolic affinity, no screen, no zeroing
# (a) v1 = x + x^4 - x^2, x in [-1,1]: g'(0) = 1, g(+-1) = +-1 = the linear part at both
#     corners, so a corner screen calls it affine. R = x^4 - x^2 in [-1/4, 0] (min at
#     x^2 = 1/2). Tight D_v1 = -1/8 +- (1 + 1/8) = [-1.25, 1]. True min of g below -1
#     (computed below), so r = 0 would be unsound.
# (b) v2 = (x + 1)^2 - x^2 - 2*x: symbolically the constant 1 -> affine, r = 0, D = [1,1].
# (c) v3 = p*q, p, q in 1 +- 1e-6: R = dp dq in [-1e-12, 1e-12] exactly; must NOT be
#     zeroed. D_v3 = 1 +- (2e-6 + 1e-12).
# (d) v4 = x * k, k a fixed-value root 3: the input hull of k has width 0, so R = 0 by
#     computation. D_v4 = [-3, 3].
SCEN["P10_symbolic_affine_no_zeroing"] = scenario(
    "P10_symbolic_affine_no_zeroing",
    "Corner-exact non-affine g; symbolically affine text; a 1e-12 remainder; a degenerate input.",
    [band("x", 0, [1]), band("p", 1, [F("1e-6")]), band("q", 1, [F("1e-6")]), fixed("k", 3)]
    + [band(n, 0, [10], cat="derived") for n in ("v1", "v2", "v3", "v4")],
    nonlin("N", "v1", ["x"], "v1 = x + x^4 - x^2")
    + nonlin("S", "v2", ["x"], "v2 = (x + 1)^2 - x^2 - 2*x")
    + nonlin("T", "v3", ["p", "q"], "v3 = p * q")
    + nonlin("K", "v4", ["x", "k"], "v4 = x * k"))


def g1(x):
    return x + x ** 4 - x ** 2


# true minimum of g1 on [-1,1]: g1' = 1 + 4x^3 - 2x = 0 has one root in (-1,-0.8); bisection in rationals
lo_, hi_ = F(-1), F(-8, 10)
for _ in range(80):
    mid = (lo_ + hi_) / 2
    if (1 + 4 * mid ** 3 - 2 * mid) > 0:     # g1' < 0 at -1, > 0 at -0.8
        hi_ = mid
    else:
        lo_ = mid
g1min = float(g1((lo_ + hi_) / 2))
EXPECTED["P10_symbolic_affine_no_zeroing"] = {
    "rule": "12.1 (2nd) r_v = 0 only if affine, checked symbolically; no corner screen; "
            "no zeroing of small remainders; degenerate box gives a computed 0",
    "elements": {
        "v1": ok(D_tight=[num(F("-1.25")), 1], remainder_true=[num(F("-0.25")), 0],
                 remainder_admissible_outer=[-1, 1], true_min=g1min,
                 D_formula="(lo+hi)/2 +- (1 + (hi-lo)/2)"),
        "v2": ok(D=[1, 1], remainder_exact=[0, 0], classified="affine (symbolic)"),
        "v3": ok(D=iv(1, F("2e-6") + F("1e-12")), remainder_exact=[-1e-12, 1e-12]),
        "v4": ok(D=[-3, 3], remainder_exact=[0, 0]),
    },
    # AMENDMENT (2026-10-01, user decision): the must_not "v3.D (clamped)" =
    # 1 +- 2e-6 is dropped as ill-posed: the correct value differs from it by
    # ~2e-12, below the PREREG 3 tolerance, so no correct implementation can
    # satisfy it. The kept check is v3's remainder_exact [-1e-12, 1e-12].
    "must_not": {"v1.D (corner screen, r=0)": [-1, 1]},
}

# ---------------------------------------------------------------- P11 undefined, refusal
SCEN["P11_undefined_and_refusal"] = scenario(
    "P11_undefined_and_refusal",
    "OD2: every reading here is undefined or a valid zero; none may be a number by default.",
    [band("s", 0, [1]), band("t", 0, [1]), fixed("k", 2)]
    + [band(z, 0, [10], cat="derived") for z in ("a", "b", "c", "g1", "g2", "g3", "h")],
    affine("A", "a", [("b", 1), ("s", 1)], 0, "a = b + s")
    + affine("B", "b", [("a", 1), ("t", 1)], 0, "b = a + t")
    + affine("C", "c", [("a", 1)], 0, "c = a")
    + [{"id": "U1", "from_element_id": "e_s", "to_element_id": "e_g1", "operator": "=",
        "upr_type": "parametric", "expression": "g1 = 0.5 * 15 + 1",
        "description": "input not mentioned, no coefficient (DeltaIoT A7 shape)"}]
    + nonlin("Z", "g2", ["s"], "g2 = s * zeta")
    + nonlin("R", "g3", ["s"], "g3 = 1 / s")
    + affine("H", "h", [("g3", 1)], 0, "h = g3"))
EXPECTED["P11_undefined_and_refusal"] = {
    "rule": "12.5 cycles refused; OD2 / proposed 12.8 definedness; never a number for undefined",
    "elements": {
        "a": ok(D="undefined:cycle", B="undefined:cycle"),
        "b": ok(D="undefined:cycle", B="undefined:cycle"),
        "c": ok(D="undefined:cycle", B="undefined:cycle"),
        "g1": ok(D="undefined:unknown_gain (OQ-5)", B="undefined:unknown_gain"),
        "g2": ok(D="undefined:unresolved_name", B="undefined:unresolved_name"),
        # AMENDMENT (2026-10-01, user decision): either reason code is accepted
        # for a hull containing a pole (CORA throws there; its message is
        # reported, error texts are not mapped to codes).
        "g3": ok(D="undefined:remainder_failed|remainder_unbounded",
                 B="undefined:remainder_failed|remainder_unbounded"),
        # AMENDMENT (2026-10-01): aligned with DESIGN.md 5, P11 table, which
        # gives undefined:upstream_undefined:g3; EXPECTED.json had said
        # "remainder_unbounded (upstream g3)".
        "h": ok(D="undefined:upstream_undefined:g3", B="undefined"),
        "k": ok(D=[2, 2], B=[2, 2], status="fixed_root (see OQ-3)"),
        "s": ok(D=[-1, 1], B=[-1, 1], status="root (see OQ-3)"),
    },
}


# ---------------------------------------------------------------- P11b missing value
# AMENDED 2026-10-01 (before any code ran): an element with neither band nor
# value was in P11. load_mms_scenario refuses the WHOLE scenario for it
# (load_mms_scenario:MissingUncertainty, src/dataprep/load_mms_scenario.m:458-460),
# so it cannot reach the module inside P11. It is its own fixture: the expected
# outcome is that refusal (no element of the scenario gets a number).
SCEN["P11b_missing_value"] = scenario(
    "P11b_missing_value",
    "n has neither band nor value: the loader refuses the scenario (OD2: never a number).",
    [band("s", 0, [1]), bare("n"), band("m", 0, [5], cat="derived")],
    affine("A", "m", [("s", 1), ("n", 1)], 0, "m = s + n"))
EXPECTED["P11b_missing_value"] = {
    "rule": "decision OQ-3/4: a missing value is undefined",
    "expected_load": "error load_mms_scenario:MissingUncertainty (scenario refused)",
    "elements": {},
}


# ---------------------------------------------------------------- P12-P16: L_e from value limits (OQ-12)
# User decision 2026-10-01 (SEMANTICS text pending approval): L_e is the set allowed
# by the value limits declared on e (spec-bound rule edges e <= b / e >= b; a
# one-sided limit is a half-line; several are intersected). A derived band is
# never L_e. No limit -> rho_e undefined (no_specification). Empty B_e -> rho_e
# undefined (empty_retained). Pass-through unchanged: a bound reads e's readings.
# Common setting: x in [0,4], y in [0,2], e = x + y, so D_e = [0, 6], r_e = 3;
# e declares a DERIVED band [2.5, 3.5], which must not be used (it would give
# rho = 0.5).
def _vl(fid, desc, limits):
    els = [band("x", 2, [2]), band("y", 1, [1]), band("e", 3, [F("0.5")], cat="derived")]
    rels = affine("A", "e", [("x", 1), ("y", 1)], 0, "e = x + y")
    for k, (op, name, v) in enumerate(limits):
        els.append(fixed(name, v))
        rels += rule_edge("CR%d" % (k + 1), "e", name, op)
    return scenario(fid, desc, els, rels)


SCEN["P12_limit_cuts_D"] = _vl("P12_limit_cuts_D", "e <= e_max = 5 cuts D_e = [0,6]: B = [0,5].",
                               [("<=", "e_max", 5)])
EXPECTED["P12_limit_cuts_D"] = {
    "rule": "OQ-12: a one-sided value limit is a half-line; B_e = D_e n L_e",
    "elements": {
        "e": ok(D=[0, 6], B=[0, 5], r_e=3, rho_e=num(F("2.5"))),
        "e_max": ok(D=[0, 6], B=[0, 5], status="spec_bound pass-through of e"),
    },
    "must_not": {"e.B (derived band used)": [num(F("2.5")), num(F("3.5"))]},
}
SCEN["P13_limit_not_cutting"] = _vl("P13_limit_not_cutting", "e <= 10 does not cut D_e: B = D, rho = r.",
                                    [("<=", "e_max", 10)])
EXPECTED["P13_limit_not_cutting"] = {
    "rule": "OQ-12: a limit that does not cut D_e gives rho_e = r_e",
    "elements": {"e": ok(D=[0, 6], B=[0, 6], r_e=3, rho_e=3)},
    "must_not": {"e.B (derived band used)": [num(F("2.5")), num(F("3.5"))]},
}
SCEN["P14_limit_beyond_D"] = _vl("P14_limit_beyond_D", "e >= 7 lies beyond D_e = [0,6]: B empty.",
                                 [(">=", "e_min", 7)])
EXPECTED["P14_limit_beyond_D"] = {
    "rule": "OQ-12: an empty B_e makes rho_e undefined (empty_retained), reported as a finding",
    "elements": {"e": ok(D=[0, 6], B="empty:empty_retained", rho_e="undefined")},
}
SCEN["P15_two_limits"] = _vl("P15_two_limits", "e >= 1 and e <= 4 are intersected: B = [1,4].",
                             [(">=", "e_min", 1), ("<=", "e_max", 4)])
EXPECTED["P15_two_limits"] = {
    "rule": "OQ-12: several value limits are intersected",
    "elements": {"e": ok(D=[0, 6], B=[1, 4], rho_e=num(F("1.5")))},
}
SCEN["P16_no_limit"] = _vl("P16_no_limit", "e has no value limit (only a derived band): rho undefined.", [])
EXPECTED["P16_no_limit"] = {
    "rule": "OQ-12: no declared value limit -> rho_e undefined (no_specification)",
    "elements": {"e": ok(D=[0, 6], B="undefined:no_specification", rho_e="undefined", r_e=3)},
}


# ---------------------------------------------------------------- P17-P19: designated defining relation (SEMANTICS 12.9)
# s1, s2 in [-1,1]; v has two determining equations, v = s1 and v = s2. Jointly
# xi_1 = xi_2, D_v = [-1, 1], r_v = 1 whatever is designated (D, B, r, rho
# unaffected). v has no value limit, so rho_v is undefined (no_specification).
def _des(fid, desc, marks):
    rels = []
    for k, (src, mark) in enumerate((("s1", marks[0]), ("s2", marks[1]))):
        r = affine("D%d" % (k + 1), "v", [(src, 1)], 0, "v = %s" % src)
        if mark:
            for x in r:
                x["defining"] = True
        rels += r
    return scenario(fid, desc, [band("s1", 0, [1]), band("s2", 0, [1]), band("v", 0, [5], cat="derived")], rels)


SCEN["P17_designation_missing"] = _des("P17_designation_missing",
                                       "v = s1 and v = s2, none marked defining: contributions undefined.", (False, False))
EXPECTED["P17_designation_missing"] = {
    "rule": "12.9: several determining equations, none marked -> a_e undefined (designation_missing)",
    "elements": {"v": ok(D=[-1, 1], r_e=1, B="undefined:no_specification",
                         attribution="undefined:designation_missing")},
}
SCEN["P18_designation_declared"] = _des("P18_designation_declared",
                                        "v = s2 is marked defining: a(s2) = 1, a(s1) = 0.", (False, True))
EXPECTED["P18_designation_declared"] = {
    "rule": "12.9: the marked equation supplies the form (not the key order: 'v = s1' sorts first)",
    "elements": {"v": ok(D=[-1, 1], r_e=1, a={"s1": 0, "s2": 1, "lambda": 0})},
}
SCEN["P19_two_designations"] = _des("P19_two_designations",
                                    "both equations of v are marked defining: the scenario is refused.", (True, True))
EXPECTED["P19_two_designations"] = {
    "rule": "12.9: two marked equations for one element -> the scenario is refused",
    "expected_load": "error mmscore:state:twoDesignations (scenario refused)",
    "elements": {},
}


# ---------------------------------------------------------------- AMENDMENT OQ-12 (2026-10-01)
# User decision OQ-12 (DESIGN.md 9.2): L_e is the value-limit set (spec-bound rule
# edges), never a declared band; no limit -> rho_e undefined (no_specification),
# roots included (decision 9.2 (1)). Re-derived for P01-P07 and P11 by hand; D and
# r_e expectations are unchanged. The previous B / rho expectation of every changed
# element is kept under "B_before_OQ12" / "rho_before_OQ12" for the record.
# Only P06 declares value limits: x <= x_max = 1 and y >= y_min = -1.
#   x: D = [-2, 2], L = (-inf, 1]  ->  B = [-2, 1], rho = 1.5
#   y: D = [-4, 4], L = [-1, inf)  ->  B = [-1, 4], rho = 2.5
#   x_max, y_min: pass-through of x, y.
NOSPEC = "undefined:no_specification"
OQ12 = {
    "P01_free_intermediate": {"m": NOSPEC, "e": NOSPEC},
    "P02_source_Ab_rows": {"s": NOSPEC, "e": NOSPEC},
    "P03_joint_equations": {"e": NOSPEC, "f": NOSPEC, "y": NOSPEC},
    "P04_correlated_sources": {"e": NOSPEC, "g": NOSPEC, "h": NOSPEC, "k": NOSPEC},
    "P05_own_band_only_in_B": {"e": NOSPEC, "f": NOSPEC, "d": NOSPEC},
    "P06_ancestor_closure": {"x": [-2, 1], "y": [-1, 4], "x_max": [-2, 1], "y_min": [-1, 4]},
    "P07_bilinear_remainder": {"v": NOSPEC},
    "P11_undefined_and_refusal": {"k": NOSPEC, "s": NOSPEC},
}
OQ12_RHO = {("P06_ancestor_closure", "x"): num(F("1.5")), ("P06_ancestor_closure", "y"): num(F("2.5")),
            ("P05_own_band_only_in_B", "e"): "undefined", ("P05_own_band_only_in_B", "d"): "undefined",
            ("P01_free_intermediate", "e"): "undefined"}
for fx, els_ in OQ12.items():
    for el, newB in els_.items():
        e = EXPECTED[fx]["elements"].setdefault(el, {})
        if "B" in e:
            e["B_before_OQ12"] = e["B"]
        e["B"] = newB
        if (fx, el) in OQ12_RHO:
            if "rho_e" in e:
                e["rho_before_OQ12"] = e["rho_e"]
            e["rho_e"] = OQ12_RHO[(fx, el)]
    EXPECTED[fx]["amendment_OQ12"] = ("B re-derived under OQ-12 (L_e = value limits); "
                                      "D and r_e unchanged (DESIGN.md 9.2 (4))")
# a must-not on a band-based B that the new rule cannot produce stays (it still holds)


# ---------------------------------------------------------------- independent sample checks
def sample_checks():
    rnd = random.Random(SEED)
    out = {}
    lo = {k: float("inf") for k in ("P07.v", "P07.w", "P08.v", "P09.u", "P09.v", "P09.w", "P10.v1")}
    hi = {k: float("-inf") for k in lo}

    def upd(k, v):
        lo[k] = min(lo[k], v)
        hi[k] = max(hi[k], v)
    for _ in range(N_SAMPLES):
        a = rnd.uniform(1.5, 2.5); b = rnd.uniform(2, 4)
        upd("P07.v", a * b); upd("P07.w", a * b - 3 * a)
        x = rnd.uniform(0.5, 1.5); upd("P08.v", x * x)
        x = rnd.uniform(1.5, 2.5); y = rnd.uniform(2, 4); u = x * y
        upd("P09.u", u); upd("P09.v", u * u); upd("P09.w", u * u - 12 * u)
        x = rnd.uniform(-1, 1); upd("P10.v1", g1(x))
    tight = {"P07.v": [2, 10], "P07.w": [-2.5, 2.5], "P08.v": [0, 2.25], "P09.u": [2, 10],
             "P09.v": [-12, 100], "P09.w": [-36, -20], "P10.v1": [-1.25, 1]}
    for k in lo:
        inside = tight[k][0] <= lo[k] and hi[k] <= tight[k][1]
        out[k] = {"sampled": [lo[k], hi[k]], "tight_D": tight[k], "all_inside": inside}
        assert inside, k
    return out


if __name__ == "__main__":
    for fid, sc in SCEN.items():
        with open(os.path.join(HERE, fid + ".json"), "w", encoding="utf-8") as f:
            json.dump(sc, f, indent=1)
    EXPECTED["_sample_checks"] = {"seed": SEED, "n": N_SAMPLES, "result": sample_checks()}
    EXPECTED["_comparison_rule"] = ("|x-y| <= 1e-9*max(1,|y|) and |x-y| <= 1e-6*max(|x|,|y|) + 1e-15 "
                                    "(eval_fix/lp_scaling/PREREG.md §3)")
    with open(os.path.join(HERE, "EXPECTED.json"), "w", encoding="utf-8") as f:
        json.dump(EXPECTED, f, indent=1)
    print("wrote", len(SCEN), "fixtures; P10 v1 true min", g1min)
    for k, v in EXPECTED["_sample_checks"]["result"].items():
        print(" ", k, v)
