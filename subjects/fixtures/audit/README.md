# Rule-audit fixtures (hand-derived, written before any implementation ran)

Each `*.json` file is one fixture: a small architecture, a rule set, the
expected audit decision, and the hand derivation. The expected decisions were
derived on paper from the semantics below. No code produced them. A mismatch
between an implementation and a fixture is reported as a finding. The
expectation is never edited to match an implementation.

## Semantics the expectations assume

These are the answers of 2026-09-30 to the stop report on `rule-audit`, plus
the conventions marked **[C]**. Those conventions were chosen here and are
flagged for approval.

### Elements and sources

- An element has `band` (it declares its own uncertain set, true or false) and
  `value` (a fixed numeric value, or null).
- A **physical relation** has `kind: "physical"`. A **rule edge** has
  `kind: "rule_edge"` (operator `<=` or `>=`, `bounded` = the physical
  quantity, `bound` = the specification threshold).
- The **relation graph** is the graph of physical relations only (SEMANTICS
  §12.3). Rule edges are excluded.
- A **root** is an element that is the target of no physical relation.
- A **source** is a root with `band: true`. **[C]** A root that has only a fixed
  `value` is not a source.
- `s` **reaches** `e` if there is a directed path from `s` to `e` in the relation
  graph. `s` reaches itself.

### Readings (per element e)

- **Arriving `r_e`:**
  - defined if e is a source or has a defining physical relation;
  - otherwise it is 0 if e has a fixed `value`;
  - otherwise it is undefined.
- **Retained `rho_e`:** defined iff e has at least one declared **value
  limit** and every limit's bound is a fixed value. A defining relation is
  **not** required, so a root (source) with a limit has a defined retained
  reading. Otherwise it is undefined. (OQ-12, revised twice on 2026-10-01: it
  first read "a defining relation and `band: true`", then "a defining
  relation and a value limit".)
  - A value limit is a rule edge (`<=` or `>=`) with e on the `bounded` side.
  - A declared band, derived or not, never defines `rho_e`.
  - A spec bound's retained reading still passes through to its bounded
    quantity (mapping rule 1), and that quantity has the limit by
    construction.
- An empty `L_e ∩ D_e` cannot be decided before propagation. The audit assumes
  every reading it treats as defined is defined, and says so in its output.

### Facts for one base element e

Here `s` ranges over sources.

```
a_e(s) >= 0
a_e(s) = 0                              if s does not reach e
a_e(lambda) >= 0
a_e(lambda) = 0                         if no nonlinear relation lies upstream of e
                                        AND e's own defining relation (if any) is linear
0 <= rho_e <= r_e <= sum_s a_e(s) + a_e(lambda)
```

Facts about an undefined reading are omitted. If `r_e` is the valid zero of a
fixed-value element, then `r_e = 0`.

### Mapping to the effective element (exact identities only)

1. **Specification bound.** Suppose `t` is the `bound` of exactly one rule edge,
   and that edge's `bounded` is `x`. Then every quantity of `t` equals the
   corresponding quantity of `x`: `r`, `rho`, every `a(s)` and `a(lambda)`.
2. **Several rule edges into `t`** (bounded elements `x_1..x_n`): `r_t =
   max_i r_{x_i}`. It is encoded atom by atom, and the encoding is exact:
   - `r_t <= eps` becomes `AND_i r_{x_i} <= eps`;
   - `r_t > c` becomes `OR_i r_{x_i} > c`.

   **[C]** `rho_t` and `a_t(s)` for such a `t` are not specified. A rule that
   uses them is reported `not_modelled` and is not decided.
3. **Single affine relation.** Suppose `v` is the target of exactly one physical
   relation, that relation is `affine`, and it has exactly **one** input
   element `u`: `v = m*u + c`. **[C]** A fixed-value element counts as an input
   element, so `z = s1 + k` has two inputs and is not mapped.
   - Then `r_v = |m| r_u`, `a_v(s) = |m| a_u(s)` and `a_v(lambda) = |m| a_u(lambda)`.
   - If `m = 0`: `r_v`, `rho_v` and every `a_v` are 0.
   - **[C] `rho_v` is NOT `|m| rho_u` for `m != 0`.** `B_v = L_v ∩ D_v`, and
     `L_v` is not the image of `L_u`. So `rho_v` stays `v`'s own variable, with
     the facts `0 <= rho_v <= r_v = |m| r_u`. It is defined if `v` has a value
     limit (OQ-12; previously `band: true`). The same holds for `m = 0`.
     Counterexample to the scaling: take `s` in `[-1,1]`, `u = s`
     with `L_u = [-1,1]`, and `v = 2u` with `L_v = [-1,1]`. Then
     `rho_u = 1`, while `rho_v = hw([-1,1] ∩ [-2,2]) = 1 ≠ 2`.
4. Mappings are applied transitively. An element that none of them maps is its
   own **base element**.
5. **Groups.** Two rules are in one group if their mapped formulas share a base
   element. The union-find is over base elements, and the retained variable of
   a rule 3 element is anchored to `u`'s base. An element mapped to the
   constant 0 anchors its own group. All the rules of a group are decided
   together, with the facts of every base element in the group. Groups are
   named by their sorted base-element list.

### Rule status

- **undefined:** the rule uses a reading that is undefined for its element
  (OD2). This holds under `or` too. One undefined reading makes the whole rule
  undefined. Reasons:
  - `ret_no_specification`: no value limit (OQ-12; replaces `ret_no_own_band`;
    `ret_no_defining_relation` is retired)
  - `ret_limit_not_fixed`: a limit's bound is not a fixed value
  - `arr_undefined_no_value`
  - `malformed_src`: a name in S is not a source; this is also a rule-set defect
- **not_modelled:** see mapping rule 2.
- Undefined and not_modelled rules are excluded from every group decision.
  They are never premises.

### Decisions per group (defined rules only)

- **contradiction:** `facts AND all rules` is unsatisfiable. `mus` lists
  **every** minimal unsatisfiable subset of rules. The facts are always
  included and are not listed.
- **Redundancy of rule q:** `facts AND (other rules of the group) AND NOT q`
  is unsatisfiable.
  - **[C] vacuous:** q is redundant **and** `facts AND NOT q` alone is
    unsatisfiable.
  - **[C] not_assessed:** the group is contradictory. Every rule would then be
    redundant trivially, so redundancy is not reported.
  - Otherwise: `redundant` or `irredundant`.
- **Equivalence classes:** in a non-contradictory group, `q1 ~ q2` if
  `facts AND q1 AND NOT q2` and `facts AND q2 AND NOT q1` are both
  unsatisfiable. Classes of size >= 2 are listed, sorted.

`NOT` is only used inside the checker:

| formula | its negation |
|---|---|
| `mag_k(eps)` | `u_k > eps` |
| `nondeg_k` | `u_k <= 0` |
| `src_S(eps_s)` | `OR_s a(s) > eps_s` |
| `and` | `or` of the negated arguments (De Morgan) |
| `or` | `and` of the negated arguments (De Morgan) |

### Unknown gain (added 2026-09-30, with F14)

A relation whose map the conversion cannot read has `form: "unknown_gain"`.
An example is a declared input that the expression text does not mention and
that has no declared `affine_coeff`. An unknown in the conversion may only
drop facts, never add them:

- the relation is never used for the mapping;
- its edges stay in the relation graph, so its inputs' sources still reach
  the target. Only `a(s) >= 0` is known, and `a(s) = 0` is never inferred from
  this relation;
- it is not known to be linear, so `a(lambda) = 0` is not asserted at or
  below it.

A relation may carry `issue` (text). Every rule whose element depends on such
a relation gets that text in its output note. "Depends on" means the relation
targets the rule's element, or targets an element reached from it backwards
through rule edges (bound to bounded) and physical relations (target to
inputs). Expected outputs may state `corpus_issue: true|false` per rule.

### Undecided and conditional decisions (P-A1, 2026-10-01)

- **Clause decisions are certified in exact arithmetic** (`audit/PREREGISTRATION.md`
  P-A2, which replaces P-A1's thresholds):
  - feasible iff a candidate point satisfies every row exactly;
  - infeasible iff a multiplier vector verifies exactly;
  - undecided iff neither does.
  - An undecided all-rules query gives `contradiction: "undecided"` for the
    group, and `redundancy: "undecided"` for each of its rules.
  - An undecided redundancy query gives `redundancy: "undecided"`.
- **Conditional on definedness:** a `redundant` or `vacuous` rule that
  contains a ret atom, and every member of an equivalence class with such a
  member, is reported with `conditional_on_definedness = 1`. Expected outputs
  may state `conditional: true|false` per rule. Contradictions are never
  conditional.

## File format

```
elements   : [{name, band, value}]
relations  : [{id, kind:"physical", target, inputs:[..], form:"affine", coeffs:[..], offset}
              | {id, kind:"physical", target, inputs:[..], form:"nonlinear", expr}
              | {id, kind:"physical", target, inputs:[..], form:"unknown_gain", expr}
              (any relation may add  issue: "<text>")
              | {id, kind:"rule_edge", bounded, bound, operator}]
rules      : [{id, element, phi}]
phi        : {op:"mag", k:"arr"|"ret", eps} | {op:"nondeg", k} | {op:"src", eps:{source:eps_s}}
           | {op:"and", args:[phi..]} | {op:"or", args:[phi..]}
expected   : rules  : {id: {status, reasons?, group, redundancy}}
             groups : [{base_elements, rules, contradiction, mus, equivalence_classes}]
derivation : the hand derivation
```

`src` with several sources is the conjunction of single-source atoms.
