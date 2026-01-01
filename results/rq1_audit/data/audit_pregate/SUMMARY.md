# Rule audit: results summary (tracker step 16)

**Final run:** implementation A (MATLAB) at `5e0f75a`, 2026-10-01 15:01–15:04,
run under `~/matlab.lock`. Its MATLAB code is identical to `60820f8` (P-A2 plus
the near-boundary flag at its P-A2 site); `5e0f75a` only adds scorer amendment
A5. Compared with the previous P-A2 run at `c6c7dcd` (results `32323a1`), **no
decision moved**: every field except timing is identical, apart from the 488
corrected near-boundary flags. The results are in this folder:

- `fixtures_run.csv`
- `v2_arr.csv`, `v2_ret.csv`
- `mutants_arr.csv`, `mutants_ret.csv`
- `mutants_score.csv`

The two implementations read the same converted inputs:

- **A:** MATLAB. DNF + `linprog`; every clause decision is certified in exact
  rational arithmetic in **both** directions (P-A2), and `TOL_T` only sets a
  flag.
- **B:** Python, z3 QF_LRA with exact rationals. Branch `rule-audit-py`,
  results `7234634` (after P-A1; the OQ-12 root rule is at `b08063f`).

The conversion is shared, so A–B agreement checks the decisions. B checks the
conversion separately: 0 differences at `2ccf2a9` (`257ef85`).

The semantics are in `audit/fixtures/README.md`. The pre-registrations are
`audit/PREREGISTRATION.md` (P-A1, P-A2) and `audit/PREREGISTRATION_MUTATION.md`
(A1–A4).

## Fixtures

- **A: 23 of 23 match**, 0 mismatching items. This includes F16 (OQ-12) and
  F17 (P-A2).
- **B: 23 of 23.**
- **F17**, `1e-12 · r_u > 0` with `r_u <= 1`:
  - At `91ceb56` (P-A1), A failed it by certifying a **false contradiction**.
    The float certificate thresholds accepted a non-certificate (`c7db9c4`).
  - P-A2 replaced them with exact certification of both directions.
  - Hand-derived before the run, and now produced by A and B alike:
    **consistent**, q1 and q2 irredundant, no equivalence class.
  - The earlier expectation, "undecided", is kept in the fixture under
    `superseded_by_P-A2`.
  - The pre-registered by-design difference (A undecided vs B consistent) no
    longer occurs.

## v2 decisions (33 declared rules; v2 runs at the new pin)

| reading | defined | contradiction | redundant / vacuous | equivalent | irredundant | undecided | undefined |
|---|---:|---:|---:|---:|---:|---:|---:|
| arr | 23 | 0 | 0 | 0 | 23 | 0 | 10 |
| ret | 21 | 0 | 0 | 0 | 21 | 0 | 12 |

- **Undefined:**
  - 10 of the 11 `src` rules in both readings (`malformed_src`). Each names
    an element that is the target of a physical relation; R-IOT-3 is among
    them. R-WATER-3 is defined.
  - In the ret run, R-IOT-1 and R-IOT-2 are also undefined
    (`ret_no_specification`): `SNR_m4_gw` declares no value limit (OQ-12).
- **Against `2ccf2a9`:** every field except timing was compared. arr has 0
  differences. ret has 2, both expected: the reason text of R-IOT-1 and
  R-IOT-2 changed from `ret_no_own_band` to `ret_no_specification` (OQ-12).
  No decision changed.
- **Against B (`7234634`):** 0 differences in both readings.
- **Conditional on definedness (P-A1):** 0 rules in either reading. v2 has no
  redundant or vacuous rule.
- **Known corpus issue, not counted as findings:** R-IOT-1, R-IOT-2 and
  R-IOT-3 depend on the 11 DeltaIoT equations of unknown gain.

## Mutation (227 mutants): PRE-GATE BASELINE

> **These detection numbers are pre-gate.** The run predates the main
> session's post-propagation confirmation gate for redundancies (a branch off
> `91ceb56`). An injected redundancy whose quantities turn out undefined after
> propagation can count as detected here without that being checked.

| class | op | arr: defects det./total | arr controls | ret: defects det./total | false reports (arr / ret) |
|---|---|---:|---:|---:|---:|
| contradiction | M1 `mag(0)` next to `mag ∧ nondeg` | 11/11 | — | 10/10 | 0 / 0 |
| contradiction (through the facts) | M2 `nondeg` + `src_S(0)` | 19/19 | 1/1 no contradiction | 19/19 | 0 / 0 |
| redundancy | M3 `mag(2ε)` | 22/22 | — | 20/20 | 0 / 0 |
| redundancy (sum fact) | M4 `src_S(ε/2^⌈log2 |S|⌉)` | 10/10 | 1/1 `q` kept | 10/10 | 0 / 0 |
| vacuous | M5 `src` on an unreachable source | 25/25 | — | **24/25** | 0 / 0 |
| redundancy (`rho <= r`) | M6 `mag_ret(ε)` next to `mag_arr(ε)` | 10/10 | — | n/a | 0 / — |
| equivalence | M7 duplicate | 23/23 | — | 21/21 | 0 / 0 |
| **total** | | **120/120** | **2/2** | **104/105** | **0 / 0** |

**False reports and abstentions (amendment A5).**

| reading | defects detected | false reports (A4's definition, binding) | undecided (abstentions) | false reports if abstentions were scored as false reports |
|---|---:|---:|---:|---:|
| arr | 120/120 | 0 | 0 | 0 |
| ret | 104/105 | 0 | 3 | 2 |

- The three undecided rows are R-HVAC-2 and MUT-M5 in
  `M5/building_hvac__U_max`, and R-GRID-1 in `M5/smart_grid__f_min`.
- The undecided MUT-M5 is the one ret miss: the injected vacuity is not
  detected.
- A5 is a scoring rule changed **after** seeing the result. A4 contradicted
  itself (its definition versus its added clause); this was found only after
  the run. The resolution picks A4's own definition and introduces no new
  rule. See `audit/PREREGISTRATION_MUTATION.md` A5.

**The 3 undecided decisions (P-A2: neither direction certifies).** All are in
the ret run, operator M5. One of them is the miss above; under A5 none is a
false report. B and the pre-P-A2 run are definite on all three.

| mutant | rule | A | B / old run | why undecided |
|---|---|---|---|---|
| `M5/building_hvac__U_max` | MUT-M5 | undecided (group) | vacuous | Tight row `rho_U_facade <= 0.1225… · r_R_total`. C1 and C2 put the point on it, and the floating-point product misses equality by rounding. In C3 the injected `src(A_facade) <= 0` is an implicit equality, which caps `t` at 0. No certificate exists, because the set is feasible. |
| `M5/building_hvac__U_max` | R-HVAC-2 | undecided (group) | irredundant | same group |
| `M5/smart_grid__f_min` | R-GRID-1 | undecided | irredundant | Its redundancy query certifies neither way. Also `implication_undecided: MUT-M5 -> R-GRID-1`. |

These are reported as a result. No nudge, inward push beyond C3, or tolerance
was added to recover a verdict.

- **Against `0cb3619` (pre-P-A1 run on the previous mutant set):** every
  field except timing was compared, and differences are listed in full by
  `audit/tools/compare_runs.py`.
  - **Decisions:** 3 changed, the 3 undecided above.
  - **Group contradiction:** `0 -> undecided` on 2 rows (the `U_max` group).
  - **DNF size:** `dnf_size_max_query 2 -> 1` on 2 rows (same group: no
    redundancy queries ran).
  - **Reasons:** 2 changes, the R-IOT-1/2 text in deltaiot M5 (ret), as in v2.
  - **Near-boundary flag:** 488 rows changed `0 -> 1` in the `c6c7dcd` run.
    This was a defect, now fixed (see below); in the final run every mutant
    row is `0`.
- **Against B (`7234634`):** 947 rules compared. 3 differ, exactly the 3
  undecided decisions.
- **Expected-defect completeness (A side): confirmed.**
  - Every expected block is a full outcome: every rule's status and decision,
    the mutant group's MUS set, the equivalence classes, and "none" elsewhere.
    That is 227/227, encoding 129 side-effect decisions of original rules.
  - A reports **0 defects outside the full expected sets**: no extra MUS,
    redundancy, vacuity, contradiction label or equivalence class. Its only
    departures are the 3 undecided decisions, which are not reported defects.
  - B matches all 227 exactly.
  - Scope: "every defect" means every defect under the audit semantics. The
    checker is sound per group and complete only within a group; across
    elements it models only the spec-bound pass-through and the single-input
    affine mapping, and no operator injects a defect through any other
    cross-element link.
- **Conditional on definedness (P-A1)**, counted separately:
  - arr: 10 rules (M6: the injected `mag_ret`), in 10 rule sets.
  - ret: 70 rules (M3 20, M4 10, M7 40), in 50 rule sets.
  - Total 80 rules in 60 of 227 mutants. These redundancies hold only if
    `B_e` is non-empty after propagation.

### Near-boundary flag: defect found at `c6c7dcd`, fixed at `60820f8`

- **Defect.** In the `c6c7dcd` run, 488 mutant rows (263 arr, 225 ret) carried
  `near_boundary = 1`. The flag was set from the decision LP's slack before
  feasibility was certified, and it was carried into unsat queries. So
  certified contradictions at `t* = 0` were flagged.
- **Fix.** The flag now sits at its pre-registered P-A2 site: it is set only
  for a clause **certified feasible** whose float `t* <= 10·TOL_T`.
  Infeasible and undecided clauses are never flagged, and P-A1's `v*` flag,
  which P-A2 replaced, is dropped.
- **Final run:**
  - 0 flagged rows in v2 and in all 227 mutants;
  - **no contradiction carries the flag**;
  - 2 flagged rows in the fixtures, F17 q1 and q2: a feasible clause with
    `t* = 1e-12`, as defined.

  No decision depends on the flag.

## Runtime of the checks (A, decision time per rule set, MATLAB warm, P-A2)

| run | rule sets | median (s) | max (s) | LPs per rule set, median / max | max DNF per query |
|---|---:|---:|---:|---:|---:|
| v2 arr | 11 | 0.055 | 0.177 | 4 / 7 | 2 |
| v2 ret | 10 with defined rules | 0.062 | 0.147 | 4 / 7 | 2 |
| mutants arr | 122 | 0.255 | 1.790 | 8 / 21 | 15 |
| mutants ret | 105 | 0.290 | 0.888 | 8 / 18 | 15 |

- The times are summed group decision times (`runtime_s`). They exclude MATLAB
  start-up and JSON loading.
- **Overhead of the exact verification** (Java `BigDecimal`), against the
  pre-P-A2 medians (v2 0.041 / 0.039 s, mutants 0.088 / 0.091 s):
  - mutants: about **2.9–3.2×**, consistent across the two P-A2 runs;
  - v2: **1.3–1.6×** in this run (0.055 / 0.062 s), but 2.1–3.3× in the
    `c6c7dcd` run (0.088 / 0.130 s).

  The v2 timings vary between runs by more than the factor itself, so "about
  three times" is supported for the mutants and not for v2.
- All v2 rule sets together: 0.85 s (arr) and 0.70 s (ret).

## Propagation steps saved per defect (as pre-registered, with A2)

One step is one application of one binary corpus relation. The counts are
static, taken from the corpus structure, not measured. `steps_closure` is the
propagation up to the checked quantity; `steps_full` is one full scenario run.
Controls save nothing.

| op | defects | steps_closure min / median / max | steps_full min / median / max |
|---|---:|---:|---:|
| M1 | 21 | 5 / 7 / 21 | 12 / 41 / 75 |
| M2 | 38 | 5 / 10 / 29 | 12 / 42 / 75 |
| M3 | 42 | 5 / 10 / 29 | 12 / 41 / 75 |
| M4 | 20 | 5 / 11.5 / 29 | 12 / 41.5 / 75 |
| M5 | 50 | 2 / 9 / 29 | 17 / 42 / 75 |
| M6 | 10 | 5 / 11.5 / 29 | 12 / 41.5 / 75 |
| M7 | 44 | 5 / 10.5 / 29 | 12 / 41 / 75 |
| all | 225 | 2 / 10 / 29 | 12 / 41 / 75 |

## Predicate mix of the declared rules

| subject | rules | disjunction | nondeg | source-specific | reading-bearing (retained in arr / ret run) |
|---|---:|---:|---:|---:|---:|
| v2, per domain (all 11 identical) | 3 | 0 | 1 | 1 | 2 (0 / 2) |
| **v2 total** | **33** | **0** | **11** | **11** | **22 (0 / 22)** |
| CoCoME, UncertainTree | 0 | – | – | – | – |

- The 11 nondeg atoms all sit in `mag ∧ nondeg` compound rules.
- The 11 `src` rules read contributions only.
- `rq1_declared_rules.csv`'s 66 rows are the same 33 rules evaluated on v1
  and on v2. v1 is out of scope.

## Scope

- **Subjects.** RQ2 covers the v2 corpus (11 domains, 33 declared rules) and
  the mutation study. CoCoME and UncertainTree declare no scoping rules, only
  spec bounds (OD5, decided 2026-10-01). Deriving rules from the spec bounds
  would conflate a rule's ε with the bound's value limit.
- The checker is sound per group and incomplete across elements.
- Retained readings are assumed defined (`B_e` non-empty), which cannot be
  decided before propagation. Redundancies that depend on this are flagged
  conditional.
- The semantics target amended §12 (OD1 and OQ-12), not the current code's
  numbers.
- The v2 baseline has no contradiction or redundancy. So the detection
  figures come from the mutants only.

## History (superseded runs)

- `3b11c26` / `0cb3619`: pre-P-A1 runs, with float `t* > TOL_T` decisions and
  no certificates. They had 21 fixtures, the same v2 decisions,
  120/120 + 105/105 detected and 0 false reports, and B agreed on every row.
- `2ccf2a9`: re-run after the converter fix (`30cbbe0`). Only `b_tool`
  changed in the inputs, and the v2 decisions were identical.
- `c7db9c4` (at `91ceb56`, P-A1): F17 failed with a false certified
  contradiction, so v2 and the mutants were skipped by the gate. That run also
  carried the `clause_lp` empty-`eqlin` crash, which the main session hit on
  v2. Both are fixed at `c6c7dcd`.

## `conditional_on_definedness`: superseded (D-1)

P-A1's "to be confirmed after propagation" described a step that was not
built; the flag was a label with no consumer; the gate built now supersedes it
and is stricter on premises. The flag stays in the data for traceability and is
documented as superseded in SUMMARY.md.

The gate (`matlab/ra_confirm.m`) is the reported redundancy status. Its first
application is a post-pass on v2 `2ccf2a9` and the mutants `0cb3619`:
`out_confirm/GATE_POSTPASS.md`. **That is provisional, not a final result.**
- v2: 0 reported redundancies, so nothing to confirm.
- Mutants: 212 reported redundancies over both readings, all confirmed.
  These are pre-P-A2 counts and will be re-run after P-A2.
