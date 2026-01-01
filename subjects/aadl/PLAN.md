# Plan: replace the corpus by external subjects (2026-10-22)

Copied verbatim from the claude.ai project (user, 2026-10-22); the project copy is the original.

GOAL: decide whether the self-built corpus is replaced in the main evaluation by external subjects: AADL (6 OSATE example systems, 21 authored requirements), Modelica libraries, CoCoME, UncertainTree and fixtures F1–F3. The corpus stays in the replication package. Palladio is out.

GATES
- G0, semantic fidelity: every rule and source maps to an original declaration; budgets never constrain their own predictions; one model per package or view.
- G1, propagation: CAUSA matches expected.csv (176 AADL rows) to a relative difference of at most 1e-9.
- G2, revision: revisions are certified and confirmed by re-propagation. The optimal objective values match expected_revisions.csv (and expected_valhi.csv); revision vectors are not compared.
- G3, audit: mutants on external magnitude rules, with clean controls. valhi rules are outside the audit's semantics (Definition 2), so they are excluded and the exclusion is reported.
- G4, coverage: each RQ keeps evidence for multi-source attribution, cross-view dependencies, shared-source revision, and the fixture limitations.

DECISION
1. G0–G4 pass: replace the corpus in the main evaluation.
2. G0–G3 pass, G4 fails: keep the corpus and add AADL as one subject.
3. G0–G2 fail: stop and report.

REPORTING RULES
- Report "21 authored requirements (72 rules after mapping)".
- Count distinct models, elements and relations.
- Give A and B side by side for every uncertainty-bound result; B is the primary evidence for authored uncertainty.
- Report value bounds separately, including those certified unrealizable because the nominal value exceeds the bound.
- Describe the sampling revision as "fix the dispatch offset", not "synchronise".
- The worked case leads with variant B (tighten thr_collect from 1..3 to 1.5..2.5 ms) and includes a table of OSATE's report versus what CAUSA adds.

Table II: recount every row under one rule. Each model, element, relation, source, scoped element and rule is counted once (distinct across scenario files and variants), relations are counted one per equation, with rule edges excluded, and sources are the distinct roots with nonzero width. Give the old and the new numbers for UncertainTree, CoCoME, the Modelica libraries, the corpus, and AADL A/B.

Timings: report today's audit and per-rule-set times as provisional only. Tonight, rerun the full scaling study (all 18 series, with Eq. 8 and the fixed audit) plus the per-rule-set times in one session, on a quiet machine. I will close everything except MATLAB. Do not mix sessions in one table.
