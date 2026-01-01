# min/max remainders: the Arb check extended (2026-10-01)

**Extension (`flint_remainder.py`).**
- Arb `min`/`max` are evaluated on balls.
- For an expression containing Min or Max, the error term is built symbolically in exact rationals
  (`min = (a+b−|a−b|)/2`, `max = (a+b+|a−b|)/2`) and expanded, so the linear parts cancel exactly.
  It is then evaluated by the natural extension, with the same bisection. The mean-value form is not
  used there.
- **Tightness fix found on the way:** python-flint's `abs()` of a ball straddling 0 is |mid| ± rad,
  which reaches below 0. It is replaced by the tight, still rigorous `[0, max|x|]`.
- **Regression:** every previous remainder verdict is unchanged. Fixtures 9/9, subjects 2/2, MSL
  85/85 and the CoCoME counterfactuals 144/144 are all verified, and their CSVs are line-identical
  (verdict columns) to the committed ones.

**Hinge fixtures** (`derive_hinge.py`, committed ea25365 before the extension): 6 of 10 verdicts as
expected.

| case | expected | got | |
|---|---|---|---|
| H1b no remainder (min, kink at the operating point) | violated | violated | found at x = 1.5 |
| H1c factor 0.2499 | violated | violated | |
| H1d naive interval bound [−1.5, 0.5] | verified | verified | |
| H1e left slope, factor too small | violated | violated | |
| H2b no remainder (DeltaIoT shape) | violated | violated | found at (5, 1.5, 1) |
| H3a slopes off by 1e-11, slack 1e-9 | verified | verified | 447 boxes |
| H1a, H1f, H2a exact tight bound, **zero slack** | verified | **unverified** | **my expectation error** (below) |
| H3b slopes off by 1e-11, zero slack | violated | **unverified** | **my expectation error** (below) |

**The expectation errors, stated, with nothing changed to make them pass.**
- **Zero slack cannot be verified.** Arb rounds ball radii outward, so a bound with **zero slack**
  at a point where the remainder touches it cannot be confirmed in ball arithmetic, at any bisection
  depth. That covers H1a, H1f and H2a. The pipeline's real remainders always carry slack: the module's
  τ inflation, or a rigorous interval bound.
- **H3b.** Its kink line p = h touches the upper bound 0 exactly. So the 20 000-box budget is spent
  along that line before the bisection reaches the 1.5e-11 violation at the corner (2, 0.5).
  `unverified` is never counted as verified.
- **For the v2.1 check.** A remainder bound with no slack at all will come out `unverified`, not
  `verified`. It is reported as such.

**The module (`mmscore.state`) and min/max.** `PH_hinge.json`
(`v = min(x, 1)`, `w = q − max(p, h)`, both kinks at the operating point) is run by `ph_hinge_run.m`
after the current RQ3 queue.
- If the module cannot represent min/max through CORA, those elements are reported **undefined**
  with the module's own reason. No approximation is substituted.
- If it does represent them, the exported remainder goes through the extended check.

## Revision (2026-10-02): exact rational intervals on the hinge path

**Found on the PH run.** The module's min/max remainder w = q − max(p, h) carries the
pre-registered slack δ = 6e-12. In Arb it came out **unverified**:
- python-flint stores ball radii with about 30 bits. The enclosure [0, m] of |p − h| therefore has a
  lower end of −9.3e-10, a relative slop of about 1e-9, far above δ.
- The bisection also split q, which does not occur in the error term.

**Change.** For a hinge expression whose error term uses only +, −, ×, integer powers, abs, min, max
and rational constants, the claim is checked in **exact rational interval arithmetic** (Fractions).
Nothing is rounded, so it is strictly more rigorous than Arb. Only the variables that occur in the
error term are split. Any other function falls back to the Arb path. The claim, the target and the
budget are unchanged.

**Result.**
- **PH:** v and w both verified, 1 box each.
- **Hinge fixtures: 9 of 10 as originally hand-derived.**
  - H1a and H2a (zero slack) now verify. My earlier "expectation error" for them was in fact Arb's
    radius quantisation.
  - H3b now finds its violation at the corner (2, 0.5) in 122 boxes, as derived.
  - **H1f stays unverified, and that one is my expectation error.** With slope 1, the error term is
    (1 − x − |x−1|)/2. Interval arithmetic cannot cancel −x against |x−1|, so every box touching
    x = 1 has upper end w/2 > 0, against a target of exactly 0 (zero slack).
- **Regression:** every previous verdict is unchanged (fixtures 9/9, subjects 2/2, MSL 85/85,
  CoCoME counterfactuals 144/144; 0 differing lines). None of them contains min or max.
