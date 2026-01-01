# AADL gate run: gates and decision rule

Written from `PLAN.md` (2026-10-22) and the user's run instructions of the same day, and committed before any MATLAB
run of the gates. Code under test: CAUSA with the P-A3 audit (`f4085aa`), merged into this branch. Every gate is
reported per variant (A = the models' declared values, B = authored uncertainty; B is the primary evidence).

| gate | what is measured | pass condition |
|---|---|---|
| G0 semantic fidelity | every rule and source maps to an original declaration; no budget constrains its own prediction (no rule element among the transitive inputs of its own defining equation, no bound element an input); one model per package or view | every check holds on every subject folder, both variants (`g0_check.csv`, re-run on this commit) |
| G1 propagation | CAUSA's D_e against `expected.csv` (176 AADL rows) | maximum relative difference <= 1e-9 on every row |
| G2 revision | revisions certified and confirmed by re-propagation; optimal objective values against `expected_revisions.csv` and `expected_valhi.csv` (revision vectors not compared) | every revision certified and confirmed; every optimal objective equal to the expected value (relative difference <= 1e-9) |
| G3 audit | mutant detection on the external magnitude (`mag_arr`) rules; clean controls; false reports; valhi rules excluded (outside Definition 2) and their number reported | every injected defect detected, every control clean, 0 false reports |
| G4 coverage | for the 36 `mag_arr` rules: violated; with several sources; with sources in another view than the rule's element; groups sharing sources; whether any joint revision needs less tightening than greedy by contribution | evidence without the corpus for each of: multi-source attribution, cross-view dependencies, shared-source revision, fixture limitations |

Also checked, not a gate: the worked case (`WORKED_CASE.md`, CAUSA column, variant B: thr_collect 1..3 -> 1.5..2.5 ms).

## Decision rule (PLAN.md)

1. G0–G4 pass: replace the corpus in the main evaluation.
2. G0–G3 pass, G4 fails: keep the corpus and add AADL as one subject.
3. G0–G2 fail: stop and report.

Read as written. Two cases the rule does not name are reported, not decided: (i) G0–G2 pass and G3 fails; (ii) some but
not all of G0–G2 fail (outcome 3 is applied only if the user confirms that "G0–G2 fail" means "any of G0–G2 fails").

## Recording

Results are committed per gate under `subjects/aadl/gates/` (one commit per gate). No paper changes; RQ1–RQ4 are
not rerun.
