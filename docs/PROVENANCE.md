# Provenance

The package was copied from the source repository, which stays the source of record and was not changed. Every file came from a git ref as a raw blob (`git ls-tree` + `git cat-file`) and was checked to equal its git blob byte for byte.

## Sources

| ref | commit | on an eval tag | used for |
|---|---|---|---|
| `icsa2027-eval-a12` | ffe23af | yes | A11/A12 runners and results, figures, tests, `src` files not changed by A6–A9 |
| `icsa2027-eval-a9` | e84ad85 | yes | `approach/` (src, `p3_*`, replay), A6/A8/A9 runners and results, nonlinear fixtures, `docs/amendments` |
| `icsa2027-eval` | 01d3edf | yes | corpus, CoCoME, UncertainTree, fixtures, A5 records, `prop1` records, rule files |
| `msl-rules` | 75574ff | **not on an eval tag** | MSL scenarios, `rq3_spec` (incl. the 62-rule file `rules_v021.csv`), rule protocol, MSL construction scripts |
| `msl-eval` | 4dfceb1 | **not on an eval tag** | MSL Part B records (`results/rq4_adjust/data/msl_partB`) |
| `fig-restyle` | 22cb363 | **not on an eval tag** | `t3_joint.tex`, `make_table3.py` |
| `a5-fixture-strategies` | c8e8400 | **not on an eval tag** | fixture cross-check record (`results/rq4_adjust/data/a5_fixture_strategies/coupled_fixtures.md`), read by `make_table3.py` |

Tag the rows marked "not on an eval tag" before the artefact freeze. The exact full commits are in `eval/common/record_map.json`.

## Vendored and referenced dependencies

- **iFS core (ifscore), copied.**
  - Location: `approach/extern/ifscore`.
  - Source: `<anonymized-repository>/ifscore.git` at `84262bf68497d7f5baedadb29583777ba3ac6b1b36ba4c36b7903edf11aed764`, all 1 234 tracked files, no `.git`.
  - Pin record: `CORE_COMMIT` and `CORE_MANIFEST.sha256` (SHA-256 of every file at import).
  - `mmscore.coreRoot` and `mmscore.runProvenance` read the pin from these via `mmscore.vendoredCore`. A missing or changed file is the error `mmscore:coreRoot:vendored_manifest`. So stamps written in this package read `core=84262bf68497 pin_ok=1` only when the files on disk match the manifest.
  - This is the one change in `approach/` that is not a path.
  - It changes only the pin check of the vendored core and no computed value. The four smoke tests confirm this (README, "Rebuild check"): every audit decision, D_e, score, contribution, re-propagated removal and revision plan they recompute equals the tagged record.
- **CORA, by reference only.**
  - Version: CORA v2025.2.0, `https://github.com/TUMcps/CORA/archive/refs/tags/v2025.2.0.zip`.
  - Located through `MMS_CORA_PATH` or `approach/cora_path.local.txt`.
  - At startup the core's `fetch_cora` stops with `mms:cora_version` unless the located CORA is v2025.2.0. As in the source, it also applies its idempotent R2025a patch (`patch_cora`) to that install.
- **Modelica Standard Library, by reference only.**
  - Source: `https://github.com/modelica/ModelicaStandardLibrary` at `4c40388dde27ccb6702cea876adbf54c76d75b97` (2026-09-10, `package.mo` version "4.2.0 dev"); `sh tools/msl/fetch.sh <dir>` fetches it.
  - The 11 example systems are classes inside `Modelica/`. Their converted scenarios are `subjects/msl/scenarios`, which is all the runs read; only the construction scripts (`subjects/msl/construction`) need the library.

## Results: where each record came from

`stamp` is the analysis commit in the record's provenance line, and `pin_ok=1` holds for all of them. "sidecar" means the source record carries no stamp; a `<file>.provenance.txt` beside it names the ref, the path and the last commit that changed it.

| results path | source | stamp |
|---|---|---|
| `rq1_audit/data/corpus_rules/` | a12: `eval_fix/batch_v21/out_rules_v21/` (run_batch.sh stage `rules`: `declared_rules.m`, `rq1_intended.m`) | 1519bd5; SHA-256 manifest `MANIFEST.tsv` |
| `rq1_audit/data/audit_v2run/`, `audit_v21run/` | a12: `audit/out_v2run`, `audit/out_v21run` (incl. the 227 mutants) | ca11e0f, fadd4f9, 1f84de2, ea88d7a, … |
| `rq1_audit/data/audit_pregate/` | a12: `audit/out` (run at 5e0f75a, before the confirmation gate) | sidecar |
| `rq1_audit/data/ut/` | a12: `results/a11` (five-rule audit, four-rule audit), `results/a12/audit_four*` | in `*_groups.json` and logs: 8c6e0c5, 0171539, 174be7f; CSVs sidecar |
| `rq2_unfold/data/fixtures_final/` | a12: `results_v21/fixtures_final` (149 graded checks) | f80429e |
| `rq2_unfold/data/phase2/` | a12: `eval_fix/phase2/out/{oracle_compare,subjects_state,*_flint}.csv`, `results_v21/v21/v21_flint.csv` | `v21_flint` df9baae; the rest sidecar |
| `rq2_unfold/data/msl_partA/` | a12: `results/a11/msl_partA` (Part A at the A9 code; 0 differences to 4dfceb1) | e84ad85 |
| `rq2_unfold/data/ut/` | a12: `results/a11/{unfold.csv, unfold_module.json, score.json}` | 8c6e0c5, e01481a |
| `rq3_score/data/` | a12: `results/a12/{attribution, attribution_summary, msl_single_source}.csv` | header "A12 task 2 at 174be7f" with every source stamp |
| `rq4_adjust/data/a5/` | eval: `results_v21/a5` (A5 batch: single-source arm, joint arm, greedy by contribution, coupled fixtures, accounting) | 3b24467 (runs), beeefa8 (reports) |
| `rq4_adjust/data/msl_partB/` | msl-eval: `eval_fix/msl_eval/out_v021` | 65bef29 |
| `rq4_adjust/data/global_search/refined_stage2c/` | a9: `results/a9/stage2c` (refined, both seeds) | beb519f |
| `rq4_adjust/data/global_search/exact_stage3c/` | a9: `results/a9/stage3c` (exact branch and bound, MATLAB verification) | tapes 2cfa809, code 5d0d0c7, verify ec4a07f |
| `rq4_adjust/data/global_search/tapes_stage1/` | a9: `results/a9/stage1` | sidecar (stamped in A9.md: 2cfa809, pin_ok=1) |
| `rq4_adjust/data/global_search/stage5c_*.csv` | a9: `results/a9/stage5c_*` | header "built at 036e023" |
| `rq4_adjust/data/shaped/` | a9: `results/a8/step7*` | 1569a56 |
| `rq4_adjust/data/prop1/` | eval: `results_v21/prop1` | as stamped in the files |
| `rq4_adjust/data/ut/` | a12: `results/a11/landscape_*.csv` | header "A11 landscape at e01481a" with the A5 UT stamps |
| `rq4_adjust/tables/t3_joint.tex` | fig-restyle | — |

**Excluded.** `eval_fix/phase2/out/hinge_flint.csv` is stamped `(DIRTY WORKING TREE)`. Nothing refers to it except its own fixture script (`fixtures_hinge/derive_hinge.py`). The "96 of 96" 128-bit count comes from `fixtures_flint` (9), `subjects_flint` (2) and `msl_flint` (85).

## Remainder mode of every paper number

| numbers | records | remainderMode |
|---|---|---|
| RQ3 single-source arm, RQ4 joint arm (CAUSA-joint, coefficient-joint ablation, tighten-all, greedy largest band, exhaustive), Table "joint repair", coupled fixtures F1–F3 | `rq4_adjust/data/a5` | **fixed** (the A5 batch ran before amendment A6) |
| RQ4 ordered revision: CoCoME 1.88 and the corpus | `rq4_adjust/data/a5/*/…_runs.jsonl` (`greedy_contrib`) | **fixed** |
| RQ4 ordered revision: the 62 MSL proposals | `rq4_adjust/data/msl_partB/msl_runs.jsonl` (`greedy_contrib`) | **fixed** (ran before A6) |
| RQ4 global search: certified optimum and lower bound (CoCoME 1.87305 / 1.85631; the MSL subjects) | `global_search/exact_stage3c` | none: branch and bound on the tape replay. Its seeds include the refined result |
| RQ4 refined search (seeds for the global search; stage-5c "refined" column) | `global_search/refined_stage2c` | **shaped** (the A8 shaped program relative to the base) |
| Stage-5c "shaped" column | `shaped/a8_step7` | **shaped** (`step7_plan_shaped.json`); fixed and scaled plans beside it |
| RQ3 attribution accuracy (N, M, X; Y of 62) | `rq3_score/data` | none: r̂ from the counterfactual (`p3_landscape.rhat`), remainder columns held at 1 |
| UncertainTree landscape | `rq4_adjust/data/ut` | none: affine, r̂ = 5 k_caliper + 3 k_disc |

Every runner in `eval/` that calls the revision harness sets the mode in its config: `eval/*/*/configs/*.json`, `eval/rq4_adjust/global_search/config.json`, `eval/rq4_adjust/shaped/config.json`. The entry point is `eval/common/harness/run_p3.m`.

## Path rewiring

Every change made after the copy was an exact replacement with an expected count, and the scripts stopped on any mismatch.
- **Kind:** path changes, except the vendored-core pin check, two line-ending fixes and, from causa-rp-0.14, two rule rationale corrections, finding 5 in the corpus rule files and `rule_element` on the 9 v2 tasks, the `invariant_guarantee` output column of the RQ1 rule run and, from causa-rp-0.19, three stale unit-test expectations and one documented skip.
- **Regenerated record:** `results/rq1_audit/data/corpus_rules/rules/rq1_declared_rules_rules_v21.csv` was regenerated at 008007e for that column; its MANIFEST row describes the original. See `results/rq1_audit/README.md`.
- **Data paths:** scenario and fixture paths of the source repository go through `causa_subject` (MATLAB) and `causa_root.subject` (Python). From causa-rp-0.14 the MSL task files name the package copies (`subjects/msl/scenarios/...`) directly.
- **Records:** records the generators used to read with `git show <ref>:<path>` are read from `results/` through `eval/common/record_map.json`.

**Not rewired, kept for reference.** Each of these needs something outside the package:
- `eval/common/make_numbers.py`: it checks stamps against the source-workspace git history.
- `eval/rq4_adjust/global_search/a9_regression.py`: it compares plans across two source checkouts.
- `a9_stage5.py`: superseded by `a9_stage5c.py`; its stage-2b/3b inputs are not copied.
- `eval/rq2_unfold/flint/run_b_v21.m`: a historic regression on an extracted corpus.
- `eval/rq1_audit/mutants/python/{corpus_check, ablate}.py`.
- `subjects/msl/construction/*`: these need the MSL source packages.
- The original shell drivers: `*_original.sh`, `run_a5_main.sh`, `finalize.sh`.

## Provenance stamps

Every record that supplies a paper number carries a stamp, written when the record was written.
- **Form H, one header line:** `# provenance analysis=<sha> [(DIRTY WORKING TREE)] core=<sha> declared=<sha> pin_ok=<0|1> matlab=<version> at=<ISO time>`, written by `mmscore.runProvenance` (MATLAB) or `eval/common/prov.py` (Python). In CSV, TSV, TXT and JSONL it is a leading `#` line that readers skip; in a JSON document it is a top-level `provenance`. A Python output computed from stamped MATLAB outputs copies `core=`, `declared=` and `pin_ok=` from its input and adds `generator=<script>` and `from=<input>`.
- **Form R, one stamp per row:** a `code_commit` column or key, `<sha>` or `<sha>+dirty`.

A number is accepted only if its record is stamped and clean (no dirty marker, `pin_ok` not 0), the stamped commit exists, and every generator of the record is present in that commit. Runs write into git-ignored folders, so an output does not mark its own run dirty; a stamp is never added or edited afterwards.
