# Rule audit, implementation B (Python, exact)

Independent cross-check of the rule-set checker (tracker step 16). Built only from
`audit/fixtures/` (README and fixtures), `SEMANTICS.md`, `audit/SEMANTICS_PROPOSAL.md`,
the converted inputs `audit/inputs/v2_{arr,ret}/` and the v2 corpus JSONs they name.
`audit/matlab/`, `audit/tools/v2_to_audit.py` and `audit/out/` were not read.

Decisions are made with z3 (`SolverFor("QF_LRA")`). Every number is parsed from the JSON
text as an exact rational (`json.load(parse_float=Fraction)`). No tolerance is used anywhere.

| file | role |
|---|---|
| `model.py` | relation graph, sources, reachability, a(lambda) status, effective-element mapping, reading definedness |
| `checker.py` | rule status, encoding, contradiction + every MUS, redundancy / vacuous / not_assessed, equivalence classes |
| `run.py` | `python run.py fixtures`; `python run.py dir <in_dir> <name>` |
| `corpus_check.py` | conversion check from the corpus JSONs: `python corpus_check.py ../inputs/v2_arr` |
| `ablate.py` | negative controls: removes one fact or mapping at a time and lists the fixtures that catch it |

Outputs in `results/`: one CSV per run (`fixtures.csv`, `v2_arr.csv`, `v2_ret.csv`), one row
per rule with its group's contradiction flag, MUSes (`|`-separated, members `+`-joined) and
equivalence classes. `conversion_check.csv` lists (a) effective element, (b) the sources that
reach the element and its effective base, and (c) the non-linear/unknown-gain upstream flag,
converted vs corpus. `conversion_structural_diff.csv` lists element and relation differences.

Every decision assumes that every reading treated as defined is defined: whether
`L_e ∩ D_e` is non-empty cannot be decided before propagation.

## Amendments

**A1 (run 3, 2026-10-01): MUS label mapping.**
- **The mapping.** In a contradictory group, a rule is labelled
  `contradiction` if it belongs to at least one minimal unsatisfiable subset.
  Otherwise it is labelled `in_contradictory_group_not_in_mus`.
- **Reason.** My first pass labelled every rule of a contradictory group
  `contradiction` (my output says `not_assessed` for these). The mutant
  files' `expected` blocks distinguish the two cases. The MUS membership comes
  from my own result. The label is only renamed; no decision changes.
- **Effect.** It accounts for all 23 first-pass differences. After the
  mapping, 227 of 227 mutants match.
- **Recorded.** At the user's request, after the run.
