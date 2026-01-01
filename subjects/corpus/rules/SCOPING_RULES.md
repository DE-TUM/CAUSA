# Scoping rules — a precondition on a step, or a postcondition on a run

MMSCORE now has **two** ways to enforce the same rule language, and they are not
two implementations of one idea. They ask different questions, at different
times, about different objects, and **neither is a refinement of the other**.
This document is organised around that distinction.

Rule language surveyed from `Scoping-Tracing-Uncertainty-via-Zonotopes` @
`feature/boolean-combinators` (`41acb33`), read via `git show` without checking
the branch out. MMSCORE references at `a21cf0b` plus the two-pass work.

---

## 1. The two modes

### Pass 1 — an operational guard (a **precondition on a step**)

> *Propagation into `t` is admitted iff the uncertainty **this one transfer**
> would inject satisfies the rule.*

Evaluated at `runScenario.m:165-172`, mirroring SEAMS
`instrumentation/propagation_wrapper.m:35-36`, **before** the CS strategy runs
and **before** writeback — which is skipped entirely for a blocked edge. The
object is one edge's `F · G_src`.

**Sound by construction.** Nothing ever crosses the boundary, so no verification
is logically required. That is its defining property and its whole value.

### Pass 2 — a declarative invariant (a **postcondition on a run**)

> *A configuration is admissible iff the uncertainty **delivered to `t` along
> all paths** satisfies the rule.*

Evaluated by `compute_predicate_enforcement` over a completed graph, reading
`delivered_extent` → `query_backward_weighted`. The object is the compound
delivered image `F_compound · G_src`, LP-exact, reconstructed from the roots and
therefore taken **before** `andSelective` clips it — quantity **(A)** of
`SEMANTICS.md` §1.

**Sound by verification.** The rule is a property of the outcome, established by
re-running and checking. `mmscore.eval.runTwoPass` is the loop:
propagate → evaluate → block only what is violated → re-propagate → **re-evaluate**.
Its shape is `method_targeted`'s (baseline → derive → re-run) with
`method_targeted_repair` Phase 3's verify gate, which exists for exactly this
reason — *"the verify gate is what makes the loop sound WITHOUT an a priori
non-interference proof"*.

---

## 2. Neither ordering refines the other

This is the point to be careful about in the paper. It is not that pass 2 is
tighter, or more correct; it decides differently in **both** directions, and
both directions occur on the real corpus.

### Pass 2 admits what pass 1 blocks — measured, `GATE_LP_GAP.md`

Pass 1 tests `norm(G_row)`: the 2-norm of the **whole** `[source, target]`
block, constraint-blind. On `deltaiot/SNR_m4_gw`, the only certified part on
either corpus reached by a `parametric` edge:

| source | pass 1 sees | actually delivered (LP-exact) | |
|---|---:|---:|---|
| `SNR_m2_m4` | 14.7837 | 0.596491 | **24.8× over-estimate** |
| `SNR_m6_m4` | 14.7837 | **0** | **a phantom — delivers nothing** |

A `norm_threshold(1.0)` here blocks both edges. Pass 2 admits both: one delivers
0.596, the other delivers nothing at all, and the constraint set — which pass 1
never consults — is what makes the second exactly zero. Pass 1 cannot even tell
the two apart: it reports the same 14.7837 for both.

The over-estimate is not bounded. On 28 of 30 incoming edges into certified
parts the target row of `F · G` is identically zero, so the delivered quantity
is `0` while pass 1 reads the *bounded quantity's own* generators — from `0.15`
on `robot/tol_r` to `3e9` on `satellite/f_min` (v2).

### Pass 1 admits what pass 2 blocks — unsummed accumulation

Pass 1 evaluates **once per edge and never aggregates**. An element reached by
`n` edges is judged `n` separate times, each in isolation. Under
`norm_threshold(ε)`, `n` edges each delivering just under `ε` are each admitted,
and the element ends up holding close to `n·ε`.

Pass 2 evaluates the delivered image at the element, which is the aggregate, and
blocks it. `brake/c_max` is the shape of this: five distinct sources delivering
`1.20363`, `1`, `0.5`, `0.3`, `0.3`, with a delivered `r_e = 3.0172`. Any
threshold between the largest single contribution and the total is admitted by
pass 1 and violated by pass 2.

**So the two are incomparable.** Choosing between them is a semantics decision,
not an optimisation, and a claim proved under one does not transfer to the other.

---

## 3. What a scoping rule is, formally

```
S = (E_free, epsilon, rules)
```

`scoping/scoping_rule.m:29-52`, plus two MMSCORE flags: `repair_enabled`
(blocked edge triggers `simple_repair` first) and `exact_magnitude`
(`SEMANTICS.md` §7, selects which magnitude drives the pass-1 verdict; default
`false`, so pass 1 is bit-identical to its legacy behaviour).

- `S.E_free` — target names, unconditionally blocked (legacy).
- `S.epsilon` — scalar threshold, default `Inf`.
- `S.rules` — target element name → predicate; **overrides** `E_free`/`epsilon`
  for that element (`check_allowed.m:31-35`).

A predicate is a recursive `.type`-tagged struct:

```
pred ::= {uncertainty_free} | {norm_threshold, epsilon}
       | {conjunction, children} | {disjunction, children} | {negation, child}
       | {source_specific, entries: [{source, predicate}…]}
```

Example, `examples/scoping_examples/scoping_01_automotive.m:58-62`:

```matlab
rules.T_motor     = norm_threshold(0.10);
rules.T_motor_max = uncertainty_free();
rules.K_min       = uncertainty_free();
S = scoping_rule({}, Inf, rules);
```

## 4. Where rules are declared

**In code. Never in data.** No corpus JSON in either repository contains a
scoping key — zero hits across SEAMS, v1 and v2. No manifest either. SEAMS
declares them in eight `examples/scoping_examples/scoping_0*.m` drivers; MMSCORE
only in `tests/`. Every production path builds `scoping_rule({})`
(`make_run_opts.m:13`).

Consequently **only `uncertainty_free` has ever run against a corpus**, via
`enforce_to_safety` and `rq3_gate.m:57`. `norm_threshold`, the combinators and
`source_specific` are exercised by unit tests only. That is unchanged by the
two-pass work.

## 5. What a rule ranges over

**One target element.** In pass 1, once per incoming edge; in pass 2, once per
element. `source_specific` refines the key to the (source, target) pair; a
non-matching source *falls through* rather than blocking
(`check_allowed.m:31-45`). No form quantifies over a model, relation type, or
path.

### `source_specific` is more correct in pass 2, and it is the same grouping defect as before

In pass 1 the gate sees one edge and keys on that edge's source, so a source
reaching the element along several paths is judged **once per path**. In pass 2
`delivered_extent` groups by source, so it is judged **once per source, against
its own total contribution `A_e(s)`** — which is what the predicate means.

This is the same defect the reconvergence fix corrected for attribution
(`RECONVERGENCE_FIX.md` §2): `query_backward` returns one entry per path, and
treating those entries as independent is what made `d_disc_cold` count twice.
Pass 1 still has it, structurally, because it cannot see the other paths yet.
Measured: `d_disc_cold` reaches `c_max` along **2 paths** and appears **once**,
at `A_e = 1.20363` (`tests/test_two_pass_rules.m`).

## 6. How violation is evaluated

| | quantity | when | constraints | aggregates paths |
|---|---|---|---|---|
| **pass 1, naive** (default) | `norm(F·G_src)`, whole block | pre-propagation | **no** | no |
| **pass 1, `exact_magnitude`** | `r_e` at the target row (`SEMANTICS.md` §7) | pre-propagation | yes | no |
| **pass 2** | delivered image at the element | post-propagation | yes | **yes** |
| *verification*, `correctness_check.m:53-59` | `lp_marginal_radius` on `e.z_ref` | post-writeback | yes | n/a |

Two conventions carried over into both modes, and one caveat:

- **Conservative-empty.** An absent magnitude blocks (`evaluate_rule.m:16-21`).
- **`negation` inverts that fail-safe.** It is a plain complement
  (`evaluate_rule.m:59`), so `negation(uncertainty_free())` with no magnitude
  evaluates to **allow**. Recorded, not fixed.
- **Pass 1 still never accumulates.** §2 above.

## 7. Boolean combinators

`and`, `or`, `not` exist; **`implies` does not**. `conjunction`/`disjunction`
require ≥2 children; `negation` exactly one. Violation: conjunction if *any*
child fails, disjunction if *all* fail, negation if the child *passes*.

**Blame is already complete and works in both modes.** `block_reason.m:65-160`
runs a parallel *non*-short-circuiting evaluator returning a recursive
`.passed`/`.children` tree, attached as `event.block_reason.rule_evaluation`.
Pass 2's `compute_predicate_enforcement` returns the analogous per-element
`.reason`, and for `source_specific` names the offending source and its `A_e(s)`.

## 8. Relationship to the 28 certified parts

A certified part is a **name**; a rule is a **predicate**. `enforce_to_safety.m:22-27`
is the single place the former becomes the latter, and it always produces
`uncertainty_free()`. Three layers over one name:

| concept | object | quantity |
|---|---|---|
| certified part | a symbol | — |
| scoping rule | predicate on that symbol | pass 1 per-edge, or pass 2 delivered |
| `certified_extent_lp` | the **bounded quantity** behind it | LP-exact, post-writeback |

`uncertainty_free` is strictly stronger than the certified bound — it demands
zero, not conformance. **"Stay inside the certified interval" was previously not
expressible**; under pass 2 it becomes expressible, because the delivered `r_e`
at the element is directly comparable to the bound. That is the capability the
corpus-derived threshold needs.

## 9. Limitation — single-shot, and iteration is not sound here

`runTwoPass` evaluates **once**, blocks, re-propagates and verifies. It does not
iterate, and a fixpoint is not safe to assume on this corpus for two independent
reasons, neither addressed:

- **`negation` inverts the direction.** Blocking removes inflow, so images
  shrink; for `uncertainty_free` and `norm_threshold` that can only turn
  violated → satisfied, and a loop would converge. `negation(norm_threshold(ε))`
  is satisfied *when `r_e > ε`*, so shrinking can turn satisfied → violated and
  the loop can oscillate (`evaluate_rule.m:59`).
- **Shrinking one source can widen another element.** `simple_repair`'s
  `solve_joint_shrink` documents signed contributions explicitly — *"negative =
  shrinking root i grows part c through pooled-constraint coupling"* — so
  monotonicity fails even without `negation`, through `andSelective`'s shared
  constraint rows.

A fixpoint therefore needs a termination guard and a stated policy. If
`out.verify.still_violated` is non-empty, that is a reportable outcome, not
something the runner retries.

Also out of scope, and worth doing: `method_targeted`, `method_block_all`,
`method_targeted_repair` and `runTwoPass` are now four instances of one loop
with different pass-2 derivations. They are **not** unified.

## 10. Which is a capability, which is infrastructure

**Architect capabilities** — the preflight checker
(`check_scoping_consistency.m:1`, entry `runScenario.m:53`, opt-in and default
**off**, used by no RQ gate), the scoping report (`print_scoping_report.m:1`),
edit admission (`editAdmission.m:1`), incremental re-analysis
(`incrementalReanalysis.m:1`), `query_forward`/`query_blocked`/`block_reason`,
and `certified_extent_lp`. Pass 2 belongs here too: it answers *"is this design
admissible"*, which is the question an architect has.

**Evaluation infrastructure** — `design_freedom_kept`, `correctness_check`,
`sources_per_certified_part`, `apply_tightening_collateral`,
`run_attribution_exactness`, `run_freedom_comparison`, and all of
`phase2-gate/`.

The boundary case is `enforce_to_safety` and the four `method_*` strategies.
`block_all`, `tighten_all` and `tighten_topk` exist only as *comparators* for
`targeted` — no architect would block every intermediate node on every backward
path. Only `method_targeted` is a capability; the rest are the control arm, and
`enforce_to_safety` is the seam between the two worlds.
