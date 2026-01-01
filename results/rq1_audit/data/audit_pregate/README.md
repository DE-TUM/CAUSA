# Rule-audit outputs

One CSV per run, one row per rule.

| file | run |
|---|---|
| `fixtures_run.csv` | the audit on every file in `audit/fixtures/` |
| `fixtures_compare.txt` | the comparison with the hand-derived expectations; an expectation is never adjusted |
| `v2_arr.csv` | the declared v2 rule sets, every mag/nondeg atom read as arr |
| `v2_ret.csv` | the same, read as ret |

## Shared conversion (read before comparing implementations)

The MATLAB checker and the independent Python implementation read the **same
converted inputs**, `audit/inputs/v2_<reading>/*.json`. Both are produced by
one converter, `audit/tools/v2_to_audit.py`, from the corpus and the rules in
`experiments/declared_rules.m`. So agreement between the two implementations
checks the **decisions**, not the conversion. The Python session checks the
conversion separately.

## Columns

- `group`: the base elements a rule was mapped to. Rules in one group are
  decided together.
- `status`: `defined`, `undefined` (OD2) or `not_modelled` ([C3]).
  `reasons` says why.
- `decision`, one of:
  - `contradiction` (the rule is in a minimal unsatisfiable subset);
  - `in_contradictory_group_not_in_mus`;
  - `redundant`, `vacuous` or `irredundant`;
  - `undefined` or `not_modelled`.
- `minimal_unsat_subsets`: every MUS of the group.
- `equivalence_class`: the rules mutually implied under the facts.
- `near_boundary`: a deciding slack `t*` was in `[1e-10, 1e-8]`, or an
  infeasible clause's violation `v*` was `<= 1e-8`. The exact Python
  cross-check settles these.
- `dnf_size_all_rules`: the DNF size of the conjunction of the group's rules.
  `dnf_size_max_query` is the largest DNF of any query made for the group.
- `runtime_s`: wall time for the whole group.
- `assumption`: set on rules that use the retained reading. The audit assumes
  that reading is defined (`L_e ∩ D_e` non-empty), which cannot be decided
  before propagation.
- `corpus_issue` / `note`: the rule's element depends on a relation marked as
  a known corpus issue (unknown gain; tracker step 11, DeltaIoT A7). Such rules
  are reported separately, not as findings.

The checker is sound per group and incomplete across elements. The only
cross-element links it models are the spec-bound pass-through and the
single-input affine mapping.
