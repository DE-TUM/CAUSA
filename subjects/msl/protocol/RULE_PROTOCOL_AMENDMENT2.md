# MSL rules and λ evaluation: pre-registration (Amendment 2 to RULE_PROTOCOL.md)

**Written 2026-10-07, before any rule is evaluated and before any MSL run under the amended semantics.** Branch `msl-rules`, cut from `msl-subject` at `48170e9`. Only the v0.2.2 package is used: its **11 strict systems**. The 4 secondary (VectorGroup-inferred) systems are not ruled and not in any headline count.

**User decisions (2026-10-07):** use MSL for both purposes, soundness/tightness with λ and the rule-based questions, following the recommendations in this file.

## Decisions

1. **ε grid {1, 2, 5, 10} %** of |nominal|, fixed here and not tuned afterwards. Amendment 1 noted that {1, 2, 5} % marks nearly everything violated; 10 % is added for that reason, before any reading.
2. **Copies counted once.** An element whose only defining relation is the identity `X = 1.0*Y + 0.0` from another placed element is a copy of Y; chains collapse. The 22 placed elements form **15 quantities**, and each quantity gets one rule set, placed on its representative (the member with a non-identity definition).
3. **B-std only for component values.** A rule one IEC 60063 class tighter than the class the component kind cites applies only to a quantity that sets a resistor or capacitor:
   - `R2` → `r2.R`: E24 ±5 % → **E48 ±2 %**;
   - `C` → `c.C`: E12 ±10 % → **E24 ±5 %**.
   - `k` (DCPM) has unit Ω but is a controller gain, so it gets the grid only.
   - Source of the tolerances: a secondary source (Wikipedia, "E series of preferred numbers", read 2026-10-07: E12 10 %, E24 5 %, E48 2 %, defined by IEC 60063:2015). The standard's own text was not read.
4. **No source-specific rules.** No engineering reason per input can be stated, so none is invented.
5. **No retained reading.** The library declares no admissible limit beyond `min = 0` (RULE_PROTOCOL §5), which is never active. MSL tests the arriving reading only.

## Rules

`rq3_spec/rules_v021.csv`, written by `rules_v021.py` (deterministic). It stops if the placement differs from `rq3_spec/placement_counts_v021.csv`.

| system | quantities (copies) | rules |
|---|---|---:|
| DCPM_CurrentControlled | `Ta` (`Ti`, `PID.Ti`), `k` (`PID.k`) | 8 |
| Polyphase_TestSensors | `IRMS` (`constI.k`), `P`, `Q`, `S` | 16 |
| QuasiStatic_Polyphase_TestSensors | `IRMS` (`constI.k`), `P`, `Q`, `S` | 16 |
| SignalGenerator | `C` (`c.C`), `R2` (`r2.R`), `r2.i.start` | 12 + 2 B-std |
| Vehicle | `fDrag`, `gain.k` | 8 |
| **5 of 11 systems** | **15 quantities (22 elements)** | **62** (60 grid, 2 B-std) |

The other 6 strict systems (induction machines) are reached by a single root and carry no rule. They are evaluated in Part A only.

**Rule form:** `r_e ≤ bound` (norm threshold on the arriving half-width, as in the corpus).
- **Verdict:** pass, violated, or **undefined**. An undefined r_e is never a pass.
- **Reading:** r_e = hw(D_e) from the Phase 2 element-state module, **including the λ factors**.
- **Also reported, not graded:** the protocol's deviation reading max(hi − n, n − lo), with n the nominal.

## Evaluation plan

**Part A: soundness and tightness (all 74 strict elements of the 11 systems).**
- Inputs: `rq3_spec/rq3_soundness.csv` (inner, outer and naive-IA half-widths).
- Report r_e and a_e(λ), as planned in `eval_fix/MSL_RISK_CHECK.md`.
- **Pass criterion:** r_e ≥ inner_halfwidth and signed D_e ⊇ [inner_lower, inner_upper].
- **Any r_e < inner_halfwidth is a soundness failure: stop and report.**
- Also report r_e − outer (absolute and as a ratio; for the 61 zero-width elements absolute and relative to nominal), and r_e against naive IA.

**Part B: rules (62).**
- Per rule: verdict, r_e, bound, a_e(s) for every source and a_e(λ).
- Per violated rule: the single-rule revision program (CAUSA-joint, `mag` task with eps = bound), with re-propagation and readback, exactly as for the corpus.

**Run conditions:** the Phase 2 module at the then-current `phase2-design` commit (recorded), one MATLAB process under the lock. No bound, grid value or placement changes after this commit. Every result is reported, including violations and undefined readings.

## Amendment 2a (2026-10-07, before the run): half-width columns

**Found before running.** Phase 2's `eval_fix/phase2/V3_V5.md` (step 3, `03003ce`) records that the `*_halfwidth` columns of `rq3_spec/rq3_soundness.csv` are the **radius about the nominal**, max(upper − nominal, nominal − lower), not (upper − lower)/2. The Part A criterion "r_e ≥ inner_halfwidth" above would therefore compare a half-width with a radius.

**Corrected Part A criteria:**
- **Soundness (graded):** signed D_e ⊇ [inner_lower, inner_upper]. Any failure is a stop.
- **Tightness (reported):** half-widths are computed from the bounds, inner_hw = (inner_upper − inner_lower)/2, and likewise outer and naive. Reported: r_e − outer_hw and r_e / outer_hw (for the 61 zero-width elements, absolute and relative to the nominal), and r_e against naive_hw.
- **Also reported, as before:** the radius columns, for comparison with `MSL_RISK_CHECK.md`. It used the radii, so its "first order below inner on 12 of 13" is re-checked here against the bounds.

**Prior result, recorded for comparison:** Phase 2 already ran the enclosure check at `03003ce` (`V3_V5.md`): 74 of 74 strict elements with D_e ⊇ inner; certificates 0 STOP over 338 MSL LPs; flint 85 of 85 MSL remainders verified. Part A re-runs it at the current `phase2-design` commit.

Nothing else changes: Part B, the rules, bounds and placement are as above.
