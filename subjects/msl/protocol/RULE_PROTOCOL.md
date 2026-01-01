# Rule protocol for the MSL parameter-binding subject

**Status: amended and committed before any rule is evaluated.** No MMSCORE or MATLAB run has touched these systems; every number below is Python arithmetic on the declared intervals and exact bindings.

## Amendment 1 (decision of the project lead; supersedes §1 "Placement" below)

**Placement is structural over *all derived elements*: component parameters, system-level values and record fields, reached by at least two distinct interval roots** (roots = overlay records with `owner_kind` system or record; reach is transitive through the binding graph). Chosen before any rule is evaluated; no threshold was tuned.

**Numbers superseded (`PROVENANCE.md`): the v0.2 population counts, the 0-of-14 branch check and related figures below were computed on a package of undetermined origin; the placement rule itself stands.**

Counts it selects (`rq3_spec/placement_counts_v02.csv`, `protocol.py --rule all_ge2`):

| population | systems | uncertain derived elements (denominator) | placed | of which component / system value / record field | systems with ≥ 1 placed |
|---|---:|---:|---:|---|---:|
| first package (v0.1), 8 systems | 8 | 52 | 11 | 11 / 0 / 0 (Cauer 3, AdvancedSolenoid 8) | 2 of 8 |
| reconvergence package v0.2, converted strong | 12 | 213 | 66 | 32 / 11 / 23 | 9 of 12 |
| reconvergence package v0.2, usable | 7 | 129 | 32 | 28 / 4 / 0 | 7 of 7 |
| v0.2 converted, all | 19 | 342 | 98 | 60 / 15 / 23 | 16 of 19 |

**Counts on the verified package (v0.2.2, sha256 `0b945b0e…`; supersede the v0.2 rows above), strict reading:** 11 strictly converted systems, 201 uncertain derived elements, **22 placed** (8 component / 14 system value / 0 record field); 5 of the 11 systems have at least one placed element (`rq3_spec/placement_counts_v021.csv`). The five induction-machine systems place 0 elements (one root reaches them). Secondary reading (VectorGroup-dependent transformer systems, not in any headline count): 4 more systems, 62 − 22 = 40 placed elements (counts in the CSV, column `placed_inferred`). No rule has been evaluated. AdvancedSolenoid and the other usable systems are not in v0.2.2 and are not covered.

(AdvancedSolenoid appears in both packages with the same 8 of 38.) Two things this placement does **not** do, stated so they are not read as results:
* It is orthogonal to reconvergence. The three induction-machine systems (39 of the 70 reconvergent elements, all exact cancellations of a single root `Rs`) place **0** elements, because only one root reaches them. Reconvergence is evaluated by the RQ3 spec (`rq3_spec/`), not by rules.
* Violation counts for the v0.2 systems have not been computed; §4 below still holds only for the first eight (the amended placement selects the same 11 elements there, so its counts are unchanged).

Two method notes since the first draft: (i) the arriving reading (§2) is now the corner enumeration *refined by bounded local optimisation and checked against 20 000-point sampling* (`corner_range`, `verify_range`), because an element can peak in the interior of the box (TestSensors `P` at the nominal `R`); all 70 reconvergent elements verified, all earlier numbers unchanged; (ii) every `if … then … else` in the v0.2 graphs was checked for branch constancy over the interval box (`piecewise_check.py`, `out_piecewise.json`): **0 of 14 conditional nodes can switch** (8 transformer conditions are string comparisons on `VectorGroup`, constant by construction and resting on the type-name inference; 5 battery nodes have no uncertain input; 1 battery node in a skipped system has an unresolved input and could not be checked). No element is marked "not modelled (piecewise)".

---

## Original draft (kept for the record; §1 is superseded by Amendment 1)

Written before any MMSCORE run on these systems. Nothing here was produced by MMSCORE; the violation counts are Python arithmetic on the declared intervals and the exact bindings (`protocol.py`, `out_protocol.json`; lookups in `admissible.py`). Once accepted, commit this file and `protocol.py` unchanged, then run.

## 1. Placement (structural, fixed in advance)

**P1 (primary).** A rule is placed on every *component parameter* (an element owned by a component instance) that is reached by **at least two distinct interval-carrying roots**, transitively through the bindings (declared overlay, `derived.csv` bindings, i.e. `core`). System-level intermediates (`c2`, `L1sigma`, …) are not placed.
**P0 (comparison).** Every uncertain component parameter (≥ 1 root). Not proposed as primary; reported to show what P1 discards.
The alternative "≥ 2 direct arguments" selects exactly the same elements as P1 in all 8 systems (it was computed; identical counts), so the choice between them is immaterial here.

| system | component params with an uncertain ancestor (denominator) | P1 selects | P0 selects |
|---|---:|---:|---:|
| CauerLowPassOPV | 9 | **3** (`C1.C`, `C6.C`, `C9.C`) | 9 |
| RobotR3_Motor | 1 | **0** | 1 |
| PreLoad | 0 | **0** | 0 |
| CompareTransformers | 2 | **0** | 2 |
| IndirectCooling | 0 | **0** | 0 |
| TwoMass | 0 | **0** | 0 |
| AdvancedSolenoid | 38 | **8** | 38 |
| IncompressibleFluidNetwork | 0 | **0** | 0 |
| **all 8** | **50** | **11** | **50** |

P1 selects elements in 2 of 8 systems; the other 6 have no rule to violate (4 have no propagation at all, 2 have only single-root elements). AdvancedSolenoid's 8: `g_mFeYokeSide1.l`, `g_mFeYokeSide2.l`, `g_mFeArm.l`, `g_mFeYokeBot.r_i`, `g_mAirPar.r_o`, `g_mLeak1.l`, `g_mLeak3.l`, `armature.m`.

## 2. Reading and rule form

*Arriving reading* of element E: the extreme deviation of E from nominal over the box of the interval-carrying roots that reach E (all other parameters at nominal), by corner enumeration of the exact expression in the roots (exact for an affine map; exact for a map monotone in each root, which holds for every binding here but is not machine-checked). This is the reading an exact propagation would deliver; MMSCORE's first-order figure differs for nonlinear bindings (fixture 4b: 0.27823 vs 0.29046 F). **Rule**: *arriving deviation ≤ bound*; violated otherwise. The same declared intervals feed all bounds; only the bound varies.

## 3. Bounds

**B-std: the next tighter class of the standard the interval already cites**, applied to the placed element by its unit, on its nominal value:

| element unit | declared class (source of the interval) | tighter class used as bound |
|---|---|---|
| m | ISO 2768-1 class m (rule R5, 16 of 145 intervals) | class f, by nominal size band |
| Ohm | IEC 60063 E24 ±5 % (R1, 22 of 145) | E48 ±2 % |
| F | IEC 60063 E12 ±10 % (R3, 6 of 145) | E24 ±5 % |
| other (H, kg, kg·m², N·m/A …) | no standard cited | **no B-std bound** |

Default-tier intervals (D1, ±10 %, 101 of 145) cite no standard and stay as declared. ISO 2768-1 half-widths (mm): f ±0.05 (0.5–3), ±0.05 (>3–6), ±0.1 (>6–30), ±0.15 (>30–120), ±0.2 (>120–400); m ±0.1, ±0.1, ±0.2, ±0.3, ±0.5. **The m column reproduces all 16 R5 rows of the overlay (16/16), which supports the table's form; the f column is from memory and must be checked against the standard text before this protocol is committed.** E-series tolerances (E12 ±10 %, E24 ±5 %, E48 ±2 %) are from memory of IEC 60063 as well.

**B-ε: sensitivity grid**, bound = ε·|nominal| with ε ∈ {1 %, 2 %, 5 %}, all placed elements regardless of unit.

## 4. Violations under P1 (declared roots, no MMSCORE)

| system | placed | B-std applicable / violated | ε = 1 % | ε = 2 % | ε = 5 % | arriving deviation, % of nominal (min / median / max) |
|---|---:|---|---:|---:|---:|---|
| CauerLowPassOPV | 3 | 3 / 3 (E24 5 %) | 3 | 3 | 3 | 10.22 / 10.44 / 10.59 |
| RobotR3_Motor | 0 | – | 0 | 0 | 0 | – |
| PreLoad | 0 | – | 0 | 0 | 0 | – |
| CompareTransformers | 0 | – | 0 | 0 | 0 | – |
| IndirectCooling | 0 | – | 0 | 0 | 0 | – |
| TwoMass | 0 | – | 0 | 0 | 0 | – |
| AdvancedSolenoid | 8 | 7 / 7 (ISO f; `armature.m` has none) | 8 | 6 | 5 | 1.27 / 10.33 / 46.41 |
| IncompressibleFluidNetwork | 0 | – | 0 | 0 | 0 | – |
| **all 8** | **11** | **10 / 10** | **11 / 11** | **9 / 11** | **8 / 11** | |

Same table under P0 (all 50 uncertain component parameters), for the size of the effect of the placement choice:

| system | placed | B-std applicable / violated | ε = 1 % | ε = 2 % | ε = 5 % | arriving % (min / median / max) |
|---|---:|---|---:|---:|---:|---|
| CauerLowPassOPV | 9 | 9 / 9 | 9 | 9 | 9 | 10.00 / 10.59 / 11.11 |
| RobotR3_Motor | 1 | 0 / 0 (kg·m²) | 1 | 1 | 1 | 10.00 |
| CompareTransformers | 2 | 2 / 2 (E48 2 %) | 2 | 2 | 2 | 5.00 |
| AdvancedSolenoid | 38 | 34 / 33 | 37 | 28 | 19 | 0.86 / 6.35 / 46.41 |
| others (4) | 0 | – | 0 | 0 | 0 | – |
| **all 8** | **50** | **45 / 44** | **49 / 50** | **40 / 50** | **31 / 50** | |

Does the grid give a spread rather than all-or-none? **Only in AdvancedSolenoid** (P1: 8/6/5 of 8; P0: 37/28/19 of 38). In CauerLowPassOPV and CompareTransformers every reading lies at or above 5 % (all roots are ±5 % or ±10 %), so ε ≤ 5 % gives "all violated" and B-std likewise; RobotR3_Motor is one pass-through of a ±10 % root. Across the 4 systems with propagation, 3 are degenerate. Two changes that would restore a spread, to be decided before committing (I did not apply them): add ε = 10 % and 12 % (Cauer's P1 readings are 10.22–10.59 %, so ε = 10 % flags 3/3 and 12 % flags 0/3; AdvancedSolenoid's five `r_arm` elements read 10.33–46.41 %, just above 10 %, so 10 % also separates them from its three ≤ 3.85 % elements), or bound against *tightened roots* (each standard-tier root moved one class tighter, default roots unchanged) instead of tightened bounds. The result depends strongly on the default tier (101 of 145 intervals are a ±10 % placeholder, D1): 5 of AdvancedSolenoid's 8 placed elements contain `r_arm` (default) and all 5 read ≥ 10 %.

## 5. Admissible sets for a possible RQ1 use

Question: do the library's parameter types declare `min`/`max` for the derived parameters? Answered from the pinned-commit text (`4c40388d…`, `Modelica/Units.mo` and the component files), read through WebFetch, i.e. through a summarising model: **treat the quoted declarations as faithful excerpts, not byte-exact, and recheck before pre-registering.** Not read: the `extends` chains of `Electrical.Analog.Interfaces`, `Mechanics.Rotational.Interfaces`, `Fluid.Interfaces`, `Magnetic.FluxTubes.Shapes.BaseClasses` (all 404 as tried), `Fluid.Valves` sub-files (404; `Valves.mo` read). A "none" below therefore means: none on the declaration line or its SI type; base classes may still add one.

Declared attributes found: **only `min = 0`, never a `max`.** On the type: `SI.Capacitance`, `SI.Mass`, `SI.Radius` (= `Length(min=0)`), `SI.Density`; on the parameter: `Inertia.J(min=0, start=1)`. None on `SI.Resistance`, `SI.Inductance`, `SI.Length`, `SI.Position`, `SI.Area`, `SI.TranslationalSpringConstant`, `SI.TranslationalDampingConstant`, `SI.ElectricalTorqueConstant`, `SI.MomentOfInertia`.

| system | derived rows | min declared | none | max declared | of the uncertain derived elements: min / none |
|---|---:|---:|---:|---:|---|
| CauerLowPassOPV | 11 | 11 (`C.C`, `c2`, `c4`: `SI.Capacitance`) | 0 | 0 | 11 / 0 |
| RobotR3_Motor | 4 | 2 (`C.C`, `Jmotor.J`) | 2 (`La.L`, `emf.k`) | 0 | 1 / 0 |
| PreLoad | 0 | – | – | – | – |
| CompareTransformers | 20 | 0 | 20 (`SI.Inductance`, `SI.Resistance`) | 0 | 0 / 2 |
| IndirectCooling | 0 | – | – | – | – |
| TwoMass | 0 | – | – | – | – |
| AdvancedSolenoid | 38 | 18 (radii, `armature.m`, `C`) | 20 (all `l`, `w`, `x_*`, `c`, `d`, `R`) | 0 | 18 / 20 |
| IncompressibleFluidNetwork | 3 | 0 | 3 (`Av`: only `fixed`, `start`) | 0 | – (constants) |
| **all 8** | **76** | **31** | **45** | **0** | |

Implication: the library gives, at most, the half-line [0, ∞) for 31 of 76 derived parameters and nothing for 45; **no bounded admissible set for any of them**. For RQ1 the admissible set would have to come from elsewhere (e.g. physical limits chosen and pre-registered, or the B-std/B-ε bands above). A `min = 0` bound is never active in these systems: every placed reading stays far from 0 (smallest lower reach: `armature.m` 0.0105 kg vs 0). Also note `Resistor.R` declares no `min`, consistent with Cauer's negative resistances (`R4 = -1`).

## 6. Open decisions before committing

1. P1 as primary (11 rules) or P0 (50)? P1 leaves 6 of 8 systems without rules.
2. Extend the ε grid (adding 10 %/12 %) or add the tightened-roots variant, since ε ≤ 5 % is degenerate in 3 of 4 propagating systems.
3. Verify ISO 2768-1 f and IEC 60063 tolerances against the standards; recheck the admissible-set declarations byte-exactly (or from a local MSL checkout at the pin).
4. Whether the hypothetical `f`,`n` overlay for CompareTransformers (only source of reconvergence) is added, and if so that it is registered with its ±ε.
5. First-order (MMSCORE) versus exact reading for the nonlinear elements (`C6.C`, `armature.m`, `C1.C`, `C9.C`): the rule should state which reading counts; the counts above use the exact range.
