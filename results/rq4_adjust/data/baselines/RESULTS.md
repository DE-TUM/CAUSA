# Baselines (2026-10-24): tolerance allocation and revision search on the nonlinear cases

Package master 44a25ab plus this commit. Tightening is Σ_s (1 − k_s) over the sources reaching the rule's element (for a
library group: over the group's sources). CAUSA's revision is its certified Eq. 8 revision where one exists, otherwise
its confirmed revision (ordered revision, or for library groups the less-tightening confirmed one, as in RQ4).

## 1. Tolerance allocation (Chase & Parkinson)

- **Proportional scaling = tighten-all**: one k for all sources (library: k_s = max(k, k_min_s)); from the existing
  tighten-all records (corpus, UncertainTree, CoCoME: `p3_batch` tighten_all; library: `stage_e` tight; AADL: analytic for
  affine sums, as `subjects/aadl/gates/G2/tools/paper_numbers.py`).
- **Equal tolerance**: the same absolute reduction δ of every source's half-width, k_s = max(1 − δ/hw_s, k_min_s), the
  smallest δ that meets the bound. Corpus, UncertainTree, CoCoME: MATLAB renewed propagation, 21-point grid (monotone in
  every task) and bisection (`eval/rq4_adjust/baselines/equal_tol.m`, 58 propagations per task). AADL and the affine
  library groups: exact (affine sums, Proposition 1). Library groups with nonlinear rules: bisection on the point replay.
- Ratio = baseline tightening / CAUSA's, per rule (AADL: per distinct rule, paper_numbers key; library: per group).

| subject | rules | tighten-all: median / max (meets) | equal tolerance: median / max (meets) | rules with mixed source units |
|---|---|---|---|---|
| corpus | 16 | 2.01 / 5.68 (16/16) | 1.88 / 7.61 (16/16) | 16 |
| UncertainTree | 2 | 1.19 / 1.25 (2/2) | 1.16 / 1.22 (2/2) | 0 |
| CoCoME | 2 | 1.47 / 1.49 (2/2) | 1.73 / 1.76 (2/2) | 2 |
| AADL A | 35 distinct | 2.34 / 5.88 (35/35) | 2.45 / 8.93 (35/35) | 0 |
| AADL B | 5 distinct | 2.00 / 3.84 (5/5) | 4.99 / 16.18 (5/5) | 0 |
| libraries | 78 groups | 1.000 / 1.138 (78/78) | 1.000 / 1.096 (78/78) | 1 |

No baseline needs less tightening than CAUSA on any rule or group. Equal tolerance is below tighten-all on 4 corpus
rules, both UncertainTree rules and 9 library groups, and above it elsewhere. **Units:** an equal absolute reduction is
only meaningful when the sources share a unit; every corpus rule and both CoCoME rules mix units (R-WIND-1: m/s, kg/m³
and dimensionless; CoCoME: ms and 1/ms), as does the library group SignalGenerator#1 (Ω and V), so their
equal-tolerance values depend on the units chosen. AADL (ms) and UncertainTree (mm) are single-unit. The corpus set: the 16 multi-source pairs of `rq3_arm1.csv` (15 certified, R-WIND-1 with CAUSA's
ordered revision). Records: `tol_alloc/all.csv` (per rule), `tol_alloc/summary.csv`, `tol_alloc/equal_tol_matlab.jsonl`.

## 2. Revision search on the nonlinear cases

**Method:** the A9 Stage-3 branch and bound (`eval/rq4_adjust/global_search/a9_exact.py`, `docs/amendments/A9.md`), the
same as for the CoCoME value limit: over k ∈ ∏[k_min_s, 1], a box is solved if renewed propagation meets every rule at
its upper corner, pruned if the true range of the model function at its lower corner (sampled at the vertices and 200
points; an inner bound, which the module's enclosure contains) already exceeds the bound; best first with a depth-first
dive every 20th box; stop at gap 0.01, 10⁵ boxes or (R-WIND-1) 1500 propagations. The lower bound is certified for the
module's enclosure in that sense; it cannot close where the enclosure is much wider than the true range.
Oracles: CoCoME, the point replay (bit-identical to the module, A9 Stage 1); library groups, the replay of the library's
`taylorRemainder` (bit-identical on all 81 covered k = 1 quantities, `lib_replay_check.csv`; the search incumbent of
SignalGenerator#1 re-propagated in MATLAB: equal to the replay, `siggen_verify.csv`); R-WIND-1, MATLAB itself (the replay
does not cover min), one Engine session. Single-source library groups: the optimum is the largest feasible k, found by
bisection to 1e-12 on the replay (renewed propagation monotone on a 401-point grid).

| case | CAUSA (confirmed) | search best | lower bound | propagations | wall | search better by |
|---|---|---|---|---|---|---|
| CoCoME RT ≤ 13.2 ms (existing record, `global_search/exact_stage3c`) | 1.8848 (ordered) | 1.8730 (MATLAB-verified) | 1.8563 | 77 841 replays | 132 s | 0.62 % |
| CoCoME mag_arr(1.74 ms) | 1.8148 (ordered) | 1.8148 (= CAUSA) | 1.7066 | 75 392 replays | 155 s | 0 |
| R-WIND-1 | 1.7665 (ordered) | 1.7665 (= CAUSA) | 0.9018 | 1500 MATLAB | 6891 s | 0 |
| SignalGenerator#1 (5 rules, 4 sources) | 2.8274 (Eq. 8, shrinking remainder) | **2.7244** (MATLAB-confirmed) | 2.7002 | 102 179 replays | 202 s | **3.64 % — FLAG** |
| CauerLowPassAnalog#1, #2; OPV#1, #2; SC#1, #2; LCOscillator#1 (1 source each) | 0.059483 each | 0.059483 (= CAUSA to 1e-12) | 0.059483 | 815–1233 replays | ≤ 0.3 s | 0 |
| ThyristorBridge2Pulse_DC_Drive#1 (1 source) | 0.513730 | 0.513730 (= CAUSA to 1e-12) | 0.513730 | 835 replays | 8.4 s | 0 |

**Flag:** SignalGenerator#1 — search k = (R 0.4955, R1 0.5766, VAmp 0.1018, Vps 0.1018) against CAUSA's (0.5, 0.4726,
0.1, 0.1): CAUSA's shrinking-remainder program is conservative here and puts VAmp and Vps at k_min. No other case beats
CAUSA by more than 1 %. For R-WIND-1 no box was solved within the budget (the enclosure half-width at k = 1 is 19 218
against a true range of 5 395, so pruning starts deep), and the lower bound is weak.

Records: `nonlinear_search/` (`cocome_arr174_exact.json`, `lib_bnb.json` (the 1-source groups there were seeded with the
Eq. 8 proposal and are superseded by `lib_1d.json`), `lib_1d.json`, `wind_bnb.json`, `siggen_verify.csv`,
`lib_replay_check.csv`). Scripts: `eval/rq4_adjust/baselines/`.

## 3. Also in this commit

- Centre condition (every source's centre in its own constrained set): `results/review/center_check/` — 698 sources with
  a constraint block, all pass (13 with a non-zero constraint, all A = [1 1], b = 0); none fails.
- Proposition 1 on fixtures with a further determining relation: `results/review/prop1_fixtures.md`.
- Fig. 6: "caliper fixed" instead of "mount fixed" in both panels (`figsrc/make_rq4_adjust.py`), all palettes.
