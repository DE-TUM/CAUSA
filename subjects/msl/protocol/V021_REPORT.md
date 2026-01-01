# MSL subject rebuilt from icsa_reconvergence_scenarios v0.2.2 (revision 2: strict reading, three-way counts, interval-arithmetic comparison)

Pin: archive sha256 `0b945b0eaf7aae80a137470063c1d23f6378ddf1091f50384953ba892498dcec`, source commit `ec7641b` (branch `claude/serene-fermi-b1mz4g`; release commit `bf239ed`). v0.2.2 = v0.2.1 data + `tools/verify_graph_csv.py`. Python only; no MATLAB, no MMSCORE. Branch `msl-subject`; `final-chain` and `main` untouched.

## 1. Provenance (details and closure: `PROVENANCE.md`)

* The earlier reconvergence packages `…_v0.1.zip` (`279c6f94…`) and `…_v0.2.zip` (`0ac46dc4…`) are untracked files in the `LibraryCorpus` working tree. **`0ac46dc4…` is closed:** transcripts of LibraryCorpus-project session `ed39342a…` show the script `tools/export_recon_package.py` created by a Write call at 2026-09-29T15:02:53.950Z, edited twice, and run at 15:05:43Z, matching the script's and the zip's mtimes to the second; `0ac46dc4` occurs in none of the five transcripts. **`279c6f94…` stays undetermined** (its mtime, 14:34Z, precedes the script's first Write). Results built on either are superseded (banners), none deleted.
* Verification of v0.2.2: sha256 matches; 262 non-tools files identical to my v0.2.1 archive (manifests in `provenance/`); `verify_graph_csv.py` byte-identical to the blob at `ec7641b`; `python tools/verify_graph_csv.py --dir <v0.2.2>/scenarios` exit 0 — "21 systems, 114 of 114 (element, root) pairs reproduced with identical path counts; graph.csv reproduces reconvergence.csv exactly".

## 2. Conversion rules (strict reading)

* `role` decides: 1165 `binding` rows are nodes and edges; 543 `element` rows carry values only, create no edge, never re-aggregated. `value_source` kept on every converted value (`package:compiler|inlined|binding`, or `consumer-evaluated`). Not numeric sources, excluded and counted: boolean 78, string 30, enum/record reference 42 (150), plus non-scalar rows (array `fill/zeros` 51, matrix/array literal 21, other 24, call/constructor 7).
* **String operations are not evaluated.** Any element that depends on one is **UNMODELLED** (`string-dependent (VectorGroup)`): 24 elements in the four transformer systems. Reading `VectorGroup` off the type name is kept only as a **secondary reading** (`secondary_reading = INFERRED`, separate JSON directory, separate CSV column) and is in no headline count.
* PermeanceActuator (no `compiler` value): structure only. Nonlinear relations are detected positively and flagged `taylor_enclosure`; zero is distinct from unavailable; no hypothetical interval (sources are the package's 97 interval roots).
* **Constants not in the package** (`Modelica.Constants`), from the pinned MSL clone (`LibraryCorpus/data/raw/ModelicaStandardLibrary`, HEAD `4c40388dde27ccb6702cea876adbf54c76d75b97`, read with `git show <commit>:Modelica/Constants.mo`): **`g_n`** — file `Modelica/Constants.mo`, **line 38**, `final constant SI.Acceleration g_n=9.80665 "Standard acceleration of gravity on earth"`, value **9.80665** m/s² (used in Vehicle `fRoll`, `fGrav`). **`mu_0`** — same file, **line 55**, `final constant SI.Permeability mu_0 = 1.25663706212e-6`; in this library version it is **not** `4*pi*1e-7` (a comment at line 36 says it was before 2019). My earlier conversions substituted `4*pi*1e-7`; that affected only PermeanceActuator (structure-only, no numbers) and the superseded outputs, and is corrected in `graph3_load.py`.

## 3. Reconversion of the 21 strong systems (strict)

Strict conversion: **11 of 21** (at least one strictly modelled reconvergent element). Not strictly converted, with reasons: AsymmetricalLoad, Rectifier12pulse, Rectifier6pulse, TransformerTestbench (all reconvergent elements are string-dependent, UNMODELLED; secondary-reading JSONs only); PermeanceActuator (structure-only); BatteryDischargeCharge, CCCV_Cell, CCCV_CellRC, CCCVcharging, ShowImpedance (every reconvergent element is a record aggregate `…cellData`, no scalar value).

| system | strict conv. | elements | sources conv./roots | relations (edges) linear / nonlinear-enclosed | UNMODELLED numeric rows | pairs by status |
|---|---|---:|---|---|---:|---|
| BasicMachines_IMS_Start | yes | 38 | 6/6 | 26 / 8 | 0 | modelled 14 |
| DCPM_CurrentControlled | yes | 24 | 4/4 | 17 / 5 | 1 | modelled 2 |
| IMS_Characteristics | yes | 16 | 2/2 | 8 / 8 | 0 | modelled 8, structure_only_nonscalar 1 |
| IMS_Start | yes | 38 | 6/6 | 26 / 8 | 0 | modelled 15 |
| IMS_Start_Polyphase | yes | 40 | 7/7 | 27 / 8 | 0 | modelled 14, structure_only_nonscalar 1 |
| Machines_IMS_Start | yes | 28 | 7/7 | 15 / 8 | 0 | modelled 10 |
| PartialControlledDCPM | yes | 14 | 1/1 | 10 / 2 | 2 | UNMODELLED 3, modelled 5 |
| Polyphase_TestSensors | yes | 9 | 2/2 | 2 / 8 | 0 | modelled 2 |
| QuasiStatic_Polyphase_TestSensors | yes | 9 | 2/2 | 2 / 8 | 0 | modelled 2 |
| SignalGenerator | yes | 16 | 4/4 | 9 / 8 | 0 | modelled 1 |
| Vehicle | yes | 18 | 5/5 | 11 / 7 | 0 | modelled 1 |
| AsymmetricalLoad, Rectifier12pulse, Rectifier6pulse, Transformers_TransformerTestbench | no (secondary JSON only) | – | –/20 | – | – | UNMODELLED 6 each (string-dependent) |
| BatteryDischargeCharge, CCCV_Cell, CCCV_CellRC, CCCVcharging, ShowImpedance | no | – | –/17 | – | – | structure_only_nonscalar 6, 1, 1, 1, 1 |
| PermeanceActuator | no | – | –/14 | – | – | structure_only 1 |
| **strict total** | **11/21** | **250** | **46/97** | **153 / 78** | **3** | |

Relations are edges (231 = 153 + 78; 78 nonlinear edges are enclosed with a remainder in the soundness reference). Reconvergence, 114 pairs / 111 elements: **modelled 74 / 74, UNMODELLED 27 / 27** (string-dependent 24, no numeric model 3), structure_only_nonscalar 12 / 9, structure_only 1 / 1. Strict pairs: **66 exact cancellation, 2 partial, 6 same-sign**. Secondary INFERRED reading (24 pairs; 16 partial, 8 same-sign): outside every count above. `validate_json.py`: **0 errors on all 15 files** (11 strict + 4 secondary; `provenance/validate_json_v021_output.txt`).

## 4. Go/no-go counts, three ways

| | (a) strict | (b) strict, excluding elements that depend on consumer-evaluated values | (c) distinct constructions |
|---|---:|---:|---:|
| systems | 11 | 7 | 6 constructions strictly modelled |
| reconvergent elements | 74 | 59 | – |
| exact cancellation / partial / same-sign | 66 / 2 / 6 | 54 / 0 / 5 | see §5 |
| elements with non-zero arriving half-width | 13 | 8 | 5 constructions |
| … also without consumer-evaluated dependence | – | 8 | 3 constructions (DC machine PID tuning, DC drive data, SignalGenerator) |

(b): 15 of the 74 strict elements depend on a binding I evaluated (10 `IM_SlipRingData`, 4 TestSensors, 1 Vehicle); the 114 such bindings are listed in `PRODUCER_REQUEST.md` (26 of them lie upstream of a strict element).

**Go/no-go by (c), stated plainly.** Distinct constructions with strictly modelled reconvergence: **6**; with non-zero arriving half-width: **5**; with non-zero half-width and no consumer-evaluated dependence: **3**. Against the threshold [5]: 6 and 5 meet it (5 exactly at the threshold), 3 does not. The systems count (11) is misleading here: 5 of the 11 systems are one construction whose exact arriving width is 0.

## 5. Constructions (`rq3_spec/constructions_v021.csv`; definition: same defining equations on the reconvergent paths, system/record-level path nodes, instance prefixes stripped, Jaccard ≥ 0.5; within-group minimum 0.75, between-group maximum 0.0 — `construction_similarity_v021.csv`)

| construction | systems | strict elements | exact / partial / same-sign | non-zero width | elements without consumer dependence |
|---|---|---:|---|---|---:|
| IM_SlipRingData record (`turnsRatio` from `Rs`) | BasicMachines_IMS_Start, IMS_Characteristics, IMS_Start, IMS_Start_Polyphase, Machines_IMS_Start (5) | 61 | 61 / 0 / 0 | **no** (0 of 61) | 51 (all zero width) |
| DC machine PID tuning (`k`, `Ta` from `Ra`) | DCPM_CurrentControlled | 2 | 2 / 0 / 0 | yes (2) | 2 |
| DC drive data (`Td`, `Tsigma`, `kpI` from `fS`) | PartialControlledDCPM | 5 | 0 / 0 / 5 | yes (5) | 5 |
| Polyphase TestSensors (`Z`, `P`, `S` from `R`) | Polyphase, QuasiStatic.Polyphase (2) | 4 | 2 / 2 / 0 | yes (4) | 0 |
| OpAmps.SignalGenerator (`R2 = R1*Vps/VAmp`) | SignalGenerator | 1 | 1 / 0 / 0 | yes (1) | 1 |
| Vehicle (`fRoll`/`fGrav` from `m`) | Vehicle | 1 | 0 / 0 / 1 | yes (1) | 0 |

(The two DC constructions are separate because their equations do not overlap; whether they count as one "DC-PM" family is a judgement I did not make.) Secondary reading, not counted: the transformer record (`TransformerData`, 4 systems, 24 elements).

## 6. Plain interval arithmetic next to the [inner, outer] bracket (computed; `rq3_spec/rq3_soundness.csv`)

Natural extension of each relation evaluated once per relation in dependency order, each intermediate its own interval (definition in `rq3_spec/README.md`); it encloses the inner range in 98 of 98 rows.

* **61 strict elements with exact half-width 0** (`IM_SlipRingData`): outer half-width 0.0; naive interval arithmetic gives a **positive** half-width in 61 of 61 — absolute 1.3e-8 to 2.0e-5 (median 1.6e-6), 2e-5 to 8e-5 of the nominal.
* **13 strict elements with non-zero width** (naive vs inner half-width; inner = outer to within 5.7e-15 relative):

| element | system | class | inner | outer | naive IA | naive/inner | first-order |
|---|---|---|---:|---:|---:|---:|---:|
| `r2.i.start` | SignalGenerator | exact cancellation | 0.00157895 | 0.00157895 | 0.00415205 | 2.630 | 0.0015 |
| `P` | Polyphase, QuasiStatic | exact cancellation | 4454.77 | 4454.77 | 9985.44 | 2.242 | 4242.64 |
| `k`, `PID.k` | DCPM_CurrentControlled | exact cancellation | 0.166667 | 0.166667 | 0.37037 | 2.222 | 0.15 |
| `S` | Polyphase, QuasiStatic | partial cancellation | 8157.71 | 8157.71 | 12163.7 | 1.491 | 7500 |
| `driveData.kpP`, `Tfw`, `Tiw`, `Tsigma`, `Tsub` | PartialControlledDCPM | same-sign | (equal to naive) | | | 1.000 | |
| `gain.k` | Vehicle | same-sign | 2.81205 | 2.81205 | 2.81205 | 1.000 | 2.37171 |

Range of naive/inner over the 13: min 1.000, median 1.491, max 2.630; equal to the exact half-width in 6 (all same-sign), over-estimated in 7 (all the cancelling ones). The first-order half-width under-covers the inner one in 36 of 98 rows.

## 7. Structure-only, non-scalar, UNMODELLED, secondary lists

* UNMODELLED, string-dependent (24; secondary INFERRED reading exists): `transformer.L1sigma, L2sigma`, `transformerData.L1sigma, L2sigma, Z1ph, Z2ph` in AsymmetricalLoad, and the same six names with `transformer1`/`transformerData1` (Rectifier6pulse), `transformer2`/`transformerData2` (Rectifier12pulse), `transformer`/`transformerData` (TransformerTestbench).
* UNMODELLED, no numeric model (3): `currentController.k`, `driveData.kpI`, `driveData.kpw` (PartialControlledDCPM; `motorData.La` is not a node).
* structure_only_nonscalar: `battery1.cellData`, `battery2.cellData`, `cellData1.OCV_SOC_internal`, `cell.cellData` (×2 systems), `battery.cellData`, `impedance.cellData`, `resistor.R_ref` (IMS_Characteristics, `fill`), `rheostatM.RStart` (IMS_Start_Polyphase). structure_only: PermeanceActuator `material.mu_r`.

## 8. Census consistency (not adjusted on either side)
Strong 21 = the producer's 21; reconvergent elements 111 distinct (system, element) = the producer's 111 (114 pairs). Not-strong 378 and undetermined 112 of 511 cannot be checked from a strong-only package; the archive's `SCAN_REPORT.md` still shows 124 / 366 — update requested in `PRODUCER_REQUEST.md`.

## 9. Consumer checks (`consumer_checks_v021.py`, `provenance/out_consumer_checks_v021.json`)

| check | exact count |
|---|---|
| rebuild by path counting from `role=binding` rows | 21 of 21 systems, 114 of 114 pairs equal; 111 distinct elements |
| counterfactual: element rows given edges | 0 of 21 systems differ (this failure does not occur here) |
| rows | binding 1165, element 543; 845 binding rows valued; 543 of 543 element rows valued; 543 of 543 element `parent` is a binding row |
| `value_source` over all 1708 rows | compiler 1070, inlined 283, none 320, binding 35 (= README, `graph_index.json`) |
| evaluator vs package values, 394 comparable bindings | 0 mismatches (1e-8 relative); 3 through inlined `convertResistance`/`convertAlpha` |
| interval roots, `graph.csv` vs `intervals.csv` (bounds, tier) | 97 of 97 |
| hand fixtures F1 (exact cancellation) and F2 (same-sign with a valid zero), written before generation | all checks pass (`provenance/fixture_check_v021.txt`) |

## 10. Deviations, each with its reason
1. Consumer-evaluated values: 114 unvalued numeric bindings evaluated by me (flagged); rules cover only unvalued Boolean/String/enum. Counted separately in (b).
2. "Converted" = at least one scalar strictly modelled reconvergent element.
3. PermeanceActuator's tracing pair is listed (status `structure_only`); drop the row if tracing counts are "RQ3 numbers".
4. Three outer bounds hit the time budget (still rigorous, gaps ≤ 5.6e-16).
5. Constructions are grouped by my equation-signature rule (threshold 0.5, separation clean: 0.75 vs 0.0); the grouping is a judgement stated in the CSV.
6. Placement counts only (amended rule): strict 11 systems, 201 uncertain derived elements, 22 placed (8 / 14 / 0; 5 systems with ≥ 1); no rule evaluated.

## 11. Open questions for the producer
See `PRODUCER_REQUEST.md`: the 114 bindings as compiler values; post-fix `SCAN_REPORT.md` (112/378); `motorData.La`; `VectorGroup` as a node; `Modelica.Constants` members as constants (`g_n` line 38, `mu_0` line 55 differ from what a reader would assume); scalar battery reconvergence; PermeanceActuator values; `library-default`.
