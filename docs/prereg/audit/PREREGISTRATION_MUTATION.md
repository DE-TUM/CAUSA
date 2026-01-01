# Rule audit, Step 4: pre-registered mutation operators and cost measure

Written and committed **before** the generator exists and before any mutant
is run. The unmutated v2 results (`audit/out/v2_{arr,ret}.csv`, `3b11c26`)
are the baseline. The generator is `audit/tools/mutate_v2.py`; it is
deterministic (no randomness) and applies every operator **exhaustively** to
every site where it applies, so the number of mutants is determined, not
sampled.

## Sites and the base element

- A **site** is a (reading, rule-carrying element `e`) pair of the
  converted v2 inputs (`audit/inputs/v2_<reading>/`).
- The generator computes `base(e)` itself, by the mapping rules of
  `audit/fixtures/README.md`:
  - follow a single rule edge from bound to bounded;
  - follow a single-input `affine` equation to its input, provided that the
    input's arrival is defined.
- It also computes:
  - `S(e)`: the sources that reach `base(e)` in the physical graph;
  - `lamzero(e)`: true when no non-affine (nonlinear or unknown-gain)
    relation lies at or above `base(e)`.
- A rule is **defined at baseline** if its `status` is `defined` in the
  baseline CSV of that reading.
- **One mutant = one domain's rule set + the rules one operator adds at one
  site.** Nothing in the original rules is changed or removed.

## Operators

`k` is the run's reading: arr in `v2_arr`, ret in `v2_ret`. `q` is an existing
rule, and `m`, `m1`, `m2` are injected rules.

| op | class | applies to | injects | expected |
|---|---|---|---|---|
| **M1** | contradiction | every compound rule `q = mag_k(ε) ∧ nondeg_k` defined at baseline | `m = mag_k(0)` on `q`'s element | group contradictory; MUS set exactly `{{q, m}}` |
| **M2** | contradiction through the facts | every site whose `k` reading is defined at baseline (some mag/compound rule on `e` defined) and with `S(e)` non-empty | `m1 = nondeg_k` and `m2 = src_{S(e)}(0,…,0)` on `e` | if `lamzero(e)`: group contradictory, MUS set exactly `{{m1, m2}}`. If not: **control**, no contradiction; `m1` and `m2` irredundant |
| **M3** | redundancy (weaker bound) | every mag or compound rule `q` with bound `ε > 0`, defined at baseline | `m = mag_k(2ε)` on `q`'s element | `m` redundant (not vacuous); `q` keeps its baseline decision |
| **M4** | redundancy through the sum fact | every mag rule `q = mag_k(ε)` (kind mag) defined at baseline, with `S(e)` non-empty | `m = src_{S(e)}(ε_s)` with `ε_s = ε / 2^⌈log2 |S(e)|⌉` (exact in binary) for every `s` | if `lamzero(e)`: `q` redundant (not vacuous), `m` irredundant. If not: **control**, `q` keeps its baseline decision, `m` irredundant |
| **M5** | vacuous (unreachable source) | every site where some source of the domain does not reach `base(e)` | `m = src_{s}(0)`, with `s` the alphabetically first such source | `m` vacuous |
| **M6** | redundancy through `rho <= r` | arr run only: every mag rule `q = mag_arr(ε)` defined at baseline whose element's ret reading is defined (the same rule id is defined in the ret baseline) | `m = mag_ret(ε)` on `q`'s element | `m` redundant (not vacuous); `q` keeps its baseline decision |
| **M7** | equivalence (duplicate) | every rule defined at baseline | `m` = a copy of `q` | `{q, m}` is an equivalence class; both redundant |

**Amendment A1 (2026-10-01). It was made while the generator was being
designed, before any mutant was generated or run, and is disclosed here.** The
M2 row's "MUS set exactly `{{m1, m2}}`" is incomplete. Any compound rule
`q = mag_k(ε) ∧ nondeg_k` defined at baseline and in the same group as `e`
also contradicts `m2`, because `m2` forces `u_k <= 0` and `q` requires
`u_k > 0`. The M2 expectation, when `lamzero(e)` holds, is therefore:

```
MUS set = {{m1, m2}} ∪ {{q, m2} : q a compound rule of the same group, defined at baseline}
```

Here "same group" means the same `base(e)`. Nothing else changes.

**Amendment A3 (2026-10-01). It was made while the generator was being
written, before any mutant was generated or run, and is disclosed here.** The
M2 control expectation ("`m1` and `m2` irredundant") ignores the other rules
of the group. With `a(lambda)` free, `m2` bounds no reading, so in the control
case:

- `m1 = nondeg_k` is **redundant** if the group has a compound rule
  `q = mag_k(ε) ∧ nondeg_k` defined at baseline, because `q` implies `m1`.
  Otherwise it is irredundant.
- That compound rule `q` becomes **redundant** if the group also has a mag
  rule `mag_k(ε')` with `ε' <= ε`, defined at baseline: `q`'s mag part follows
  from that rule, and its nondeg part follows from `m1`. Otherwise `q` keeps
  its baseline decision.
- `m2` is irredundant: no other rule bounds any `a(s)`.

In v2 there is exactly one M2 control site, `deltaiot/SNR_m4_gw` in the arr run
(the ret readings there are undefined). Hand derivation, group
`SNR_m4_gw`, `a(lambda)` free:

| rule | expectation | reason |
|---|---|---|
| R-IOT-1 `mag(0.3)` | irredundant | witness `r = 0.5`, all `a(s) = 0`, `a(lambda) = 0.5` |
| R-IOT-2 `mag(1) ∧ nondeg` | redundant | `r > 1` contradicts R-IOT-1, and `r <= 0` contradicts `m1` |
| `m1` | redundant | implied by R-IOT-2 |
| `m2` | irredundant | witness: one `a(s) = 1`, `r = 0.2` |

There is no equivalence class.

**Amendment A4 (2026-10-01, reviewer finding 4; after the mutant runs,
definitional only).**

- **The oracle is the full expected set, not the injected label.** Each
  mutant's `expected` block fixes:
  - the status and decision of **every** rule, original and injected;
  - the mutant group's complete MUS set;
  - every equivalence class that contains an injected rule;
  - "no MUS and no equivalence class" in every other group.

  Checked mechanically on the published set (`2f161ce`): 227 of 227
  expected blocks are complete in this sense. They encode 129 changed
  decisions of original rules, the side effects the mutations create
  (e.g. A1's `{q, m2}` MUSes, A3's control redundancies, and
  `in_contradictory_group_not_in_mus`). No expectation is re-derived and no
  mutant changes.
- **False report (restated):** any reported defect outside that full
  expected set. Examples are a MUS, an equivalence class, a redundancy or
  vacuity, or a changed decision of any rule that the expected outcome does
  not contain. A defect that the expected set contains but the checker does
  not report is a miss.
- **Scope of "genuine":** genuine with respect to the audit semantics
  (`fixtures/README.md`). The checker is sound per group and incomplete
  across elements by design; no operator injects a cross-element defect
  outside the modelled mappings.
- **Under P-A1:**
  - an `undecided` decision on a mutant counts as a **miss** if the expected
    set names that decision, and as a **false report** otherwise;
  - redundancies of rules with ret atoms carry
    `conditional_on_definedness = 1` and are counted separately.

**Amendment A5 (2026-10-01). A scoring rule changed AFTER seeing the result;
recorded as such.**

- **Found after the run, not before.** A4 contradicts itself. Its definition
  says a false report is "any reported defect outside that full expected set".
  Its added clause says "an undecided decision ... counts as a miss if the
  expected set names that decision, and as a false report otherwise". The
  contradiction surfaced only after the P-A2 run (`32323a1`). There, three
  decisions were undecided, and the scorer, which implemented the added
  clause, put two of them in the false-report column.
- **Resolution: no new rule.** A4's own definition is binding, and its added
  clause is withdrawn:
  - an undecided decision is an **abstention**, not a reported defect;
  - a **false report** is a reported defect (contradiction, a
    contradiction-group label, a MUS, redundant, vacuous, or an equivalence
    class) outside the full expected set;
  - an undecided decision on a rule the operator's row names still means
    that defect is **not detected** (a miss);
  - every undecided decision is counted in its own column, next to the
    false-report column.
- **Both numbers are kept in `audit/out/SUMMARY.md`:**
  - 0 false reports under the definition;
  - 2 if abstentions are scored as false reports.

  The three undecided rows are named there.

Notes on the expectations:
- In a contradictory group, every other defined rule of the group has
  redundancy `not_assessed`. Its decision is
  `in_contradictory_group_not_in_mus`, because the baseline has no
  contradiction.
- Under M2 with `ret`, the contradiction runs through
  `rho <= r <= Σ a + a(lambda)`.

## Detection and false reports (per operator)

The **expected outcome of a mutant** consists of two parts:

- the operator's row above;
- for every original rule not named in that row, its baseline decision
  (adjusted only by the contradictory-group note above).

The expectation covers all of:

- `status`
- `decision` (`contradiction`, `in_contradictory_group_not_in_mus`,
  `redundant`, `vacuous`, `irredundant`, `undefined`)
- the group's MUS set
- every equivalence class that contains an injected rule

Per mutant, two things are scored:

- **detected**: every finding named in the operator's row is reported
  exactly. For a control mutant, this means that no contradiction is
  reported.
- **false report**: any reported item that differs from the expected
  outcome, beyond the operator's row. Examples are an extra MUS, an extra
  equivalence class, or a changed decision of an original rule. A false
  report is listed in full and never explained away. It counts as wrong only
  after the Python implementation and a hand review agree that it is.

Reported per operator:
- mutants;
- detected;
- not detected;
- mutants with at least one false report;
- the controls, counted separately.

## Propagation steps saved (cost)

The audit runs before propagation. Without it, a post-propagation
conformance check would first have to propagate the rule's element. One
**propagation step** is one application of one corpus relation: one binary
`consistency_relations` entry, which is the unit the pipeline fires. Per
mutant, two counts are reported. Both are computed statically from the
corpus structure. They are counts of relation applications, not measured
times.

- **`steps_closure`** = the number of binary physical relations whose target
  is in `Anc(base(e)) ∪ {base(e)}`, plus the rule edges into `e`. This is the
  propagation needed before the defective rule's element can be checked after
  propagation.
- **`steps_full`** = the number of all binary relations of the domain,
  physical and rule edges together. This is one full scenario run, which is
  how the pipeline propagates.

**Amendment A2 (2026-10-01). It was made before any mutant was generated or
run, and is disclosed here.** `steps_closure` as written above counts
relations into `Anc(base(e)) ∪ {base(e)}`. That misses the single-input affine
relations between `base(e)` and the quantity actually checked, which a
post-propagation check must also fire, so it contradicts the measure's own
rationale. Corrected definition: let `x(e)` be the element reached from `e`
through rule edges only (the bounded physical quantity; `x(e) = e` if `e` is
not a bound). Then

```
steps_closure = #binary physical relations with target in Anc(x(e)) ∪ {x(e)}
              + #rule edges followed from e to x(e)
```

A defect found before propagation saves `steps_closure` steps for the targeted
check and `steps_full` for a full run. Control mutants (no defect) save
nothing and are not counted.
