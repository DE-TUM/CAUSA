# CAUSA: Tracing Uncertainty Requirements to Source Revisions in Multi-Model Architectures

Replication package of the paper. CAUSA audits uncertainty requirements, traces a violation across models to the sources that cause it, quantifies each source's contribution, and decides whether permitted revisions of the source uncertainty can meet the requirement.

![Overview of CAUSA: Characterize, Audit, Unfold, Score, Adjust, and the report](docs/approach.png)

Everything the paper reports is in this folder: the implementation, the subjects, the run records behind every number, and the scripts that rerun them. Reruns write to `results/<rq>/rerun/` and never touch the records in `results/<rq>/data/`.

## Contents

| folder | content |
|---|---|
| `approach/` | the CAUSA pipeline: `src/` (declare, unfold with the nonlinear remainder split, score), `audit/` (rule audit with exact certificates), `adjust/` (joint revision program, exact certification, counterfactual), `replay/` (Taylor-model tape replay), `extern/ifscore` (core library, vendored at 84262bf) |
| `subjects/` | the evaluation subjects (table below) and `fixtures/` |
| `eval/` | one folder per research question and step, plus `common/` (paths, stamping, the revision harness, timing) |
| `results/` | `rq1_audit/` … `rq4_adjust/` with `data/` (records), `figures/`, `tables/`; `library/` (the Modelica library run); `cost/e2e/` (end-to-end timing); `review/` (further checks cited in the paper) |
| `tests/` | `unit/` and `smoke/` (one smoke test per research question) |
| `figsrc/` | figure sources and generators, `build_figures.py` |
| `tools/` | AADL extraction; `fetch.sh` scripts for the pinned upstream sources (AADL, MSL) |
| `docs/` | `PROP1_PROOF.pdf` (proof of Proposition 1), `DUAL_FORM.pdf` (dual form of the revision constraints and the exact certificates), `PROVENANCE.md` (where each record comes from, remainder modes, upstream pins), `amendments/`, `prereg/` |

## Subjects and where their numbers are

Every number the paper reports is listed with its record in [`results/SUMMARY.md`](results/SUMMARY.md); `python results/summary_numbers.py` recomputes them all from the records.

| subject (paper) | numbers in the paper | inputs | records |
|---|---|---|---|
| UncertainTree | 15 scenario files, 2 rules (2 mm, 4 mm) | `subjects/uncertaintree/` | `results/rq*/data/ut/` |
| CoCoME | 2 rules (response-time limit, propagated-radius bound) | `subjects/cocome/` | `results/rq4_adjust/data/a5/subjects/`, `results/rq3_score/data/cocome_arr174/` |
| AADL systems | 6 OSATE examples, 21 authored requirements on 36 flows, 72 rules; variant A 144 sources, variant B 48 | `subjects/aadl/` | `subjects/aadl/paper_numbers.md`, `subjects/aadl/gates/G2/records/`, `results/review/aadl_osate/` |
| Modeled systems | 11 domains, 33 rules (16 multi-source pairs in RQ3) | `subjects/corpus/` | `results/rq1_audit/data/`, `results/rq2_unfold/data/phase2/`, `results/rq3_score/data/`, `results/rq4_adjust/data/a5/` |
| Modelica libraries | 82 systems from MSL, Buildings, AixLib and IDEAS; 74 with rules, 779 rules; 259 sources (52 from a standard, 207 at the ±10 % default); 401 violated rules in 96 groups: 69 certified, 9 confirmed by renewed propagation, 18 unrealizable | the library export is not shipped (read-only input of the run) | `results/library/v018/`: `lib_numbers.tex` (counts), `run_full_A_counts.txt`, `run_full_adjust.csv` (per group), `RUN_RECORD.md`; ±5 % / ±20 % variants in `results/library/sensitivity/` |

`subjects/msl/` (11 MSL example systems, a 62-rule file) is an earlier, smaller Modelica study that preceded the library run. The paper does not report it; its records stay because the RQ2–RQ4 runners and `smoke_rq3` use them.

## Requirements

- MATLAB R2025a (the records carry 25.1.0.2973910, Update 1) with the Optimization Toolbox (`linprog`) and the Symbolic Math Toolbox.
- CORA v2025.2.0. Set `MMS_CORA_PATH`, or write its folder into `approach/cora_path.local.txt`. Startup stops if the version differs.
- Python 3.14 (records: 3.14.3) with numpy 2.4, scipy 1.17, sympy 1.14, python-flint 0.9 (128-bit checks), z3-solver (audit cross-check) and matplotlib 3.10.
- For the figures: pdflatex (MiKTeX 25.3) and pdftoppm (poppler 24.04).

Start MATLAB in this folder and run `startup`. It sets the path, checks the vendored core against its manifest, and checks CORA.

## Quick check

```
python tests/smoke/smoke_rq1.py
python tests/smoke/smoke_rq2.py
python tests/smoke/smoke_rq3.py
python tests/smoke/smoke_rq4.py
```

Each test reruns committed entry points, writes into `results/<rq>/rerun/smoke/` and compares field by field with the record.

| test | checks | work |
|---|---|---|
| `smoke_rq1` | UncertainTree four-rule audit input, 4 rules × 12 audit fields | 11 s |
| `smoke_rq2` | propagated set, score (16 fields) and module vs oracle (4 rows × 3) | 17 s |
| `smoke_rq3` | 107 attribution rows, 62 MSL rules, 3 re-propagated removals of R-MED-2 (bitwise) | 26 s |
| `smoke_rq4` | 36 plan fields of the UncertainTree revision program; landscape grid (10 201 points), boundaries, points | 11 s |

Tests 1–3 also launch MATLAB once each (about 1 min on our machine). `python figsrc/build_figures.py` (34 s) rebuilds the figures and table t3; two builds of the same commit are byte-identical.

## Rerun, per research question

Commands run in MATLAB in this folder after `startup`, or with Python from this folder.

| RQ | step | command | output | runtime |
|---|---|---|---|---|
| 1 | declared rules (33) | `addpath eval/rq1_audit/corpus_rules; declared_rules(); rq1_intended()` | `results/rq1_audit/rerun/corpus_rules` | about 1 min |
| 1 | corpus audit + 227 mutants | `addpath eval/rq1_audit/audit_corpus eval/rq1_audit/mutants; ra_stage('v2', out, defrec); ra_stage('mutants', out, defrec)` | `results/rq1_audit/rerun/audit_corpus` | 8–29 min |
| 1 | UncertainTree audit | `python eval/rq1_audit/ut/a11_audit_input.py <out.json> [UT-A-mag0]`, then `a11_audit(out, input, name)` | `results/rq1_audit/rerun/…` | about 10 s |
| 2 | element-state fixtures (149) | `addpath eval/rq2_unfold/fixtures; run_fixtures()`, then `python eval/rq2_unfold/fixtures/check_fixtures.py` | `results/rq2_unfold/rerun/fixtures` | about 6 min |
| 2 | oracle (572 affine elements) | `addpath eval/rq2_unfold/oracle; run_subjects()`, then `python eval/rq2_unfold/oracle/compare_oracle.py` | `results/rq2_unfold/rerun/oracle` | about 3 min |
| 3 | single-source arm | `run_p3('eval/rq3_score/single_source/configs/<task>.json')` | `results/rq3_score/rerun/single_source` | 4 min to 10 h per task |
| 3 | attribution | `python eval/rq3_score/attribution/a12_attribution.py <out>` | `results/rq3_score/rerun/…` | seconds |
| 4 | joint arm, ordered revision, coupled fixtures | `run_p3('eval/rq4_adjust/{joint,ordered_revision,coupled_fixtures}/configs/<task>.json')` | `results/rq4_adjust/rerun/…` | as RQ3 |
| 4 | branch-and-bound search | `a9_tape`, then `python eval/rq4_adjust/global_search/a9_stage3_run.py`; refined: `a9_refined(out, tasks)` | `results/rq4_adjust/rerun/global_search` | 106–265 s per subject |
| 4 | UncertainTree landscape | `python eval/rq4_adjust/ut_landscape/a11_landscape.py <out> <figdata>` | `results/rq4_adjust/rerun/ut_landscape` | seconds |
| – | cost per rule and group | `eval/common/timing/e2e/` (see `results/cost/e2e/README.md`) | `results/cost/e2e` | about 20 min |
| – | figures and table t3 | `python figsrc/build_figures.py` | `results/rq3_score/figures`, `results/rq4_adjust/figures`, `results/rq4_adjust/tables` | under 1 min |

The long stages (the RQ3/RQ4 batch, the branch-and-bound search) need not be rerun to check the paper's numbers: they are the records in `results/<rq>/data/`, and `docs/PROVENANCE.md` maps each number to its record and remainder mode.

## Not rewired

- The MSL rule files are shipped as data (`subjects/msl/`). Their construction scripts (`subjects/msl/construction/`) need the MSL source packages; `sh tools/msl/fetch.sh <dir>` fetches the pinned library.
- The library run (`results/library/v018/`) is a record: its scripts name the run directory and export they were run with.

The other scripts kept for reference only are listed in `docs/PROVENANCE.md`.
