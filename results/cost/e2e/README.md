# End-to-end time per violated rule and per library group

Wall time of the four CAUSA stages for every violated rule (corpus 18, CoCoME 2, UncertainTree 2, AADL A 73, AADL B 38: 133) and every library group of the v018 run (96). One untimed warm-up per item; each time is the median of 3. Measured on 2026-10-29 on an otherwise idle machine (Intel Core i7-1355U, 16 GB, Windows 11; MATLAB R2025a, CORA v2025.2.0, Python 3.14), one MATLAB at a time.

| subject | unit | n | propagation median / max (s) | attribution median / max (s) | Eq. 8 median / max (s) | certification median / max (s) | total median / max (s) |
|---|---|---|---|---|---|---|---|
| corpus | violated rule | 18 | 1.261 / 2.032 | 0.007 / 0.118 | 0.011 / 0.026 | 0.010 / 0.041 | 1.297 / 2.049 |
| CoCoME | violated rule | 2 | 0.251 / 0.293 | 0.010 / 0.019 | 0.007 / 0.008 | 0.012 / 0.013 | 0.280 / 0.312 |
| UncertainTree | violated rule | 2 | 0.358 / 0.442 | 0.000 / 0.000 | 0.007 / 0.008 | 0.004 / 0.004 | 0.369 / 0.454 |
| AADL A | violated rule | 73 | 0.442 / 19.184 | 0.003 / 0.147 | 0.008 / 0.023 | 0.007 / 0.019 | 0.492 / 19.202 |
| AADL B | violated rule | 38 | 0.484 / 5.569 | 0.001 / 1.408 | 0.003 / 0.011 | 0.005 / 0.012 | 0.508 / 5.579 |
| libraries | group | 96 | 0.007 / 0.802 (propagation and attribution together) | | 0.003 / 0.010 | 0.000 / 0.014 | 0.011 / 0.804 |

Median and max are taken per column, so a row's total median is not the sum of its stage medians. `summary.csv` holds the same numbers to four decimals.

## Stages

- **propagation** `mmscore.state.compute` on the scenario (loading excluded).
- **attribution** `p3_info` (one propagation, then the LPs for every a_e(s) and a_e(λ)) minus the propagation time. The difference is small next to the run-to-run spread of the propagation; where it comes out negative it is recorded as 0 (61 of 133 rules, both UncertainTree rules among them). `mms_matlab.jsonl` keeps `p3_info_s` itself.
- **Eq. 8** the LP solves (HiGHS) inside `p3_plan.lp_max` in the CAUSA-joint step of `plan_task`, remainder mode fixed as in the records: `solve_certified`, then `dual_upper_bound`, or `no_witness` when no revision exists.
- **certification** the rest of that step: exact rational checks of the candidates, the dual LPs and the exact dual bound, the unrealizability witness.
- **libraries** per group, one `mmscore.state.taylorRemainder` per member quantity, summed (its coefficients are the a(s), so propagation and attribution are one call); Eq. 8 and certification from the group stage of `results/library/v018/run_full.py`, run in a temporary copy with timers around `linprog` and the group step (no v018 output is touched).

Not timed: scenario loading, the renewed propagation that confirms a revision, and the Stage-3 branch and bound (`results/rq4_adjust/data/a9_*`).

## Verdicts

The timed step reproduces the committed `causa_joint.status` of all 133 rules: ok 66, unrealizable 56, undecided_architecture 3 (CoCoME both, corpus 1). The 8 further AADL B rules have an empty R_e; the step returns `zero_source` before any LP and the records list them as unrealizable. The 96 groups: realizable 78, unrealizable 18, as in `run_full_groups.json`.

The slowest rule is `aadl/speed_regulation/aadl_speed_regulation_integration_generic/f0/mag` (propagation 19.2 s); the next three are its implementation variants (5.5–7.3 s).

## Rerun

```
python eval/common/timing/e2e/prepare_e2e.py results/cost/e2e
python eval/common/timing/e2e/time_e2e_python.py results/cost/e2e
matlab -batch "run('startup.m'); addpath('eval/common/timing/e2e'); time_e2e_matlab('results/cost/e2e')"
python eval/common/timing/e2e/summarize_e2e.py results/cost/e2e
```

Files: `mms_tasks.json`, `lib_groups.json` (inputs), `mms_matlab.jsonl`, `lib_matlab.jsonl`, `mms_python.jsonl`, `lib_python.jsonl` (per item), `matlab.log`, `summary.csv`.
