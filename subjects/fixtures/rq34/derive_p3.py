"""Phase 3 (RQ3) build: hand-derived fixtures, written before any strategy code
(eval_fix/phase3/EVAL_DEFINITIONS_ARM2.md, b3313b8). Writes Qxx.json (MMS
scenarios the module loads) and EXPECTED.json.

Conventions of the expectations:
  r_e' is hw(D_e) after re-propagation through mmscore.state.compute; resolved is
  r_e' <= eps in floats (no tolerance). Non-linear fixtures carry the module's
  pre-registered inflation delta = 1e-12 * (|g_c| + sum|coef| + max|rem|), so their
  values are stated with it. 'cut' = sum(1 - k_s); 'revised' = #{k_s < 1};
  'models' = #distinct models of revised sources. Bisection results are within
  2^-40 below the stated factor.
"""
import json
import os
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))


def num(x):
    x = F(x)
    return int(x) if x.denominator == 1 else float(x)


def band(sym, c, G, cat="parametric"):
    return {"id": "e_" + sym, "name": sym, "symbol": sym, "unit": "-",
            "classification": {"uncertainty_category": cat, "source_domain": "fixture"},
            "uncertainty": {"type": "interval", "source": "Phase-3 hand fixture",
                            "zonotope": {"type": "constrained_zonotope", "center": num(c),
                                         "G": [num(g) for g in G], "A": [[0] * len(G)], "b": [0]}}}


def affine(rid, target, terms, expr):
    return [{"id": f"{rid}{k + 1}", "from_element_id": "e_" + src, "to_element_id": "e_" + target,
             "operator": "affine", "upr_type": "parametric", "expression": expr,
             "affine_coeff": [num(c)], "affine_offset": 0, "description": "Phase-3 fixture"}
            for k, (src, c) in enumerate(terms)]


def nonlin(rid, target, inputs, expr):
    return [{"id": f"{rid}{k + 1}", "from_element_id": "e_" + src, "to_element_id": "e_" + target,
             "operator": "parametric", "upr_type": "parametric", "expression": expr,
             "description": "Phase-3 fixture"} for k, src in enumerate(inputs)]


def scenario(fid, models, relations, correlations=None):
    s = {"scenario_id": fid, "name": fid, "description": "Phase-3 RQ3 fixture",
         "models": [{"id": m, "name": m, "elements": els} for m, els in models],
         "consistency_relations": relations}
    if correlations:
        s["correlations"] = correlations
    return [s]


SC, EX = {}, {}
TGT = lambda n: band(n, 0, [100], cat="derived")          # a target's own band never enters D_e

# ---------------------------------------------------------------- Q01 basic, box, three models
SC["Q01_basic"] = scenario("Q01_basic",
    [("M1", [band("a", 10, [1])]), ("M2", [band("b", 1, [0.5]), band("d", 5, [1.5])]), ("M3", [TGT("e")])],
    affine("E", "e", [("a", 2), ("b", 1), ("d", 1)], "e = 2a + b + d"))
EX["Q01_basic"] = dict(element="e", eps=3, r_e=4.0, R_e=["a", "b", "d"], path=["a", "b", "d"],
    rel_band={"a": 0.1, "b": 0.5, "d": 0.3}, a_e={"a": 2.0, "b": 0.5, "d": 1.5},
    arm1={"causa": dict(choice=["a"], r=2.0, resolved=1),
          "largest_band": dict(choice=["b"], r=3.5, resolved=0),
          "affine": dict(choice=["a"], r=2.0, resolved=1),
          "causa_secondary": dict(k=0.5, r=3.0, resolved=1)},
    arm2={"causa_joint": dict(k={"a": 0.5, "b": 1, "d": 1}, rhat=3.0, r=3.0, resolved=1, cut=0.5, revised=1, models=1),
          "coef_joint": dict(k={"a": 0.5, "b": 1, "d": 1}, r=3.0, resolved=1, cut=0.5, revised=1, models=1),
          "tighten_all": dict(f=0.75, r=3.0, resolved=1, cut=0.75, revised=3, models=2),
          "exhaustive": dict(size=1, subsets=[["a"], ["d"]], props=4),
          "greedy_lb": dict(order=["b", "d", "a"], removed=["b"], last="d", k_last=F(2, 3), cut=F(4, 3), revised=2, models=1, resolved=1)},
    derivation="Box. r = 2k_a + 0.5k_b + 1.5k_d. Removal: a -> 2.0, b -> 3.5, d -> 2.5. Max sum k s.t. "
               "r <= 3: the excess 1 is cheapest on a (2 per unit cut): k_a = 0.5. Tighten-all 4f <= 3: f = 0.75 "
               "(dyadic, bisection hits it). Greedy: b (0.5) removed -> 3.5; d last: 2 + 1.5k_d <= 3, k_d = 2/3.")

# ---------------------------------------------------------------- Q02 coupling reverses the attribution choice
SC["Q02_coupling_reversal"] = scenario("Q02_coupling_reversal",
    [("M1", [band("s1", 10, [1]), band("s2", 10, [1])]), ("M2", [band("t", 1, [0.5])]), ("M3", [TGT("e")])],
    affine("E", "e", [("s1", 1), ("s2", 1), ("t", 1)], "e = s1 + s2 + t"),
    [{"id": "C1", "sources": ["s1", "s2"], "rho": 1, "sign": -1}])
EX["Q02_coupling_reversal"] = dict(element="e", eps=0.4, r_e=0.5, R_e=["s1", "s2", "t"], path=["s1", "s2", "t"],
    rel_band={"s1": 0.1, "s2": 0.1, "t": 0.5}, a_e={"s1": 1.0, "s2": 1.0, "t": 0.5},
    arm1={"causa": dict(choice=["s1", "s2"], r=1.5, resolved=0, tie="expected over {s1,s2}: r 1.5, resolved 0"),
          "largest_band": dict(choice=["t"], r=0.0, resolved=1),
          "affine": dict(choice=["s1", "s2"], r=1.5, resolved=0),
          "causa_secondary": dict(k=None, note="none: |k1 - 1| + 0.5 >= 0.5 > 0.4 for either tied s*")},
    arm2={"causa_joint": dict(k={"s1": 1, "s2": 1, "t": 0.8}, rhat=0.4, r=0.4, resolved=1, cut=0.2, revised=1, models=1),
          "coef_joint": dict(k={"s1": 0, "s2": 0, "t": 0.8}, r=0.4, resolved=1, cut=2.2, revised=3, models=2),
          "tighten_all": dict(f=0.8, r=0.4, resolved=1, cut=0.6, revised=3, models=2),
          "exhaustive": dict(size=1, subsets=[["t"]], props=4),
          "greedy_lb": dict(order=["t", "s1", "s2"], removed=[], last="t", k_last=0.8, cut=0.2, revised=1, models=1, resolved=1)},
    derivation="rho 1, sign -1: s1 = a1, s2 = a2, a1 + a2 = 0, so e = t and r_e = 0.5 > 0.4. a_e(s1) = a_e(s2) = 1 "
               "(masked over Xi) > a_e(t) = 0.5, but removing s1 (or s2) breaks the cancellation: r = 1 + 0.5 = 1.5. "
               "r_hat(k) = |k1 - k2| + 0.5k_t: CAUSA-joint k = (1, 1, 0.8). Coefficient-joint ignores the row: "
               "k1 + k2 + 0.5k_t <= 0.4 forces k1 = k2 = 0, k_t = 0.8. Tighten-all: r(f) = 0.5f, f = 0.8. Greedy: "
               "t first, removing it meets the bound; t is the last, bisected to 0.8.")

# ---------------------------------------------------------------- Q03 a source reachable only through a coupling row
SC["Q03_coupling_only_source"] = scenario("Q03_coupling_only_source",
    [("M1", [band("s1", 3, [1])]), ("M2", [band("s2", 4, [1]), band("s3", 5, [1])]), ("M3", [TGT("e")])],
    affine("E", "e", [("s1", 1), ("s2", 1)], "e = s1 + s2"),
    [{"id": "C2", "sources": ["s2", "s3"], "rho": 0.5, "sign": 1}])
EX["Q03_coupling_only_source"] = dict(element="e", eps=1.5, r_e=2.0, R_e=["s1", "s2", "s3"], path=["s1", "s2"],
    coupling_only=["s3"], rel_band={"s1": F(1, 3), "s2": 0.25, "s3": 0.2}, a_e={"s1": 1.0, "s2": 1.0, "s3": 0.0},
    arm1={"causa": dict(choice=["s1", "s2"], r=1.0, resolved=1, tie="expected: r 1.0, resolved 1"),
          "largest_band": dict(choice=["s1"], r=1.0, resolved=1),
          "affine": dict(choice=["s1", "s2"], r=1.0, resolved=1),
          "causa_secondary": dict(k=0.5, r=1.5, resolved=1)},
    arm2={"causa_joint": dict(sum_k=2.5, k_s3=1, rhat=1.5, r=1.5, resolved=1, cut=0.5),
          "coef_joint": dict(sum_k=2.5, k_s3=1, r=1.5, resolved=1, cut=0.5),
          "tighten_all": dict(f=0.75, r=1.5, resolved=1, cut=0.75, revised=3, models=2, note="s3 scaled without effect"),
          "exhaustive": dict(size=1, subsets=[["s1"], ["s2"]], props=4),
          "greedy_lb": dict(order=["s1", "s2", "s3"], removed=[], last="s1", k_last=0.5, cut=0.5, revised=1, models=1, resolved=1)},
    derivation="s2 = 0.5p2 + 0.5b2, s3 = 0.5p3 + 0.5b3, row b2 - b3 = 0. e = s1 + s2 has g = (1 [p1], 0.5 [p2], "
               "0.5 [b2]) and the row brings b3 (s3's column) into Xi_e: R_e = {s1, s2, s3}, path {s1, s2}. r_e = 2 "
               "(b2 = b3 is free). k_s3 cannot change r_e. CAUSA-joint: k1 + k2 <= 1.5, k3 = 1 (it maximises the "
               "sum). The split of k1 and k2 is degenerate; only the sum is asserted. Tighten-all on R_e: 2f <= 1.5, "
               "f = 0.75, cut 0.75 (0.5 on the path set).")

# ---------------------------------------------------------------- Q04 zero centre (largest band inapplicable)
SC["Q04_zero_centre"] = scenario("Q04_zero_centre",
    [("M1", [band("a", 10, [1])]), ("M2", [band("b", 0, [0.5]), band("d", 5, [1.5])]), ("M3", [TGT("e")])],
    affine("E", "e", [("a", 2), ("b", 1), ("d", 1)], "e = 2a + b + d"))
EX["Q04_zero_centre"] = dict(element="e", eps=3, r_e=4.0, R_e=["a", "b", "d"],
    arm1={"largest_band": dict(status="inapplicable_zero_centre", zero_centre=["b"]),
          "largest_band_evaldefs": dict(choice=["b"], flag="rel_undefined_centre_zero", r=3.5, resolved=0),
          "causa": dict(choice=["a"], r=2.0, resolved=1)},
    arm2={"greedy_lb": dict(status="inapplicable_zero_centre"),
          "causa_joint": dict(k={"a": 0.5, "b": 1, "d": 1}, r=3.0, resolved=1)},
    derivation="Q01 with c_b = 0. User text: inapplicable, counted. EVAL_DEFINITIONS 1: b ranked by its absolute "
               "half-width 0.5 (flagged) above d (0.3) and a (0.1), so b is removed: 3.5. Other strategies as Q01.")

# ---------------------------------------------------------------- Q05 non-linear: the read-back check
SC["Q05_nonlinear_readback"] = scenario("Q05_nonlinear_readback",
    [("M1", [band("u", 2, [0.5])]), ("M2", [band("v", 3, [0.5])]), ("M3", [TGT("e")])],
    nonlin("E", "e", ["u", "v"], "e = u * v"))
d1 = 8.75e-12
EX["Q05_nonlinear_readback"] = dict(element="e", eps=1.5, r_e=2.75 + d1, R_e=["u", "v"], a_lambda=0.25 + d1,
    rel_band={"u": 0.25, "v": F(1, 6)}, a_e={"u": 1.5, "v": 1.0},
    arm1={"causa": dict(choice=["u"], r=1.0, resolved=1, note="+ inflation ~6e-12"),
          "largest_band": dict(choice=["u"], r=1.0, resolved=1),
          "affine": dict(choice=["u"], r=1.0, resolved=1),
          "causa_secondary": dict(k=(0.25 - d1) / 1.5, r=1.2916666666666667, resolved=1)},
    arm2={"causa_joint": dict(k={"u": (0.25 - d1) / 1.5, "v": 1}, rhat=1.5, r=1.2916666666666667, resolved=1,
                              readback="reported r must equal a second re-propagation (bitwise) and differ from "
                                       "rhat(k*) = 1.5 by ~0.2083"),
          "coef_joint": dict(k={"u": (0.25 - d1) / 1.5, "v": 1}, r=1.2916666666666667, resolved=1),
          "tighten_all": dict(f=0.5677643628300219, resolved=1, note="0.25f^2 + 2.5f = 1.5 (inflation shifts it ~1e-12)"),
          "exhaustive": dict(size=1, subsets=[["u"]], props=3,
                             note="removing v gives 1.5 + 7.5e-12 (inflation, M = 6 + 1.5): not resolved"),
          "greedy_lb": dict(order=["u", "v"], removed=[], last="u", k_last=F(2, 7), resolved=1,
                            note="1.75k_u + 1.0 <= 1.5 (rem 0.25k_u), minus the inflation")},
    derivation="e = uv at (2, 3): g_u = 3*0.5 = 1.5, g_v = 2*0.5 = 1.0, remainder (du)(dv) in +-0.25, inflation "
               "8.75e-12 (M = 6 + 1.5 + 1 + 0.25). r_hat holds the remainder: 1.5k_u + k_v + 0.25 <= 1.5 gives "
               "k_v = 1, k_u = 1/6. Re-propagated at k*: g_u = 0.25, g_v = 1, remainder (0.5/6)(0.5) = 0.041667, "
               "r' = 1.291667 != r_hat(k*) = 1.5. A strategy that read r_hat back would report 1.5.")

# ---------------------------------------------------------------- Q08 the exhaustive cap
SC["Q08_exhaustive_cap"] = scenario("Q08_exhaustive_cap",
    [("M%d" % (i % 3 + 1), [band("s%02d" % i, 1, [1])]) for i in range(1, 13)] + [("MT", [TGT("e")])],
    affine("E", "e", [("s%02d" % i, 1) for i in range(1, 13)], "e = sum s"))
EX["Q08_exhaustive_cap"] = dict(element="e", eps=5.5, r_e=12.0,
    arm1={"causa": dict(r=11.0, resolved=0, tie="all 12 tie"), "largest_band": dict(choice=["s01"], r=11.0, resolved=0)},
    arm2={"causa_joint": dict(sum_k=5.5, r=5.5, resolved=1, cut=6.5, note="vertex: cardinality as returned"),
          "tighten_all": dict(f=F(11, 24), resolved=1, cut=F(13, 2)),
          # user change 2026-10-01: no cap. Was: skipped_cap after sizes 0..4 (794 propagations).
          "exhaustive": dict(size=7, n_subsets=792, props=3302,
                             note="sizes 1..7 searched: 1 + 12 + 66 + 220 + 495 + 792 + 924 + 792 = 3302; every "
                                  "7-subset meets (5 left -> 5 <= 5.5), so all C(12,7) = 792 are hits"),
          "greedy_lb": dict(removed=["s01", "s02", "s03", "s04", "s05", "s06"], last="s07", k_last=0.5,
                            cut=6.5, revised=7, resolved=1)},
    derivation="12 independent unit sources, eps 5.5: at least 7 must go (5 left -> 5 <= 5.5; 6 left -> 6). "
               "Sizes 0..4 cost 1+12+66+220+495 = 794 propagations; size 5 adds 792 -> 1586 > 1024: skipped. "
               "Greedy by name (all relative bands 1): s01..s06 removed (r 6), s07 last at 0.5.")

# ---------------------------------------------------------------- Q06 CoCoME: known numbers, not re-derived here
EX["Q06_cocome"] = dict(element="RT", limit_hi=13.2, source="data/CoCoME-data/cocome_mms.json",
    arm2={"causa_joint": dict(status="undecided_architecture",
                              note="level (i) unrealizable: min upsilon_RT = 14.3689 > 13.2 under held remainders"),
          "coef_joint": dict(status="undecided_architecture", note="L1 bound >= the held one: also no witness"),
          "tighten_all": dict(f=0.317362380392296, note="COCOME_COUNTERFACTUALS.md run 8 (export 834161b)")},
    arm1={"note": "no single removal meets the limit (cocome_counterfactual run 6 table)"},
    derivation="From the unrealizability report and COCOME_COUNTERFACTUALS.md; the exhaustive and greedy outcomes "
               "are measured, not hand-derived (no expectation is stated for them).")

# ---------------------------------------------------------------- Q09 (A2, corpus-triggered): unrepresentable exact k
SC["Q09_unrepresentable_k"] = scenario("Q09_unrepresentable_k",
    [("M1", [band("a", 10, [3])]), ("M2", [band("b", 10, [1])]), ("M3", [TGT("e")])],
    affine("E", "e", [("a", 1), ("b", 1)], "e = a + b"))
EX["Q09_unrepresentable_k"] = dict(element="e", eps=3, r_e=4.0, R_e=["a", "b"],
    # re-derived for option (c) (interior target, 1e-12): cap 3(1 - 1e-12), cut (1 + 3e-12)/3, so the exact
    # target is 2/3 - 1e-12 (was 2/3; the gate's run of 02c3040 failed this one check, 276/277)
    arm2={"coef_joint": dict(status_only="ok", k_a_exact=F(2, 3) - F(1, 10**12),
                             rounding="down: largest double <= 2/3 - 1e-12",
                             resolved=1),
          "causa_joint": dict(sum_k=F(5, 3), resolved=1)},
    derivation="Box, L1 = (3, 1), cap 3: excess 1 is cut on a (largest L1): k_a = 2/3 exactly, not a double. "
               "Rounded down, 3*k_a + 1 <= 3 holds exactly. Before A2 this came out no_certificate (the corpus "
               "case: 6 of 9 coefficient-joint elements).")

# ---------------------------------------------------------------- Q10 (user, option (c)/A2): rounding down a co-deviating source RAISES r_e
SC["Q10_codeviating_rounding"] = scenario("Q10_codeviating_rounding",
    [("M1", [band("s1", 10, [3]), band("s2", 10, [1])]), ("M2", [band("t", 1, [0.5])]), ("M3", [TGT("e")])],
    affine("E", "e", [("s1", 1), ("s2", 1), ("t", 1)], "e = s1 + s2 + t"),
    [{"id": "C1", "sources": ["s1", "s2"], "rho": 1, "sign": -1}])
EX["Q10_codeviating_rounding"] = dict(element="e", eps=1.75, r_e=2.5, R_e=["s1", "s2", "t"],
    arm2={"coef_joint": dict(k={"s1": F(1, 12), "s2": 1, "t": 1}, r=1.25, resolved=1, revised=1, verified_rhat=True,
                             note="r_e = 1 - 3k1 + 0.5 on k1 < 1/3: rounding k1 DOWN raises r_e (by ulps)"),
          "causa_joint": dict(k={"s1": 0.75, "s2": 1, "t": 1}, r=1.75, resolved=1, revised=1)},
    derivation="rho 1, sign -1: s1 = 3a1, s2 = a2, a1 + a2 = 0, so e = 3k1 a1 - k2 a1 + 0.5k_t tau: "
               "r_hat = |3k1 - k2| + 0.5k_t, r_e = 2.5 > 1.75. Coefficient-joint ignores the row: L1 = (3, 1, 0.5), "
               "excess 4.5 - 1.75 = 2.75 cut on s1: k1 = 1 - 2.75/3 = 1/12 (not a double; rounded down, minus the "
               "1e-12 interior margin). Re-propagated: |3/12 - 1| + 0.5 = 1.25; decreasing k1 increases |3k1 - 1|, "
               "so the rounding raises r_e by ulps: the exact r_hat re-verification must still pass. CAUSA-joint: "
               "k2 = k_t = 1, |3k1 - 1| <= 1.25 gives k1 = 0.75 (minus the margin), r' = 1.75 - ~1.75e-12.")

for k, v in SC.items():
    json.dump(v, open(os.path.join(HERE, k + ".json"), "w"), indent=1)


def enc(x):
    if isinstance(x, F):
        return float(x)
    if isinstance(x, dict):
        return {k: enc(v) for k, v in x.items()}
    if isinstance(x, list):
        return [enc(v) for v in x]
    return x


json.dump(enc(EX), open(os.path.join(HERE, "EXPECTED.json"), "w"), indent=1)
print("wrote %d scenarios, %d expectations" % (len(SC), len(EX)))
