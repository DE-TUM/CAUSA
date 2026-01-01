# Additional determining relations (reviewer follow-up, 2026-10-22)

An element `v` with two determining relations, `v = s1 + s2` and `v = s3`; scoped element `e = v + s4`. CAUSA
intersects the two derivations, so Xi_e carries one joint-equation row on the blocks of s1, s2, s3.
`run_md.m` (MATLAB, under the lock) exports CAUSA's system of `e` (p3_info) and re-propagates the revised model
(p3_revise + p3_measure); `eval_md.py` computes the Proposition 1 verdict (approach/adjust/prop1.check_revision) and
the counterfactual half-width r_hat_e(k) (Xi_e fixed, revised generator columns scaled; LP). Results: md_results.json.

| case | scenario | revision | joint row | Prop. 1 | r_e | r_hat_e(k) | renewed | agree |
|---|---|---|---|---|---|---|---|---|
| A1 | MD_A (c3 = c1 + c2) | s4 at 0.5 | untouched | pass | 3 | 2.5 | 2.5 | yes |
| A2 | MD_A | s1, s2, s3 at 0.5 | common factor, rhs 0 | pass | 3 | 2 | 2 | yes |
| B1 | MD_A | s1 at 0.5 | no common factor | fail (undecided) | 3 | 2.5 | 2.5 | yes (by coincidence) |
| B2 | MD_B (c3 = c1 + c2 + 1) | s1, s2, s3 at 0.5 | rhs != 0 | fail (undecided) | 2.5 | 1.75 | 1.5 | **no** |
| B3 | MD_C (s3 = 10 +- 1) | s3 at 0.5 | no common factor, rhs 0 | fail (undecided) | 2 | 2 | 1.5 | **no** |

Scale-invariant rows (A1, A2): agreement holds, as Proposition 1 states. Non-invariant rows: the verdict is undecided,
and renewed propagation differs from the counterfactual in B2 (1.5 vs 1.75) and B3 (1.5 vs 2: the revision narrows v
through the second derivation, which the counterfactual's fixed Xi_e cannot see). B1 shows the conditions are
sufficient, not necessary: the row is not invariant, yet the binding derivation keeps both at 2.5.
