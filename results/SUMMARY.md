# Numbers reported in the paper

Every number the paper reports, with the record it is computed from. `python results/summary_numbers.py [section]` recomputes all of them from these records (Python 3, standard library only, read-only, a few seconds); each row names its section and the key of the printed line. Run it from the package root.

## Table II: subjects

Each item counted once; relations one per equation. `python results/summary_numbers.py table2`, which runs `subjects/aadl/gates/G2/tools/table2_onerule.py` on the scenario files (also recorded in `results/tables/table2_onerule.csv`).

| subject | models | elements | relations | sources | scoped | rules | source |
|---|---|---|---|---|---|---|---|
| CoCoME | 6 | 8 | 3 | 4 | 1 | 2 | `subjects/cocome/cocome_mms.json`; rules: `eval/common/harness/tasks_original/cocome_RT*.json` |
| UncertainTree | 4 | 35 | 18 | 8 | 1 | 2 | `subjects/uncertaintree/utree_*_mms.json` (15 files); rules: `eval/common/harness/tasks_original/ut_ov.json` |
| AADL systems | 21 | 279 | 102 | 144 (A) / 48 (B) | 36 | 72 | `subjects/aadl/*/` scenario and `rules.json` files |
| Modelica libraries | 1430 | 6186 | 1688 | 259 | 779 | 779 | `results/library/v018/run_full_A_counts.txt` |
| Modeled systems | 60 | 434 | 172 | 208 | 26 | 33 | `subjects/corpus/data/CPS-MMS-dataset/*_mms.json`; rules: `approach/audit/v2_to_audit.py` |

## Libraries

Records in `results/library/v018/`. `python results/summary_numbers.py library`.

| number | value | record |
|---|---|---|
| systems extracted | 82 | `lib_numbers.tex` (`\libSys`) |
| systems with rules | 74 | `lib_numbers.tex` (`\libRuleSys`) |
| rules | 779 | `lib_numbers.tex` (`\libRules`) |
| violated rules | 401 | `lib_numbers.tex` (`\libViol`) |
| violated rules with several sources | 47 | `lib_numbers.tex` (`\libViolMulti`) |
| sources | 259 = 52 from a standard + 207 at the ±10 % default | `lib_numbers.tex` (`\libSrc`); `kmin.csv`, column `tier`, one row per source |
| groups of violated rules that share sources | 96 = 69 certified + 9 confirmed by renewed propagation + 18 unrealizable | `run_full_adjust.csv`: `verdict`, and `nonlinear_quantities` = 0 (certified) or > 0 (confirmed) |
| rules in the unrealizable groups | 80 | `run_full_adjust.csv` (`violated_quantities` of the 18 groups); `lib_numbers.tex` (`\libUnreal`) |
| unrealizable groups with a clear margin | 16 of 18; the other 2 exceed the bound by a relative 3.8e-15 | `lib_q3.csv`, column `witness_relative_excess` |
| every k_min halved: still unrealizable | 10 | `lib_q3.out` |
| ±5 % default: violated rules / unrealizable groups | 250 / 18 (16 by a clear margin) | `results/library/sensitivity/summary.csv` |
| ±20 % default: violated rules / unrealizable groups | 640 / 20 (18 by a clear margin) | `results/library/sensitivity/summary.csv` |

## Table IV: attribution and revision per subject

Medians over the violated rules with several sources; AADL: jitter rules (`mag_arr`), each distinct rule once; libraries: revisions per group. `python results/summary_numbers.py table4`.

| subject | violated (several sources) | largest contribution in another model | best removal | sources reach / suffice | certified | confirmed | unrealizable | tighten-all, median ratio |
|---|---|---|---|---|---|---|---|---|
| UncertainTree | 2 (2) | 2 | 2 | 2 / 1.5 | 2 | 0 | 0 | 1.19 |
| CoCoME | 2 (2) | 2 | 2 | 4 / 2 | 0 | 2 | 0 | 1.47 |
| AADL B | 4 (4) | 4 | 4 | 2 / 1 | 4 | 0 | 0 | 2.00 |
| AADL A | 32 (32) | 16 | 32 | 6 / 3.5 | 32 | 0 | 0 | 2.34 (over the 35 certified revisions: 32 jitter rules and 3 value bounds; 2.10 over the 32 jitter rules alone) |
| Modeled systems | 18 (16) | 6 | 16 | 5 / 2 | 17 | 1 | 0 | 2.00 (1.995, the 15 certified multi-source rules) |
| Libraries | 401 (47) | 47 | 45 | 2 / 2 | 69 | 9 | 18 | 1.00 |

Records:
- UncertainTree, CoCoME, modeled systems: `results/rq4_adjust/data/a5/{ut,subjects,v21}/` (`*_info.jsonl` contributions, `*_runs.jsonl` re-propagated removals, `rq3_arm1.csv` sources reaching, `rq3_arm2.csv` revisions and tighten-all), `results/rq4_adjust/data/a5/greedy_contrib.csv` (sources that suffice), `results/rq3_score/data/cocome_arr174/` (the CoCoME 1.74 rule), `figsrc/data/rq3_attribution.csv` (model of the largest contribution, modeled systems). CoCoME has no certified revision (its paths are nonlinear); its ratio is over the two revisions confirmed by renewed propagation.
- AADL: `subjects/aadl/expected.csv`, `subjects/aadl/expected_valhi.csv`, `subjects/aadl/gates/G2/records/*/` (`*_info.jsonl`, `*_runs.jsonl`, `*_plan.json`); the per-rule counts also in `subjects/aadl/paper_numbers.csv`.
- Libraries: `results/library/v018/`: `mq_attr.csv` and `run_full_requirements_audit.csv` (contributions and whether each source lies in another component), `lib_numbers.tex` (`\libBest` = 45 of `\libMV` = 47), `run_full_D_removal.csv`, `mq_jobs.csv` (single removals), `run_full_adjust.csv`, `run_full_E_strategies6.csv` (tighten-all per group). The median of the sources that suffice is over the 35 affine rules; for the 12 nonlinear rules only single removals are recorded, and none of them covers the excess, so each needs at least 2, which leaves the median at 2.

## Certification and checks

`python results/summary_numbers.py checks`.

| number | value | record |
|---|---|---|
| largest optimality gap of a certified affine revision (absolute, in Σ(1−k_s)) | 5.0000004e-10 (library group); UncertainTree 8.0e-13, modeled systems 4.7e-12, AADL 4.6e-12 | `results/library/v018/run_full_adjust.csv` (`gamma`); `results/rq4_adjust/data/a5/*/rq3_arm2.csv` (`gap`); `subjects/aadl/gates/G2/records/*/*_plan.json` |
| the one gap at the solver's retry margin | 1.2000016e-6 (R-ROB-2) | `results/rq4_adjust/data/a5/v21/rq3_arm2.csv` |
| affine elements agreeing with the oracle / max relative difference | 572 / 4.13e-15 | `results/rq2_unfold/data/phase2/oracle_compare.csv` (rows of class `*:equal`) |
| AADL rules agreeing with the oracle, both variants / max relative difference | 176 of 176 rule instances (72 distinct rules per variant) / 2.99e-14 | `subjects/aadl/gates/G1.csv` |
| corpus mutants | 227 = 223 with a defect + 4 controls; 223 of 223 detected, 4 of 4 controls pass, 0 false reports | `results/rq1_audit/data/audit_pa3run/README.md` |
| rules checked by the second (SMT) implementation | 947 of 947 agree | `results/rq1_audit/data/audit_pa3run/README.md`; `results/rq1_audit/data/audit_pregate/compare_py_07a3bf1/compare_summary.txt` |
| AADL injected defects detected | 212 of 212 (A), 173 of 173 (B) | `subjects/aadl/paper_numbers.csv` (`defects detected / defects`) |

## Cost

Median of 3 runs after a warm-up, per violated rule or library group, propagation to certified revision. `python results/summary_numbers.py timing`; method in `results/cost/e2e/README.md`.

| number | value | record |
|---|---|---|
| median per library group | 0.01 s (0.011) | `results/cost/e2e/summary.csv` |
| median per modeled-system rule | 1.3 s (1.297) | `results/cost/e2e/summary.csv` |
| maximum over all rules and groups | 19.2 s (AADL A, speed_regulation) | `results/cost/e2e/summary.csv` |
| joint revision program and its certification, maximum per rule / per group | 0.047 s / 0.023 s (< 0.05 s) | `results/cost/e2e/mms_python.jsonl`, `results/cost/e2e/lib_python.jsonl` |
