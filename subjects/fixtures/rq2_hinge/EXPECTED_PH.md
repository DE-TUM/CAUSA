# PH_hinge: the module's interval-hull remainder for min/max (expectations, hand-derived before the code)

The rule (user, 2026-10-01): wherever CORA's Taylor model cannot evaluate a relation (min, max), the
remainder g − linear is bounded rigorously by outward-rounded interval arithmetic over the input hull,
inflated by τ = 1e-12 (relative, M = |g_c| + Σ|coef| + max|rem|, as for every remainder), and added to
λ. The element is undefined only if even this bound cannot be formed, with the reason stated.

**Linear part.** The secant slope over the hull, grad_j = (g(c + r_j e_j) − g(c − r_j e_j)) / (2 r_j),
with c the hull centre and r_j its half-width. At a kink at the operating point this is the averaged
(central-difference) slope. The bound is rigorous for any linear part, so this choice affects
tightness only.

**Bounding.** min/max are rewritten as (a + b ∓ |a − b|)/2. The error term is expanded in exact
rationals, so the linear parts cancel, and is then evaluated by an outward-rounding interval class.
Every operation is widened by one ulp; abs, min, max and negation are exact.

| element | inputs (D = hull) | centre | g_c | slopes | raw remainder (exact) | δ = 1e-12·M | D_e = g_c + shift + Σ grad (D − c) ± factor |
|---|---|---|---|---|---|---|---|
| v = min(x, 1) | x ∈ [0, 2] | 1 | 1 | 0.5 | −\|x−1\|/2 ∈ [−0.5, 0] | M = 1 + 0.5 + 0.5 = 2, so 2e-12 | shift −0.25, factor 0.25 (+2e-12): [0, 1.5] ± 2e-12; r_v = 0.75 |
| w = q − max(p, h) | q ∈ [4.5, 5.5], p ∈ [0, 2], h ∈ [0.5, 1.5] | (5, 1, 1) | 4 | (1, −0.5, −0.5) | −\|p−h\|/2 ∈ [−0.75, 0] | M = 4 + (0.5 + 0.5 + 0.25) + 0.75 = 6, so 6e-12 | shift −0.375, factor 0.375 (+6e-12): linear ±1.25, so [2.0, 5.25] ± 6e-12; r_w = 1.625 |

- **Soundness check by hand.** The true ranges are min(x,1) ∈ [0, 1] ⊂ [0, 1.5], and
  q − max(p,h) ∈ [2.5, 4.5] ⊂ [2.0, 5.25].
- **Contributions.**
  - v: a_v(x) = 0.5, a_v(λ) = 0.25.
  - w: a_w(q) = 0.5, a_w(p) = 0.5, a_w(h) = 0.25, a_w(λ) = 0.375.
- **Arb check** (`flint_remainder.py`, min/max path) on the exported remainders: **verified** for
  both. The δ slack is what lets them verify; the raw bound alone touches the remainder exactly.
- **Comparisons** are made under the PREREG §3 rule, with the δ terms included.

## PH_affine_contradiction: the declared OPERATOR decides affinity (user rule 2026-10-01, revised)

*Supersedes the first version of this section (expression-first rule), which was never run: it would
have made every v2 operator-affine relation with a linearised coefficient undefined.*

**What the module read before the change.** The declared `affine_coeff` and `affine_offset` fields
alone: if every slot carries both, the relation is affine and the text is never classified.

**The rule.**
- **operator `affine`** on every slot: affine with the declared coefficients. The text is provenance
  and is classified only to flag it. A nonlinear text is flagged `affine_declared_over_nonlinear`: exact for the
  declared model, not an enclosure of the physical relation. An unparseable text is flagged
  `expression_text_unclassified(<reason>)`.
- **Any other operator** (`=`, `parametric`, ...): the expression decides.
  - Affine text: affine, using the fields if they are present.
  - Nonlinear text: the Taylor-model or interval-remainder path.
  - A coefficient field on a nonlinear text: **rejected**, `affine_coeff_contradicts_expression`, with
    a warning. This is the wind-cap guard.

**Fixture** (x ∈ [0, 2], centre 1):

| element | operator | text | fields | expected |
|---|---|---|---|---|
| z | `=` | `z = min(x, 1)` | coeff 0.5, offset 0.5 | **undefined**, `affine_coeff_contradicts_expression`, warning `mmscore:state:affineCoeffContradicts` |
| q | `affine` | `q = x^2` | coeff 2, offset −1 (the tangent at x = 1) | **affine** with the declared fields, D_q = 2·[0,2] − 1 = [−1, 3], hw 2. Flag `affine_declared_over_nonlinear`. (x² on [0,2] is [0, 4]: the declared model, not an enclosure) |
| u | `=` | `u = 3*x + 2` | coeff 3, offset 2 | affine with the fields: D_u = [2, 8], hw 3. No flag |
| y | `affine` | `y = 2*x + 1` | coeff 2.0000000001, offset 1 | affine with the fields: D_y = [1, 5.0000000002], hw 2.0000000001. No flag |

**Renamed (user, 2026-10-02).** This module flag was called `declared_linearisation` until 7e13eb5.
It is now `affine_declared_over_nonlinear`, so that it no longer shares a name with main's corpus
label.
- **Mine:** a non-linear expression text under the declared operator `affine`.
- **Main's `declared_linearisation`:** the corpus documents the relation as a linearisation, and
  its stored form is affine.

Outputs written before the rename (for example `results_v21/ph_after/ph_flags.csv` from 7e13eb5)
keep the old string; they are not edited after the fact.
