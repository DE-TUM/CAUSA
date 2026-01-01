# RQ1 audit records after P-A3 (`audit_pa3run`)

Stamped rerun of the RQ1 audit at f4085aa (`ra_audit` P-A3: certified implicit equalities and exact projection),
from a clean checkout. Every text record carries its stamp as the first line.

| file | written by |
|---|---|
| `fixtures_run.csv`, `fixtures_compare.txt`, `v2_arr.csv`, `v2_ret.csv` | `ra_stage('v2', out, defrec)` (`eval/rq1_audit/audit_corpus/ra_stage.m`) |
| `mutants_arr.csv`, `mutants_ret.csv` | `ra_stage('mutants', out, defrec)` |
| `py_mutants.csv` | implementation B (z3), copied byte-for-byte from `../audit_v21run/py_mutants.csv` (B is unchanged) |
| `mutants_score.csv`, `mutants_score_table.txt` | `eval/rq1_audit/mutants/score_mutants.py --run <this dir>` |
| `compare_py_mutants.csv` | `eval/rq1_audit/mutants/compare_py_run.py <this dir>` |

Against `../audit_v21run`: identical except three retained-reading rows that were undecided and are now decided
(M5/building_hvac__U_max: MUT-M5 vacuous, R-HVAC-2 irredundant; M5/smart_grid__f_min: R-GRID-1 irredundant).
Detected 223/223, controls 4/4, false reports 0; A vs B agree on 947/947 rules.
