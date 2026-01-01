# provenance analysis=beeefa8f8ebb core=84262bf68497 declared=84262bf68497 pin_ok=1 python=3.14.3 at=2026-10-07T20:01:13 generator=eval_fix/a5/coupled_fixtures.py from=fixtures_info.jsonl;fixtures_plan.json;fixtures_runs.jsonl
# provenance analysis=20d929210f82 core=84262bf68497 declared=84262bf68497 pin_ok=1 python=3.14.3 at=2026-10-07T22:45:36 generator=eval_fix/a5/fixture_strategies.py from=fixtures_info.jsonl;fixtures_plan.json;fixtures_runs.jsonl

# Coupled fixtures: reported results (A5 item 2)

## Q02_coupling_reversal: (a) cancellation; (c) joint revision differs

- element `e`, bound eps = 0.4; arriving magnitude r_e = 0.5
- contributions a_e(s): s1 1, s2 1, t 0.5
- coupling rows of Xi_e: correlation row over {s1, s2}, rhs 0
- single removals, re-propagated r': t 0, s1 1.5, s2 1.5  (**removing s1, s2 increases r_e**)
- contribution ranking: s1 > s2 > t; what-if ranking: t > s1 > s2; **disagree** (best by contribution: s1, best by what-if: t)

| revision | k | total tightening | re-propagated r' | resolved | certificate |
|---|---|---|---|---|---|
| CAUSA-joint | s1=1, s2=1, t=0.799999999999 | 0.200000000001 | 0.4 | True | certified r_hat 0.4 (candidate C2_interior); dual bound on sum k 2.8, gap 8.00026711545e-13, gap>=0 True; Prop. 1 pass; read-back equal True |
| no-constraint ablation (coefficient-joint) | s1=0, s2=0, t=0.799999999999 | 2.2 | 0.4 | True | exact optimum gap 8.00026711545e-13; r_hat re-verified True |
| greedy_contrib | s1=0, s2=0, t=0.799999999999 | 2.2 | 0.4 | 1 | none (re-propagation; bisect status ok) |
| tighten-all | s1=0.799999999999, s2=0.799999999999, t=0.799999999999 | 0.600000000002 | 0.4 | 1 | none (re-propagation; bisect status ok) |
| greedy largest band | t=0.799999999999 | 0.200000000001 | 0.4 | 1 | none (re-propagation; band order t > s1 > s2; bisect status ok) |
| exhaustive search | t=0 | 1 | 0 | 1 | none (re-propagation; minimal size 1 of 3 subsets searched; r' = arm-1 removal of t, same run) |

## Q11_running_example: (b) removal increases the magnitude (paper running example, checkout variant)

- element `T`, bound eps = 5; arriving magnitude r_e = 7
- contributions a_e(s): q 6, u 1.5, n 0.5
- coupling rows of Xi_e: correlation row over {n, q}, rhs 0
- single removals, re-propagated r': q 2, u 5.5, n 7.5  (**removing n increases r_e**)
- contribution ranking: q > u > n; what-if ranking: q > u > n; agree

| revision | k | total tightening | re-propagated r' | resolved | certificate |
|---|---|---|---|---|---|
| CAUSA-joint | n=1, q=0.666666666666, u=1 | 0.333333333334 | 4.99999999999 | True | certified r_hat 5 (candidate C2_interior); dual bound on sum k 2.66666666667, gap 8.33277891132e-13, gap>=0 True; Prop. 1 pass; read-back equal True |
| no-constraint ablation (coefficient-joint) | n=1, q=0.499999999999, u=1 | 0.500000000001 | 3.99999999999 | True | exact optimum gap 8.33333402284e-13; r_hat re-verified True |
| greedy_contrib | q=0.666666666666 | 0.333333333334 | 5 | 1 | none (re-propagation; bisect status non_monotone) |
| tighten-all | n=0.714285714285, q=0.714285714285, u=0.714285714285 | 0.857142857144 | 5 | 1 | none (re-propagation; bisect status ok) |
| greedy largest band | q=0.666666666666 | 0.333333333334 | 5 | 1 | none (re-propagation; band order q > u > n; bisect status non_monotone) |
| exhaustive search | q=0 | 1 | 2 | 1 | none (re-propagation; minimal size 1 of 3 subsets searched; r' = arm-1 removal of q, same run) |

## Q10_codeviating_rounding: additional: co-deviating sources, rounding raises r_e

- element `e`, bound eps = 1.75; arriving magnitude r_e = 2.5
- contributions a_e(s): s1 3, s2 1, t 0.5
- coupling rows of Xi_e: correlation row over {s1, s2}, rhs 0
- single removals, re-propagated r': s1 1.5, t 2, s2 3.5  (**removing s2 increases r_e**)
- contribution ranking: s1 > s2 > t; what-if ranking: s1 > t > s2; **disagree** (best by contribution: s1, best by what-if: s1)

| revision | k | total tightening | re-propagated r' | resolved | certificate |
|---|---|---|---|---|---|
| CAUSA-joint | s1=0.749999999999, s2=1, t=1 | 0.250000000001 | 1.75 | True | certified r_hat 1.75 (candidate C2_interior); dual bound on sum k 2.75, gap 5.83214032623e-13, gap>=0 True; Prop. 1 pass; read-back equal True |
| no-constraint ablation (coefficient-joint) | s1=0.0833333333327, s2=1, t=1 | 0.916666666667 | 1.25 | True | exact optimum gap 5.83343558643e-13; r_hat re-verified True |
| greedy_contrib | s1=0.75 | 0.25 | 1.75 | 1 | none (re-propagation; bisect status non_monotone) |
| tighten-all | s1=0.7, s2=0.7, t=0.7 | 0.900000000001 | 1.75 | 1 | none (re-propagation; bisect status ok) |
| greedy largest band | s1=0.916666666666, t=0 | 1.08333333333 | 1.75 | 1 | none (re-propagation; band order t > s1 > s2; bisect status non_monotone) |
| exhaustive search | s1=0 | 1 | 1.5 | 1 | none (re-propagation; minimal size 1 of 3 subsets searched; r' = arm-1 removal of s1, same run) |

