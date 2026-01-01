# OD2: pre-registration (written and committed BEFORE any change is applied or run)

**Decision OD2** (`RULESET_CHECK_DESIGN.md` §0):
- A rule is **undefined** if any reading it uses is undefined.
- It is reported as `undefined`, never as `violated`, and **never counts as
  holding**. Not Kleene.
- An undefined quantity never silently becomes a number, a pass, or a
  violation / conflict.

**Branch** `fix-equation-writeback`, code at `17b84f1`.

**Sources:**
- `FALLTHROUGHS.md` sections A–H: the list, the verification, and the
  classification against the current outputs;
- `FIXED_VALUE_CENSUS.md`;
- user decisions of 2026-09-30 and 2026-10-01.

Every MATLAB run goes through `~/matlab.lock` (`eval_fix/tools_run/mlrun.sh`).

## 1. Changes

### 1.1 F1: the scoping rule is overwritten (`runScenario.m:324`)

**Change.** The local `S = notes.identity_sum` (`:324-336`) is renamed to
`IS`. `S` stays the scoping rule for every later `check_allowed` / `block_reason`.

**Test** `tests/test_f1_rule_not_overwritten.m`, fixture
`data/fixtures/f1_identity_sum_then_rule.json`:
- roots `d_disc`, `w_pad`;
- `g_bridge` with an `identity` relation `w_pad → g_bridge`,
  `g_bridge = d_disc + w_pad`, which gives an `identity_sum`;
- then the rule edge `g_bridge <= c_max`;
- run with `scoping_rule({'c_max'})`.

**Assertion:** the event on the rule edge into `c_max` is **blocked**.

**Pre-registered:** the test **fails on the current code** (S is overwritten,
so the edge is admitted) and **passes after the rename**. Both runs are
recorded.

**Scope** (`FALLTHROUGHS.md` G1):
- 0 qualifying relations in the current corpora;
- the runs behind "33/33" predate F1;
- **expected change in current outputs: none.**

### 1.2 The two fall-throughs of decision 3

- **A1 `check_allowed.m`.** When `S.exact_magnitude` is set and the exact
  magnitude is NaN, the verdict no longer falls back to `norm(G_row)`. It is
  `allowed = false` with `status = 'undefined_magnitude'`.
  - `check_allowed` returns `[allowed, mag, status]`.
  - `runScenario` records `ev.rule_status`.
- **A2 `check_scoping_consistency.m:38`.** It reads the status. An undefined
  result goes into `report.undefined` (and `summary.num_undefined`), **not**
  into `conflicts`.

### 1.3 Names that are not sources (B1–B3) and malformed rules

**Definition.**
- A `source_specific` entry is **valid** iff its name is a **root source** of
  the scenario: an element that is the target of no physical (non-rule)
  relation.
- Two cases are kept apart:
  - a valid root with no path to e: **a_e(s) = 0, a defined value** (fact
    F2), evaluated as 0;
  - a name that is not a root source (an intermediate, or not a symbol): the
    rule is **malformed**, and it is **undefined as a whole** in every
    reading. No three-valued logic.

**Sites:**
- **B1 `declared_rules.m`** (`eval_source_specific`, and the call at `:101`):
  - malformed → guard and invariant verdicts `undefined`;
  - `readings_agree` = undefined;
  - counted as undefined, not as disagreement or agreement;
  - a valid root without a contribution → a = 0, evaluated;
  - a failed `delivered_extent` (`per` empty because of an error) →
    undefined (F27).
- **B2 `compute_predicate_enforcement.m:112-113`:** the same rule.
- **B3 `resolve_scoping_predicate.m:35-42` + `check_allowed.m:73`:** a
  `source_specific` rule whose entries name a non-root is malformed. Every
  check on its target returns `allowed = false`, `status = 'malformed'`
  (never true), and never falls through to `allowed = true`.

**Report requirement** (`FALLTHROUGHS.md` H1). For every malformed rule, the
report lists each entry:
- kind: root / intermediate / not a symbol;
- for roots: a_e(s) (0 if it does not reach e), ε and the result.

This lands in `eval_fix/od2/malformed_rules.csv` and in the result document.
R-RAIL-3 shows `f_contam` violating next to the undefined verdict.

### 1.4 `evaluate_rule` and its callers (`FALLTHROUGHS.md` D)

- **`evaluate_rule`:** in ∧ / ∨ / ¬, any child status that is not `ok`
  makes the whole result undefined (`tf = false`, status propagated).
- **Callers read the status:**
  - `check_allowed`;
  - `declared_rules` (`verdict(tf, st)` → `undefined`);
  - `rq1_intended_validate.m:121-122`;
  - `compute_predicate_enforcement`, where undefined goes to a new `undefined`
    output, never to `violated` (F2, F3).

### 1.5 F2–F30: one pass

| item | change |
|---|---|
| F4 `delivered_extent` | target not in the scenario symbols → r_e **NaN** (`info.status = 'not_a_symbol'`); 0 only when it is a symbol and no source reaches it |
| F5 `query_backward_weighted` | an undefined source (non-affine path) gets `raw = NaN`, `rank = NaN`; if any source is undefined, every `weight_pct` is NaN |
| F6 `compute_attributed_enforcement` | missing attribution: the conservative enforce-all fallback stays (a repair action, not a verdict), but `info.attribution = 'undefined'` is recorded |
| F7, F14 | (c): closed, no change |
| F8 `certified_extent_lp` | absent symbol or row not found → **NaN**; blocked-only → 0 (nothing arrives: defined) |
| F9 `method_targeted_repair` | NaN r_base → region `undefined`; NaN r_healed → `certificate_holds` undefined; NaN in a protected comparison → `protected_ok` undefined |
| F10 `editAdmission` | NaN extent → `safe` undefined (not true) |
| F11 `correctness_check` | `:65` NaN no longer becomes 0; an undefined admitted edge makes the part undefined; `:75` safe iff every admitted edge is defined and within tolerance (the blocked-in-edge shortcut is removed). The 33/33 claim stays withdrawn |
| F12 `design_freedom_kept` | absent symbol / failed `get_generators` → NaN; blocked → 0 |
| F13 remainder NaN skipped | first measured on the current code (a census of relations with remainder NaN). If > 0: the not-guaranteed label is carried into `delivered_extent` `info.guarantee` and listed. If 0: class (b), recorded. Numbers are unchanged either way |
| F15 cocome / utree `rq1_readings` | NaN ρ or r_e → `separating_cell` and both verdicts `undefined` |
| F16 cocome / utree `rq1_gate` | ratio: naive = exact = 0 → `undefined` (0/0); exact = 0 < naive → `inf`; NaN → `undefined` |
| F17 separability | NaN → `separable` / `direction` `undefined` |
| F18 argmax | any NaN contribution → argmax columns `undefined` |
| F19 Sv | failed rerun → NaN, not 0 |
| F20 descending sort | NaN scores excluded from the order; their rank is undefined (never top pick) |
| F21 Kendall tau | any NaN score in a part → tau NaN |
| F22 `sweep_ranking` B score | LP not ok → NaN (not L1), status counted and written to the log |
| F23 L1 attribution | query failure → NaN, not 0 |
| F24 `resolved` | undefined r_obs → blank (undefined), not 0 |
| F25 `rq3_exhaustive` | NaN a_e → `status = undefined_a_e`; NaN and Inf written distinctly (`NaN`, `Inf`) |
| F26 `utree_rq3_ni` | failed perturbation or all-NaN → `tested = undefined`, leaks blank |
| F27 `declared_rules` | NaN ρ → undefined; undefined rows counted separately, not in `disagree`; failed `delivered_extent` → undefined |
| F28 `rq1_intended` | status not ok → `within_D` / `within_L` NaN |
| F29 `run_attribution_exactness` | missing L1 match → NaN |
| F30 `phase2-gate/rq4_repair_vector` | 0 counts as structural only when certified (not NaN); a NaN comparison makes `prot_ok` undefined |
| F31 A8 settings (scratchpad `a8_run_night.m`) | error settings → agree / resolves / mechanism1 blank (undefined), not 0. The script is not in the repo: noted for the replication package |

### 1.6 Text-label `fixed_value` guard (decision 2; v2 has none)

- `load_mms_scenario`: a non-numeric `fixed_value` no longer raises at load.
  The element is marked `non_numeric` (`uncertainties(k).non_numeric = true`,
  label kept, centre NaN, no generators).
- `build_relation_dispatch`: any relation **other than a guarded UPR** that
  reads a `non_numeric` element (as source, or as a symbol in its expression)
  raises `mmscore:dispatch:nonNumericOperand`, with no substitute value.
- The full ⊥ marking of r_e / ρ_e / a_e for such elements is **not**
  implemented (census: 0 in v2), and that is recorded.
- **Test:** a fixture with a label element used by a numeric relation raises;
  the same label used only by a guarded UPR loads.

## 2. Tests (hand-written, before any run)

| test | asserts |
|---|---|
| `test_f1_rule_not_overwritten` | §1.1; fails before, passes after |
| `test_od2_undefined` | `evaluate_rule` ∧ / ∨ / ¬ with an undefined child → undefined (not Kleene: `true ∨ ⊥` → undefined); `check_allowed` exact NaN → `allowed = false`, `undefined_magnitude`, no norm fallback; `check_scoping_consistency` counts it in `undefined`, not `conflicts`; `compute_predicate_enforcement`: NaN r_e → `undefined`, not `violated`; `delivered_extent` of a non-symbol → NaN |
| `test_od2_malformed` | source_specific with an intermediate name → malformed / undefined in guard (`check_allowed`), in `compute_predicate_enforcement` and in `declared_rules`' evaluator; a valid root with no path → a = 0, evaluated (holds when ε ≥ 0); entry listing gives kind / a_e / result |
| `test_fixed_value_label` | §1.6 |

All are registered in `run_phase1_tests`. Phase-1 must pass in full.

## 3. Pre-registered expectations (before/after)

Comparison:
- verdict, status, text and count columns **exactly**;
- the §3 rule (`lp_scaling/PREREG.md`) only on real-valued width and
  contribution columns.

| output | expected |
|---|---|
| `declared_rules` (v2, 33 rows) | **10 rows change**: R-AUTO-3, R-RAIL-3, R-MED-3, R-SAT-3, R-HVAC-3, R-ROB-3, R-WIND-3, R-GRID-3, R-IOT-3, R-BRAKE-3 → guard **and** invariant `undefined`, `readings_agree` undefined (`FALLTHROUGHS.md` §H). R-WATER-3 and the 22 other rows unchanged. Summary counts recomputed with denominators (defined rows 23) |
| `utree_rq1_gate.csv` | **2 rows**: caliperBridgeGrouped `p_diameter`, `d_disc_max`, ratio `inf` → `undefined` (F16). Everything else unchanged |
| A8 settings | **20 rows** (error settings): agree / resolves / mechanism1 `0` → blank (F31). Candidates unchanged |
| everything else: rq3, ranking (+ scores, tau), UT and CoCoME CSVs, A8 candidates, `rq1_intended`, invariance dump (r_e, a_e(s), ρ̃, D, B) | **unchanged** (class (b): 0 affected rows) |
| F13 | as measured (§1.5): numbers unchanged |

**Stop conditions:**
- any change outside this list;
- a test failing after the change;
- a malformed rule that evaluates to anything but undefined;
- a `true` produced from an undefined input.

## 4. Order

1. Commit this pre-registration and the fixtures and tests.
2. **Before** (code unchanged, under the lock): run the new tests and record
   the expected failures; measure F13; capture the before state of
   `declared_rules`, UT / CoCoME (already: `postLP`), A8 (`postLP`), dump
   (`inv_postLP.mat`).
3. Apply the changes. Run the tests and Phase-1.
4. **After:** `declared_rules`, invariance dump, then the full batch
   (overnight or idle, mains, lock). Compare with the `postLP` outputs.
5. Report, with the malformed-rule entry table. **No swap** of outputs of
   record.

## Amendments, made after the first post-change test run, before any further change (2026-10-01)

**First run after the src part:**
- `test_f1_rule_not_overwritten`: 2 / 2. **Before the rename it was 1 / 2**:
  the edge into `c_max` was admitted, as pre-registered.
- `test_od2_malformed`: 5 / 5.
- Phase-1: 54 / 54.
- Two failures, below.

**O1. `test_od2_undefined` (2) used an input the code does not see as empty.**
- The empty source set was written as `0·ξ = 1`.
- `scope_magnitude.m:87` treats an all-zero A as *unconstrained*, whatever
  b says. So the exact magnitude came out as the L1 value 0.1, not NaN.
- That is itself a fall-through (an empty set becomes a number). It is
  recorded as **F32**, together with **F33**: `scope_magnitude.m:99` snaps
  |exact| < 1e-12 to 0, the same pattern as C1.
- Neither was pre-registered. Both are reported, not fixed in this pass.
- **The test input becomes a non-vacuous empty set** (`ξ1 = 2`, outside the
  box), which exercises the pre-registered A1 path. The expected values are
  unchanged.

**O2. A NaN centre is impossible.** CORA rejects it
(`conZonotope`: `CORA:wrongValue`).
- §1.6 is amended. A text-label element keeps the label and the flag
  `non_numeric = true`, and carries a **placeholder centre 0** that **no
  computation may read**.
- `assert_numeric_operands` raises on every non-guarded relation that touches
  it. `delivered_extent` of a `non_numeric` element returns **NaN**
  (`status = 'non_numeric'`), never 0.
- `test_fixed_value_label` (1) asserts the flag, the label and
  `delivered_extent` = NaN instead of a NaN centre. (2) and (3) are unchanged.

**Not in this pass, still open** (`FALLTHROUGHS.md` C1–C8, F32, F33). The
user's OD2 approval lists F1–F31, the two fall-throughs, B1–B3, the
malformed-rule report, and the label guard. These remain:
- C1: the `lp_dim_halfwidth` 1e-12 snap;
- C2: `lpMarginal` empty → 0;
- C3: `andSelective` `solver_fail` → empty;
- C4: L1 fallback on LP error;
- C6: CORA point at origin;
- C7, C8: experiments / Monte Carlo 0 on infeasible;
- F32, F33.

They are listed for a decision, not changed silently.

**O3 (2026-10-01, after the first `declared_rules` run).**
- The first run after the change gave exactly the 10 pre-registered rows,
  plus one derived column: `admits_but_aggregate_violates` went 1 → 0 on 7
  of them.
- That flag describes an *admit* verdict. With an undefined invariant verdict
  a 0 would be ⊥ turned into a number, so it is now written `undefined`
  there.
- The 23 other rows are unchanged.

**O4 (2026-10-01, review of the F15–F31 edits before any run).**
- **F24:** `resolved` is written as the literal text `undefined` (not
  blank), consistent with the other verdict columns.
- **F31:** `mechanism1` is a **defined design label** from the A8 index
  (`E.mechanism1`), not computed from r_e, so it is **kept**. Only the 7
  computed cells of an error setting go blank: `agree_*` ×3 and
  `resolves_*` ×4. This matches `FALLTHROUGHS.md` G2.
- **F30:** also `phase2-gate/rq4_gate.m` `regimeOf`, where an undefined
  `certificate_holds` maps to `undefined` instead of throwing; and in
  `rq4_repair_vector`, a NaN `r_healed` makes `certificate_holds` NaN.
- **F22** cannot be checked offline:
  - 9 of 167 score rows have `score_B == score_L`, which may be genuine or
    the old fallback;
  - the run logs the count;
  - if it is above 0, the affected `score_B` rows change. That change is
    explained by F22, but it was not pre-listed, so it is reported
    individually.
- **F26** has no counterpart in `cocome_eval` (no perturbation run there).
- **Not changed, recorded for decision:**
  - A8 ok-path `resolves()` gives 0 when `prop0` is NaN, and `pick_by` maps
    NaN to −inf (**F34**);
  - `utree` / CoCoME with every rerun failed still record "no source
    moves r_e" (**F35**).
