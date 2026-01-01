# Exact checks of the Phase-2 element state: LP certificates and Taylor-model remainders

Run 5, 2026-10-01 14:07–14:10 (lock held by pid 30448).
- Module code: `d60ee30`, with the LP export of `834161b` (**export version 834161b**).
- iFS core: 84262bf. CORA: v2025.2.0. python-flint: 0.9.0.

The counts below are **not comparable** with earlier runs: run 3 exported only the D_e LPs, and this
run also exports the masked attribution LPs.

There are **two checks with two scopes**. python-flint (Arb) is used **only** for the remainders.

| check | covers | arithmetic | inflation |
|---|---|---|---|
| **A. LP certificates** (`certify.py` → `tools/lp_certificate.py`) | every exported LP | exact rationals (Python `fractions`) on the float instance; bounds rounded outward to the neighbouring float | none |
| **B. Remainder bounds** (`flint_remainder.py`) | every non-linear relation's Taylor-model remainder | python-flint / Arb, 128-bit balls, branch and bound | τ = 1e-12 relative, applied by the module to every CORA remainder before it is checked (pre-registered, `DESIGN.md` §7.4) |

No tolerance or inflation was changed for this run.

## A. LP certificates

**What is checked, per LP:** `min / max g·ξ` subject to `Rξ = b`, `|ξ| ≤ 1`.
- **Upper bound** of the reported interval: `yᵀb + ‖g − Aᵀy‖₁`, with `y` the HiGHS equality duals of
  the scaled instance (both signs) or `y = 0`. The smallest valid value is used, evaluated exactly
  and rounded outward. The same is done for the minimum.
  - **Pass:** the reported upper end ≤ the certified bound and the reported lower end ≥ its
    certified bound, compared exactly. As in PREREG §3, an exceedance within the comparison
    rule also passes, and every such case is listed below.
- **Lower bound** of the reported half-width: the solver's optimal points are rebuilt exactly
  (coordinates within 1e-9 of ±1 fixed there, the rest solved in rationals) and checked exactly
  for `|ξ| ≤ 1` and `Rξ = b`. Their objective gap bounds the half-width from below.

**Coverage** (export version 834161b):

| set | D_e LPs (roots and targets) | attribution LPs (`a_e(s)`, `a_e(λ)`, masked) |
|---|---:|---:|
| fixtures (P01–P19, H4/H5, OD1, shared factor, CoCoME) | 94 | 80 |
| 27 subjects (11 v2, CoCoME, 15 UncertainTree) | 500 | 750 |
| MSL (15 files) | 338 | 522 |
| **total** | **932** | **1352** |

**Results:**

| set | LP kind | upper/lower end within the certified bound, strictly | only within the rule | fail (STOP) | lower bound of the width verified | not verified |
|---|---|---:|---:|---:|---:|---:|
| fixtures | D_e | 94 / 94 | 0 | 0 | 93 | 1 (width 0) |
| fixtures | attribution | 80 / 80 | 0 | 0 | 80 | 0 |
| subjects | D_e | 499 / 500 | 1 | 0 | 451 | 49 (width 0) |
| subjects | attribution | 749 / 749 | 1 (both ends of one LP) | 0 | 750 | 0 |
| MSL | D_e | 338 / 338 | 0 | 0 | 336 | 2 (width 0) |
| MSL | attribution | 522 / 522 | 0 | 0 | 522 | 0 |

**Failures: 0.**

**Passes only within the comparison rule**, the exact-vs-solver disagreements, all at the last bit:

| set | LP | reported | certified | excess |
|---|---|---|---|---|
| v2/robot_welding | D of `err_x`, upper end | 18.08390000000418 | 18.083900000004178 | 2.0e-15 (1.1e-16 relative) |
| v2/wind_turbine | `a_F_thrust(v_hub)`, upper end | 950.7348817423301 | 950.73488174233 | 1.0e-13 (1.05e-16 relative) |
| v2/wind_turbine | `a_F_thrust(v_hub)`, lower end | −950.7348817423301 | −950.73488174233 | 1.0e-13 (1.05e-16 relative) |

### Width-0 LPs: directed counterexample search (`zero_width.py`)

A lower-bound certificate is vacuous at width 0: it cannot tell a true zero from an
under-reported width. So every LP with reported `hi − lo = 0` was searched in exact rationals. The
search takes an exact feasible point, an exact basis of `null(R)`, and an exact feasible step along
each basis direction with `g·v ≠ 0`. Outcomes:

| set | LP kind | width-0 LPs | counterexample | proved zero (`g ⊥ null(R)`) | not applicable (no varying factor column) | no counterexample found |
|---|---|---:|---:|---:|---:|---:|
| fixtures | D_e | 2 | 0 | 1 (shared-factor `c`) | 1 (P10 `v2`, the constant 1) | 0 |
| fixtures | attribution | 2 | 0 | 2 (P03 `a_f(y)`, `lp_joint_tiny` `a_e(y)`) | 0 | 0 |
| subjects | D_e | 49 | 0 | 0 | 49 | 0 |
| subjects | attribution | 0 | — | — | — | — |
| MSL | D_e | 2 | 0 | 0 | 2 | 0 |
| MSL | attribution | 0 | — | — | — | — |

**Counterexamples: 0.** Not applicable, by reason:
- 47 UncertainTree roots declared with a zero-width set (G = [0.0]);
- 2 UncertainTree targets (`r_disc`, `p_diameter` in one scenario), 2 MSL targets
  (`currentController.k` in PartialControlledDCPM, `fGrav` in Vehicle) and P10 `v2`: the composed
  objective has no factor column with a non-zero coefficient.

The cancellation rule A2 fired on none of the width-0 elements (`n_cancelled = 0` on all), so no
zero is an artefact of cancellation. **Every unverified lower bound above is one of these width-0
LPs**, checked one to one.

### What the LP certificates do NOT cover

- **B_e and ρ_e.** Since the value-limit rule (SEMANTICS §12.1, third amendment), B_e = D_e ∩ L_e is
  an exact interval intersection of D_e's certified ends with the bounds' fixed values. It solves no
  LP of its own, so its rigour is D_e's.
- **The CoCoME counterfactual runs** (`cocome_counterfactual.m`): their LPs are not exported.
- **Undefined elements** (cycle, unknown gain, unresolved name, remainder failed, …): no LP, out of
  scope.
- **Spec-bound pass-through:** a bound's D and B are its bounded quantity's, and are covered by that
  quantity's LP.
- **Contributions of 0 from a source with no column in `e`'s form:** returned as 0 without an LP.
  They are exact by construction, since the source does not occur.
- **The module's composition of the affine forms.** The certificate checks the exported LP instance
  `(g, R, b)` as given; it does not re-derive that instance from the corpus. That derivation is
  validated separately, by the oracle v3 comparison: 572 of 572 equal, max relative difference
  4.1e-15.

## B. Taylor-model remainders (python-flint / Arb)

**What is checked, per non-linear relation `v = g(u)`:**

    g(u) − g_c − Σ_j grad_j (u_j − c_j)  ∈  [shift − factor, shift + factor]   for every u in H*

- `g_c`, `grad`, `c`, `shift` and `factor` are the exported floats. Each enters Arb exactly.
- `H*` is the input box: the exported hull widened to the **rigorous** bounds of each input's D_e
  from check A (rounded outward).
- **Method:** Arb ball arithmetic at 128 bits. Natural and mean-value enclosures (derivatives by
  sympy, evaluated in Arb), with bisection of the widest side up to 20 000 boxes.
- **Verdicts:**
  - `verified`;
  - `violated`: a point whose ball lies outside the target interval;
  - `unverified`: the budget is spent, never counted as verified;
  - `unparsed`.

**Inflation actually used:** the module widens every raw CORA remainder `[lo, hi]` by
`δ = 1e-12 · (|g_c| + Σ|coef_j| + max(|lo|, |hi|))`, with the coefficients in CORA's normalised
variables. flint checks the inflated interval. flint itself adds nothing.

**Results:**

| set | non-linear relations | verified | violated | unverified | unparsed |
|---|---:|---:|---:|---:|---:|
| fixtures (P07 v; P08 v; P09 u, v; P10 v1, v3, v4; CoCoME U, RT) | 9 | 9 | 0 | 0 | 0 |
| 27 subjects (CoCoME U, RT; v2 and UncertainTree have none) | 2 | 2 | 0 | 0 | 0 |
| MSL | 85 | 85 | 0 | 0 | 0 |
| **total** | **96** | **96** | **0** | **0** | **0** |

**Failures: 0.**

### What the flint check does NOT cover

- **Affine relations:** they have no remainder (r = 0, decided symbolically, S2).
- **The LPs themselves:** covered by check A, in exact rationals, not Arb.
- **The CoCoME counterfactual runs:** their remainders are not exported.
- **Undefined elements**, e.g. a relation whose Taylor model failed (P11 `g3`): no remainder is
  claimed.

## Files

Everything is in `eval_fix/phase2/out/`:
- `{fixtures,subjects,msl}_cert.csv` and `_attr_cert.csv`: check A, per LP;
- `{fixtures,subjects,msl}_{lp,attr}_zero_width.csv`: the width-0 search;
- `{fixtures,subjects,msl}_flint.csv`: check B, per relation;
- `{fixtures,subjects,msl}_lp.jsonl` and `_attrlp.jsonl`, `_nl.jsonl`: the exported instances.

To re-run, from `eval_fix/phase2/`:

```
python certify.py <tag> lp
python certify.py <tag> attr
python zero_width.py <tag> lp
python zero_width.py <tag> attr
python flint_remainder.py <tag> --cert out/<tag>_cert.csv
```
