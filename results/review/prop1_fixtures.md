# Prop. 1 on fixtures with a further determining relation (CAUSA master 44a25ab)

Scope: the only fixtures with a run of renewed propagation **and** an `origin = 'equation'` row (a further determining
relation) are the three in `subjects/fixtures/rq34/multi_derivation/` (committed 6c74518): element `v` with two derivations
(`v = s1 + s2`, `v = s3`), scoped `e = v + s4`; Xi_e has one equation row on s1, s2, s3. 3 fixtures, 5 revisions (cases.json).

The a5 Q-fixtures (`results/rq4_adjust/data/a5/fixtures/fixtures_info.jsonl`, `results/rq4_adjust/data/prop1/fixtures_sys.jsonl`)
have only `correlation` rows (Q02, Q03, Q10, Q11) or none: 0 equation rows, so not in scope. `subjects/fixtures/rq34/prop1/P_prop1.json`
(P01-P07; records `results/rq4_adjust/data/prop1/P_fixtures_A4b_4009862.txt`, 0 mismatches) are checker unit tests with no renewed propagation.

Records: `subjects/fixtures/rq34/multi_derivation/md_out.jsonl` (renewed_hw, from run_md.m: p3_revise + p3_measure) and
`.../md_results.json` (keys prop1, why, r_hat, renewed, agree; eval_md.py with prop1.check_revision and LP r_hat).
Re-running eval_md.py on the committed md_out.jsonl reproduces md_results.json exactly (checked 2026-10-24).

| case | fixture file | revision k | equation row (rhs) | row scale-invariant? (prop1 / why) | CAUSA status | prediction r_hat_e(k) | renewed | difference (renewed - r_hat) | record |
|---|---|---|---|---|---|---|---|---|---|
| A1 | MD_A.json | s4 = 0.5 | [1 1 -2 0] (0) | yes, untouched / pass | decided | 2.5 | 2.5 | 0 | md_results.json id A1 |
| A2 | MD_A.json | s1 = s2 = s3 = 0.5 | [1 1 -2 0] (0) | yes, common factor 0.5 / pass | decided | 2 | 2 | 0 | md_results.json id A2 |
| B1 | MD_A.json | s1 = 0.5 | [1 1 -2 0] (0) | no / fail, "no common factor" | undecided* | 2.5 | 2.5 | 0 (agrees by coincidence) | md_results.json id B1 |
| B2 | MD_B.json | s1 = s2 = s3 = 0.5 | [1 1 -2 0] (1) | no / fail, "rhs != 0" | undecided* | 1.75 | 1.5 | -0.25 | md_results.json id B2 |
| B3 | MD_C.json | s3 = 0.5 | [1 1 -1 0] (0) | no / fail, "no common factor" | undecided* | 2 | 1.5 | -0.5 | md_results.json id B3 |

Baselines r_e: A1-B1 3, B2 2.5, B3 2 (md_results.json baseline_hw).

\* Recorded as `prop1: "fail -> undecided"` by eval_md.py. The planner (approach/adjust/p3_plan.py `prop1_ii`, l. 307-325)
maps a non-empty `prop1.check_revision` result to `status: 'undecided_architecture'`, but p3_plan was not run on these
fixtures and the revisions are hand-set in cases.json, so no `undecided_architecture` record exists for them.

Counts: scale-invariant 2/5 revisions (both agree); not scale-invariant 3/5 revisions (all undecided), renewed differs in 2/3 (B2, B3).
