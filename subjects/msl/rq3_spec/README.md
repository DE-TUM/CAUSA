# RQ3 evaluation spec (prepared, NOT run) — from icsa_reconvergence_scenarios v0.2.2

Regenerated from the verified package (`icsa_reconvergence_scenarios_v0.2.2.zip`, sha256 `0b945b0eaf7aae80a137470063c1d23f6378ddf1091f50384953ba892498dcec`, source commit `ec7641b`; data identical to v0.2.1). It replaces the earlier spec built on a package of undetermined origin (`../PROVENANCE.md`). Nothing here was produced by MMSCORE/AnTracer. Regenerate: `python v021_pipeline.py`, then `python constructions_v021.py` (about 20 minutes). Scenario JSONs: `../scenarios_json_v021/` (11 strict systems) and `../scenarios_json_v021_secondary_inferred/` (4 transformer systems, secondary reading only). Identifiers are the JSON element ids (`symbol` = node key with `.` replaced by `__`).

## Status (strict reading is the headline; INFERRED is a separate column, never in a headline count)

| status | meaning | in strict set |
|---|---|:-:|
| `modelled` | scalar element with a numeric model; every input is a producer-supplied value or a consumer evaluation of producer values (`value_source`, `depends_on_consumer_evaluated`) | yes |
| `UNMODELLED` | `unmodelled_reason` = *string-dependent (VectorGroup)*: the element depends on a string operation (`substring(<component>.VectorGroup, …)`), which the package does not supply and is not evaluated (24 elements, the 4 transformer systems); or *no numeric model reproduces the pair* (3, `motorData.La` is not a node) | no |
| `structure_only_nonscalar` | record aggregate, array or matrix with no scalar value (`cell.cellData`, `fill` vectors) | no |
| `structure_only` | PermeanceActuator: no compiler values (producer README) | no |

`secondary_reading = INFERRED` marks the 24 string-dependent elements for which I also built a numeric model by reading `VectorGroup` off the component type name (`…Transformers.Dy.Dy01` → "Dy01"). They are in the attribution and soundness CSVs so a sensitivity run can use them, with `in_strict_set = False`; they appear in no headline count. Primary acceptance set = `in_strict_set = True` (74 elements).

## (a) `rq3_tracing.csv` — tracing
114 rows, one per (element, root) pair of the 21 systems' `reconvergence.csv`. `expected_n_paths` is the producer's simple-path count; AnTracer's trace must return exactly that. `rebuilt_structural_n_paths` is my own path count from the `role=binding` rows (equal in 114 of 114); `rebuilt_numeric_n_paths` the count in the numeric model (blank where none). Only the 11 strict systems (and the 4 secondary transformer systems) have a scenario JSON.

## (b) `rq3_attribution.csv` — attribution
One row per (element, root reaching it) for the 98 elements with a numeric model (74 strict + 24 secondary), 144 rows. First-order path coefficients (product of one-hop partials at nominal), summed per root: `first_order_net_coeff`, `sum_abs_path_coeff`, `cls` ∈ {single_path, same_sign, partial_cancellation, exact_cancellation}; `expected_first_order_contribution` = |net|·half-width (**exactly 0 for an exact cancellation**, a valid zero); `independent_occurrence_contribution` = Σ|path|·half-width. Strict reconvergent pairs: 66 exact cancellation, 2 partial, 6 same-sign; secondary: 16 partial, 8 same-sign. `paths` lists the paths.

## (c) `rq3_soundness.csv` — [inner, outer] bracket, and plain interval arithmetic next to it
For the box of all interval roots reaching the element (other quantities at nominal), overlay decimal bounds, model = the exact expression in the roots with fixed constants as given.
* **inner** (`inner_lower/upper/halfwidth`): guaranteed under-approximation. Candidate points are chosen in floating point (corners, grid, 20 000 random points, bounded local optimisation), clipped one ulp inside the exact box, and each is evaluated **with directed-rounding interval arithmetic (mpmath `iv`, 30 digits) as a point**; f(p) ∈ [a, b] is guaranteed with p in the box, so sup f ≥ a and inf f ≤ b: inner ⊆ true range however the points were found.
* **outer** (`outer_lower/upper/halfwidth`): rigorous over-approximation. Interval branch and bound on the box widened one ulp outward; per sub-box the intersection of the natural extension and the mean-value form f(c) + Σ D_i(X)(X_i − c_i) with symbolic partials (a first-order Taylor form whose remainder is absorbed by evaluating D_i over the whole sub-box). Leaves cover the box, so outer ⊇ true range. Termination uses only interval information, not the inner range.
* **naive interval arithmetic** (`naive_ia_lower/upper/halfwidth`, `naive_over_inner`, `naive_over_outer`, `naive_encloses_inner`, `naive_equals_exact`): the **natural extension of each relation, evaluated once per relation in dependency order, every intermediate element replaced by its own interval**, so a root that reaches an element on several paths enters each occurrence independently. Directed-rounding intervals, same roots and constants; nothing reused or simplified across relations. Computed on the same relations the scenario JSON contains. It is a valid enclosure (`naive_encloses_inner` 98 of 98).
* `inner_halfwidth ≤ true half-width ≤ outer_halfwidth`, with the half-width taken from the enclosed nominal value.

**Numbers (74 strict elements).** 61 have exact half-width 0 (all `IM_SlipRingData`): outer half-width is exactly 0.0, naive interval arithmetic gives a **positive** half-width in 61 of 61 (absolute 1.3e-8 to 2.0e-5, median 1.6e-6; 2e-5 to 8e-5 of the nominal). The 13 with non-zero width: naive / inner half-width min 1.000, median 1.491, max 2.630; naive equals the exact half-width in 6 (the five same-sign `driveData` elements and Vehicle `gain.k`) and over-estimates in 7: SignalGenerator `r2.i.start` 2.630, both `P` 2.242, both DC `k`/`PID.k` 2.222, both `S` 1.491. Table in `../V021_REPORT.md` §6. First-order half-width under-covers inner in 36 of 98 rows. 98 of 98 inner ⊆ outer; 95 of 98 outer converged (3 hit the time budget, gaps ≤ 5.6e-16); 0 domain problems.

**Acceptance for AnTracer's arriving magnitude *a*** (including its Taylor remainder): (1) soundness *a* ≥ `inner_halfwidth`; (2) reported: *a* ≥ `outer_halfwidth`; (3) tightness = *a* − `outer_halfwidth`, absolute and as a ratio (for the 61 zero elements absolute, relative to the nominal; expect ≈ 0), and *a* compared with `naive_ia_halfwidth`. Signed ranges: compare with `inner_lower/upper` and `outer_lower/upper`.

## Constructions
`constructions_v021.csv`, `construction_similarity_v021.csv`: strict reconvergence grouped by construction (same defining equations on the reconvergent paths; system-level and record-level path nodes, instance prefixes stripped, Jaccard ≥ 0.5; within-group minimum 0.75, between-group maximum 0.0). 6 constructions; details in `../V021_REPORT.md` §5.

## Fixtures and checks
`FIXTURES_HAND.md`: two hand-derived fixtures written before generation (F1 exact cancellation `SignalGenerator r2.i.start`; F2 same-sign with a valid zero `Vehicle gain.k`); generated rows reproduce them (`../provenance/fixture_check_v021.txt`; F2 differs from the hand value by 1.6e-12 relative because the package stores the `vNom` bounds as 12-digit decimals). `placement_counts_v021.csv`: structural counts for the amended placement rule.

## Caveats
* Enclosure is of the *modelled* function on the package's intervals, not the physical device. `depends_on_consumer_evaluated` marks the 15 strict elements whose ancestry includes a binding I evaluated (the 114 listed in `../PRODUCER_REQUEST.md`); `g_n` = 9.80665 (Vehicle) is `Modelica/Constants.mo` line 38 of MSL commit `4c40388d`.
* PermeanceActuator and the five battery systems have no scalar reconvergent element and no rows in the attribution/soundness CSVs.
