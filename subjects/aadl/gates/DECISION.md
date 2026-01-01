# Decision (GATES.md, PLAN.md), 2026-10-22

| gate | A | B | record |
|---|---|---|---|
| G0 semantic fidelity | PASS | PASS | G0.md |
| G1 propagation | PASS (176 rows, max rel. diff 3.0e-14 / 0) | PASS | G1.md |
| G2 revision | PASS (73 tasks) | PASS (38 tasks) | G2.md (two zero-source defects found and fixed: 483d8cf, 10badb4) |
| G3 audit | PASS (212/212) | PASS (173/173 real defects; 16 equivalent mutants) | G3.md |
| G4 coverage | FAIL: no evidence for shared-source revision | FAIL | G4.md |

**Outcome 2: G0–G3 pass, G4 fails — keep the corpus in the main evaluation and add AADL as one subject.**

The failing item is shared-source revision: no violated AADL rule has a joint revision that needs less tightening
than greedy by contribution. Multi-source attribution and cross-view dependencies have evidence without the corpus.
