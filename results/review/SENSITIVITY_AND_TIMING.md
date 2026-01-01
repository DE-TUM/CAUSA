# Specification sensitivity, weighted revisions, search stopping rule, what-if timing (2026-10-28)

On master 0d32368. No paper changes.

## (a) Library results under a different default specification

The 207 default-tier sources get v ± 5 % or v ± 20 % instead of v ± 10 %; the 52 standard-tier sources keep their
intervals; k_min is recomputed by `kmin.py` (it depends on the half-width where a tolerance class applies); the pipeline is
rerun from `export_tasks.py` on (`results/library/sensitivity/make_variant.py`, `run_variant.sh`; variants in
`sensitivity/default05/`, `sensitivity/default20/`; rules.csv unchanged). Table: `sensitivity/summary.csv` (`summarize.py`).

| | ± 5 % | ± 10 % (v018) | ± 20 % |
|---|---|---|---|
| violated rules (of 779) | 250 | 401 | 640 |
| violated multi-source | 47 | 47 | 49 |
| largest contribution = best single removal | 45 of 47 | 45 of 47 | 47 of 49 |
| groups | 46 | 96 | 162 |
| realizable groups: certified (affine) / confirmed (nonlinear) | 28: 22 / 6 | 78: 69 / 9 | 142: 133 / 9 |
| max certified gap (affine groups) | 4.0e-10 | 5.0e-10 | 2.5e-10 |
| nonlinear revisions confirmed by renewed propagation | 19 of 19 | 25 of 25 | 25 of 25 |
| unrealizable groups (rules): clear margin / within 4e-15 | 18 (80): 16 / 2 | 18 (80): 16 / 2 | 20 (88): 18 / 2 |
| still unrealizable with k_min halved / at a tenth | 10 / 3 | 10 / 9 | 10 / 9 |
| greedy by contribution ≠ Eq. 8 (groups) | 1: SignalGenerator#1, 2.895 vs 2.024 | 1: SignalGenerator#1, 3.115 vs 2.827 | 0 (SignalGenerator#1 is unrealizable, margin 0.089) |

The violated set grows with the default width; the unrealizable set barely moves, because k_min comes from absolute
tolerance classes, so the tightest permitted interval does not depend on the assumed default. The two near-zero witnesses
(QuadraticCoreAirgap, 3.79e-15) are unchanged.

## (b) Least revision with weights w_s = 1/hw(Z_s)

`results/rq4_adjust/data/baselines/weighted_revision.json` (`eval/rq4_adjust/baselines/weighted_revision.py`).
- AADL B jitter rules with a certified revision (5 rows): the weighted least revision (exact LP, affine sums) revises the
  same single source as CAUSA's certified (unweighted) plan in all 5 (Lp_a_tc_collect_path ×2, TTf_b, TTf_eth0, TTf_bus1).
- CoCoME RT ≤ 13.2 ms (Eq. 8 has no revision with the remainder held; A9 branch and bound on the point replay, weighted
  objective, relative gap 1 %, stopped at 10⁵ boxes with gap 2 %): the weighted least revision found is D_logic removed
  and D_db scaled to 0.115 (objective 3.121, lower bound 3.058), i.e. the same two sources as CAUSA's ordered revision.
  Unweighted, the search's best revision touches all four sources (D_logic 0.0005, λ 0.14, D_db 0.99, D_sess 0.997).

## (c) Stopping rule of the branch and bound (A9 Stage 3)

A box is solved when renewed propagation at its upper corner meets every rule (exact comparison q ≤ ε, no tolerance) and
pruned when the true range sampled at its lower corner already exceeds ε; a box narrower than 1e-9 that neither decides is
set aside with its bound kept in the lower bound. The search stops when the incumbent is within 0.01 (absolute, in
Σ(1 − k)) of the smallest open bound, or after 10⁵ boxes (R-WIND-1: also after 1500 propagations).

## (d) Wall time: what-if analysis against CAUSA's attribution

Per violated multi-source rule, median of 3 after a warm-up, scenario loading excluded, one MATLAB session on an
otherwise idle machine (2026-10-28 15:42–16:47; `eval/rq3_score/timing/time_attr_whatif.m`; records
`results/rq3_score/data/timing_attr_whatif.jsonl`, `timing_attr_whatif_summary.csv`). Attribution: `p3_info` (one
propagation and the LPs for every a_e(s)); libraries: one `taylorRemainder` (all a(s) are its coefficients). What-if: one
renewed propagation per source with that source removed.

| subject | rules | median sources | attribution (median) | what-if (median) | what-if / attribution (median) |
|---|---|---|---|---|---|
| corpus | 16 | 5 | 1.43 s | 8.55 s | 4.7 |
| UncertainTree | 2 | 2 | 0.31 s | 0.61 s | 2.0 |
| CoCoME | 2 | 4 | 0.34 s | 1.25 s | 3.7 |
| AADL A | 73 | 6 | 0.55 s | 2.51 s | 6.2 |
| AADL B | 26 | 2 | 0.73 s | 1.59 s | 2.2 |
| libraries | 47 | 2 | 8.6 ms | 13.1 ms | 1.4 |
