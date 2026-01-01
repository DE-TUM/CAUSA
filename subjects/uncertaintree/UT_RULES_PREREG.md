# UncertainTree beyond the value limits: rules WE declare, and pre-registration (before any run)

Supersedes the stop in `UT_RULES_PROPOSAL.md` (0092a77). Scoping rules do not require a value
limit (user, 2026-10-02).

## Step 1: elements with two or more contributing sources (read-only, Python)
- **Source.** The module's attribution export `results_v21/regr/subjects_attr.jsonl` (analysis
  5da57fa, phase2-results) for all 15 UncertainTree files (53 target records), and
  `subjects_state.csv` for D_e.
- **The two elements.** Exactly two elements are not sources and have ≥ 2 sources with
  a_e(s) > 0:

| file | element | nominal (D centre) | D_e | r_e | a_e(s) | a_e(λ) | value limit |
|---|---|---|---|---|---|---|---|
| cps4DiscreteAndContinousUncertaintyTest | overlap | 0.5 mm | [−7.5, 8.5] | 8 | caliper_x 5, d_disc 3 | 0 | overlap ≤ 0 (UT_B1) |
| cps8CombinedUncertaintyExplorationTest | overlap | 0.75 mm | [−1, 2.5] | 1.75 | caliper_x 1, d_disc 0.75 | 0 | overlap ≤ 0 (UT_B1) |

- **What `overlap` is.** It is the disc–caliper clearance in mm, overlap = r_disc − caliper_x
  with r_disc = 0.5 d_disc. The file describes it as "clearance, disc side / caliper side", the
  linearised CylinderNoIntersect constraint.

## Step 2: proposed rules (declared by us), ε from documented tolerances only
The same physical quantity, the caliper–disc clearance in mm, has two documented tolerances
in `rules/RULES.md` (brake caliper domain):
- **R-BRAKE-1:** "Caliper clearance uncertainty must stay within **2 mm**, the
  pad-retraction gap that keeps the pad off the disc when released".
- **R-BRAKE-2:** "A **4 mm** band is the absolute assembly limit".

Both are carried over unchanged, as the corpus declares them for clearance:
- **UT-OV-1** on overlap: mag_arr(2 mm), after R-BRAKE-1.
- **UT-OV-2** on overlap: mag_arr(4 mm) ∧ nondeg_arr, after R-BRAKE-2. The arms address the
  mag part only, as in the corpus.

**Not proposed.**
- No ε from the UncertainTree paper: it is not available in the repository, so nothing is
  cited from it.
- No other quantity in the 15 files has ≥ 2 contributing sources, so no other rule is
  proposed.

## Step 3: expectations (from the contributions; Ξ_e is the box)
**Exactness.** a_e(λ) = 0, and r_e = 3 + 5 is additive, so Eq. (counterfactual) and Eq.
(source-scaling) are exact.

**Proposition 1 (A4b) holds.**
- UT_OV1 and UT_OV2 are the same equation. The non-designated one adds the row
  (r_disc − caliper_x) − (r_disc − caliper_x) = 0, which is identically zero and dropped.
- So no generator-coefficient row touches a source.

| rule | file | violated | excess | single removals: r′ (share) | resolving single removal | CAUSA picks |
|---|---|---|---|---|---|---|
| UT-OV-1 (2 mm) | cps4 | **yes** | 6 | caliper_x: 3 (0.833); d_disc: 5 (0.5) | **none** | caliper_x |
| UT-OV-2 (4 mm) | cps4 | **yes** | 4 | caliper_x: 3 (1.25); d_disc: 5 (0.75) | **caliper_x** | caliper_x |
| UT-OV-1 (2 mm) | cps8 | no (1.75 ≤ 2) | — | — | — | — |
| UT-OV-2 (4 mm) | cps8 | no | — | — | — | — |

- **Impact analysis (uniform).** Share 0.667 with 0 resolved on UT-OV-1; share 1.0 with 0.5
  resolved on UT-OV-2.
- **Largest band.** caliper_x (5/165 = 0.0303 against d_disc 6/331 = 0.0181).
- **Affine.** caliper_x.
- **What-if analysis.** caliper_x on both.

**Joint arm, total tightening Σ(1 − k).**
- **UT-OV-1 (5 k_c + 3 k_d ≤ 2):**
  - CAUSA-joint and coefficient-joint: k_c = 0, k_d = 2/3, cut 4/3.
  - Greedy largest band: removes caliper_x, then d_disc at 2/3, cut 4/3.
  - Tighten-all: f = 0.25, cut 1.5.
  - Exhaustive: {caliper_x, d_disc}, size 2.
- **UT-OV-2 (≤ 4):**
  - CAUSA-joint and coefficient-joint: k_c = 0.2, k_d = 1, cut 0.8.
  - Greedy: caliper_x at 0.2, cut 0.8.
  - Tighten-all: f = 0.5, cut 1.0.
  - Exhaustive: {caliper_x}, size 1.
- **delta.** Relative ≤ 5e-12 (item 1).

## Step 4: run (after main's lock and the A4b export)
- **Tasks.** `eval_fix/phase3_build/tasks/ut_ov.json`: the two violated pairs (cps4 UT-OV-1 and
  UT-OV-2). cps8 is not violated and is not run.
- **Procedure.** p3_batch with all strategies and re-propagated r_e′, then p3_report, p3_whatif,
  p3_delta and the A4b check.
- **Reporting.** UncertainTree is reported separately and never pooled with the corpus. **The
  cps files are variants of one system, not independent observations.**
