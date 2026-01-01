# AADL and Palladio subjects for CAUSA: report

## Summary (latest pass)

- **Table II (AADL, distinct across roots and variants; same counting rules as the UncertainTree row, 9.1):**
  21 models, 279 elements, 976 relations, parts / sources 55 / 395 (A) and 55 / 178 (B), 72 rules (36 valhi + 36
  mag_arr) from 21 authored requirements; 6 source sets (7 subject folders), 19 scenarios, 38 flow declarations.
- **Verdicts (88 rule instances):** violated 73 in A, 38 in B; cross-view 72 / 30 (8.2).
- **Value bounds (9.2):** of the violated valhi rules, 32 of 35 (A) and 32 of 33 (B) are unrealizable (nominal above
  the bound); the realizable ones have least revisions verified by LP duality and vertex enumeration.
- **G0 pre-check (9.3):** PASS for all 7 subject folders; n = 15 elements with alternative declarations.
- **Audit label (9.4):** no consumer parses it; no consumer change.
- **Worked case (9.5, WORKED_CASE.md):** variant B first, OSATE report next to CAUSA's additions (CAUSA side to be
  confirmed by MATLAB).
- Palladio is excluded from the paper (8.7). No MATLAB was run in any pass.

Status of the phases is kept in the table at the end of this file (section 7).

## 0. Schema of the existing subjects (Phase 0)

Read from the repository at `master` = `3365928`. Files read: `subjects/cocome/cocome_mms_affine.json`,
`subjects/uncertaintree/utree_cps4DiscreteAndContinousUncertaintyTest_mms.json`, a corpus scenario,
`approach/src/dataprep/load_mms_scenario.m`, `approach/src/+mmscore/+state/compute.m`,
`approach/adjust/p3_measure.m`, `eval/common/harness/p3_batch.m`, `eval/common/causa_subject.m`,
`eval/common/harness/tasks_original/{cocome_RT,ut_ov}.json`, `approach/audit/v2_to_audit.py`,
`eval/rq1_audit/ut/a11_audit_input.py`.

### 0.1 Scenario file (`*_mms.json`), read by `load_mms_scenario(path, scenario_id)`

A JSON **list** of scenarios; one is selected by `scenario_id`.

| field | content |
|---|---|
| `scenario_id`, `name`, `description`, `nl_description` | strings |
| `models[]` | the views: `{id, name, type, elements[]}` |
| `models[].elements[]` | `{id, name, symbol, unit, uncertainty | fixed_value, classification}`; `symbol` is unique per scenario and is the name used in expressions and task files |
| `uncertainty` | `{min, max, source, type: "interval", zonotope: {type: "constrained_zonotope", center, G: [hw], A, b}}`; one generator per scalar element |
| `fixed_value` | a number: a point element (no generator) |
| `classification` | `{uncertainty_category, source_domain}` (descriptive) |
| `consistency_relations[]` | one entry per **input slot** of an equation: `{id, from_element_id, to_element_id, operator, expression, upr_type, affine_coeff, affine_offset, provenance, description}`. Slots with the same target and identical `expression` text are one equation (`compute.m: equation_table`); the offsets of the slots are **summed**. `operator: "affine"` with numeric `affine_coeff`/`affine_offset` makes the coefficients authoritative. |
| rule edge | a relation with `operator` `<=` or `>=` from the bounded element to a `fixed_value` bound element; never part of the physical system (SEMANTICS 12.3) |
| `defining: true` | optional on a relation: the designated defining relation when an element has more than one equation (SEMANTICS 12.9). Two marked equations refuse the scenario; several and none marked leave contributions undefined (`designation_missing`). |
| `correlations` | optional; not used here |
| `provenance` | free object; UncertainTree uses `scoped_parts` for the scoped elements |

How `compute.m` classifies an element: a bound of a rule edge → `spec_bound`; target of an equation
→ `target` (derived; its own band is ignored for D_e); otherwise a band → `root_band` (a **source**);
otherwise `root_fixed` (a constant). So **sources = elements with an uncertainty band and no
equation**. Derived elements in CoCoME and UncertainTree still carry a band (their forward interval);
the new subjects follow UncertainTree and write it, marked `type: "derived"` in the source note.

### 0.2 Rules

Rules are not stored in the scenario file. They are task entries read by `p3_batch.m`:
`{id, file, sid, element, kind: "mag" | "limit_hi", eps | limit, rule_element, declared_by}`.
`p3_measure.m`: `mag` reads r_e = hw(D_e) (the arriving reading `mag_arr(eps)`), `limit_hi` reads hi(D_e)
(`valhi(limit)`). For the RQ1 rule audit the scenario is converted by `approach/audit/v2_to_audit.py:convert_scenario`
with rules `(id, element, "mag", eps)` → `phi: {op: mag, k: arr, eps}`; the audit has no `valhi` atom.
`valhi` is represented as the spec-bound rule edge (as CoCoME `RT <= RT_max`) plus a `limit_hi` task.

### 0.3 How CoCoME and UncertainTree were added

- CoCoME: vendored upstream files (`PCM4.0/`, `kieker/`), a builder `build_cocome_scenario.py` next to them,
  `PROVENANCE.md` (repo, commit, clone date), the scenario JSON; task `eval/common/harness/tasks_original/cocome_RT.json`.
- UncertainTree: one scenario JSON per upstream test, a pre-registration of the rules declared by us
  (`UT_RULES_PREREG.md`), per-relation `provenance` strings quoting the upstream source line, tables of
  excluded sources (`excluded_sources.csv`); tasks `ut_ov.json`.
- Task file paths are mapped by `eval/common/causa_subject.m`; a path it does not know is accepted if it is a
  file, so new subjects need no change to the code when the task file names `subjects/aadl/...` relative to the
  repository root (MATLAB started in the root).

### 0.4 Layout used for the new subjects

`subjects/aadl/<subject>/` and `subjects/palladio/<subject>/` hold the scenario JSON, `provenance.csv`,
`tasks.json` (the p3 harness format), `audit_rules.json` (input for `convert_scenario`), and the vendored
upstream files are **not** copied (they are pinned by commit and fetched by `tools/*/fetch.sh`). The extractors
are in `tools/aadl/` and `tools/palladio/` as requested; the repository had no `tools/` folder (CoCoME keeps its
builder next to the data). This is the one place where the layout departs from the existing convention.

## 1. What was extracted

Upstream pins: `osate/examples@8db5647c7d9d7a55edbb23b1d3d792c6f5315733`, `osate/osate2@d1aa7f7fbca3cb41d92c40d788101ca3dcf0a100`
(semantics), `PalladioSimulator/Palladio-Example-Models@4a8dc455216774435fefd42965b848851f7658ee`,
`PalladioSimulator/Palladio-Core-Commons@2fd5f42bab776a4de410c06246c50de15bd274f3` (DoublePDF semantics). Fetch with
`tools/aadl/fetch.sh` and `tools/palladio/fetch.sh`. Upstream files are not copied into the repository.

Counts per scenario: *views* = models with elements; *authored* = sources whose interval is an authored range;
*sem.-derived* = sources OSATE builds from point values (sampling, queuing, Deadline); *const* = point values and
missing values (OSATE contributes 0); *eq* = equations (one per end-to-end flow); *rules* = valhi + mag_arr.

| subject (source) | scenario = root | views | authored | sem.-derived | const | eq | rules | skipped |
|---|---|---|---|---|---|---|---|---|
| latency_cs (`latency-case-study/`, 4 packages) | integration.i (functional only) | functional | 5 | 0 | 0 | 2 | 4 | – |
| | integration.software_generic | functional, software | 6 | 3 | 0 | 2 | 4 | – |
| | integration.software_distributed | functional, software, platform, integration | 11 | 5 | 1 | 2 | 4 | – |
| | integration.software_integrated{,1,2} | – | – | – | – | – | – | excluded: ARINC 653 partitions (MAPPING §7) |
| latency_distributed (`latency-distributed.aadl`) | latencytest.{generic, distributed, nobus, unbound} | software, integration | 0 | 3 | 0 | 1 | 2 each | – |
| | latencytest.normal | software, platform, integration | 2 | 3 | 1 | 1 | 2 | – |
| | latencytest.partitioned_{sei,local,distributed} | – | – | – | – | – | – | excluded: partitions |
| samplework (`sampleWork.aadl`) | SensorProcessing.impl | software | 4 | 4 | 2 | 1 | 2 | `processing.pipeline` is not instantiated by any root (commented out upstream) |
| stabilator (`AircraftStabilator.aadl` + `DataDictionary.aadl`) | AircraftStabilator.i | platform, software, integration | 3 | 2 | 1 | 2 | 4 | EMV2 annexes (skipped by the parser) |
| speed_regulation (`speed-regulation/model/`, 5 packages) | integration.generic | devices, software, integration | 5 | 40 | 0 | 23 | 2 | 22 of 23 flows have no Latency requirement: no rule |
| | integration.implementation1 | devices, software, platform, integration | 7 | 47 | 0 | 23 | 2 | 20 enclosure elements (synchronous round-up) |
| | integration.implementation2 | devices, software, platform, integration | 9 | 47 | 0 | 23 | 2 | as above |
| patterns (`core-examples/patterns/`) | producer-consumer example.i | software, platform, integration | 2 | 3 | 1 | 1 | 2 | – |
| | sense_actuate example.i | software, platform, integration | 2 | 2 | 3 | 1 | 2 | 3 missing values (no CET on sensor, processing, actuator) |
| | voter example.i | software, platform, integration | 2 | 12 | 0 | 3 | 6 | – |
| esweek_ex3 (`esweek2016-tutorial/solutions/exercice3` + exercise1/2 packages it imports) | integration.functional | software, integration | 0 | 11 | 0 | 4 | 8 | – |
| | integration.local | software, platform, integration | 6 | 11 | 4 | 4 | 8 | 5 enclosure elements |
| | integration.distributed | software, platform, integration | 8 | 11 | 5 | 4 | 8 | – |
| display_system (subject 7, `core-examples/avionics-display/Display_System.aadl`) | Display.Impl (165 flows, point requirements) | – | – | – | – | – | – | excluded: every flow crosses feature-group connections, which the mapping treats as opaque (MAPPING §8); the engine cannot see the port inside the group, so OSATE's sampling/queuing/data size cannot be reproduced. A first run without this guard gave D_e ≈ [0, 0.05] ms for 5–20 Hz threads (no sampling), which is wrong, so nothing was emitted |
| **Palladio** screencast_mediastore (excluded from the paper, 8.7) | Cacheless / EnqueueDownloadCache / InstantDownloadCache, one usage scenario each | repository, usage model (system, allocation, resource environment: coefficients only) | 4 | 0 | 1 | 1 | 3 (declared by us) | parameter-dependent demands, guarded branches on `audioRequest.Count`, the parametric loop, network: `screencast_mediastore/excluded.csv` |
| **Palladio** simple_optimisation | default, default_c4, newWithComposites | – | 0 | – | – | – | – | every demand is `LognormMoments(x, c.VALUE)` (unbounded, parameter-dependent): no source survives, no scenario emitted |

Per subject folder: `<s>_mms.json` (scenarios), `provenance.csv` (one row per property read: file, line or XMI id,
property, value as read; `MISSING` rows for the gaps), `second_determinations.csv`, `excluded.csv`, `rules.json`,
`tasks_all.json` / `tasks_violated.json` (p3 harness format), `audit/<scenario>.json` (RQ1 audit input, `mag_arr`
rules only), and for Palladio `tails.csv`. Run configs: `subjects/aadl/run/*.json`, `subjects/palladio/run/*.json`.

Checks that ran here (all pass): parser/instance/engine unit tests on inline AADL; re-reading every provenance
line with a regular expression independent of the parser and checking the value (AADL), re-reading every XMI id
and demand specification (Palladio); each equation reproduces the bands written into the JSON;
`tools/aadl/osate_check.py` — the latency engine against OSATE's own regression results
(`analyses/org.osate.analysis.flows.tests/models/**/results/testFlowLatency/*.result`, produced by OSATE with the
same defaults): **35 of 35 comparable flows agree** on actual min and max; 24 result files are outside the subset
(partitions 17, nested virtual-bus bindings 2, Reference_Time 1, components as flow segments 2, negative bus
Transmission_Time 1, empty model 1; 27 flows in all, per file and reason in `results/review/aadl_osate/osate_check.csv`).
Correction 2026-10-23: negative_time.aadl was counted as a partition model; it is a bus with
`Transmission_Time => -20 ms .. -10 ms` and no partition.
That check found two engine bugs, fixed before any subject verdict was computed: nested
`Required_Virtual_Bus_Class` was not followed; two parallel connections with the same end points shared one key.

## 2. Mapping decisions and judgement calls

The mappings are `subjects/aadl/MAPPING.md` and `subjects/palladio/MAPPING.md`, each committed before any
extraction (commits `c99b990` and `7efb624`). Decisions, with the
judgement calls marked **(J)**:

1. Semantics = OSATE's flow latency analysis at its defaults AS-MF-DL-EQ, read from the osate2 source
   (files listed in MAPPING §0). The latency is the affine sum of OSATE's contributors (all coefficients ≥ 0), so
   interval arithmetic = OSATE's [Σ min, Σ max].
2. Views: one per package for multi-package subjects; by concern (functional/software/platform/integration, devices
   counted as platform as in the AADL standard) for single-file packages **(J)**. An element lives where the
   property association that gives its value is written; a contained association belongs to the enclosing
   implementation's view **(J)**. The end-to-end latency and its requirement live where the ETEF is declared (for an
   inherited ETEF, the ancestor: in latency_cs the requirement is in the functional view).
3. One element per (property association, the instance OSATE reads it from) **(J)**: two threads of the same
   classifier give two CET sources; a bus classifier's Transmission_Time gives one source per bus instance; a
   required protocol's Latency is read from the classifier and is one shared source.
4. (a) Processing: OSATE's selection, end by end. With CET and flow-spec Latency, CET is the designated
   defining relation; the flow-spec Latency is a second determination. With an assigned Deadline (DL default),
   the element is `[CET.min, Deadline]`, a mixed semantics-derived source. Without CET and Latency, OSATE uses
   the default `Deadline => Period`, giving `[0, Period]` (stabilator `CLTask`, esweek devices).
5. (b) Sampling: periodic receiver on a data port, asynchronous: source `[0, P]` with `P = prevPeriod` when the
   period is a multiple of it (OSATE). Same-processor connections after an earlier sampling point: OSATE
   rounds up (non-affine); written as the enclosure `[0, P]`, element flagged.
6. (c) `Actual_Processor_Binding` adds no contributor; it only decides synchronous vs asynchronous and partitions.
   `Actual_Connection_Binding` adds bus transmission `Fixed + size × PerByte` (two sources, coefficient = data
   size in bytes from Data_Size / Base_Types) and, on a non-periodic bus, bus queuing `[0, Σ other connections'
   max transmission]` (semantics-derived, endpoint-coupled: revising the transmission sources in CAUSA does not
   move this bound) **(J: modelled as an independent source)**.
7. Port queuing `[0, Queue_Size × d]` (sampleWork: d = worst-case processing, endpoint-coupled) **(J)**.
8. Rules only from `Latency` on end-to-end flows: `valhi(hi)` + `mag_arr((hi−lo)/2)`; necessary, not sufficient
   for window containment (`lo ≤ min D_e` is not checked; `expected.csv` reports `min_below_req_lo` as information).
   `mag_arr((hi−lo)/2)` is exactly OSATE's own jitter warning (`max − min > hi − lo`). 22 of 23 speed-regulation
   flows carry no Latency and get no rule.
9. Excluded: ARINC 653 partitions (6 roots). `latencytest.partitioned_sei` declares partitions through
   `SEI::Is_Partition`, which osate2 d1aa7f7 ignores (it reads partitions only from bound virtual processors);
   it is excluded as committed (it would duplicate `generic`) — recorded in MAPPING §9.
10. Second determinations are **not** written as equations (CAUSA would intersect them, which is not OSATE's
    semantics) **(J)**; they are listed in section 5.
11. esweek_ex3 imports packages of exercise1/2; those files are parsed but only exercise3 roots are scenarios.
12. Palladio: D = Σ w_i d_i / rate_i (constant branch probabilities and loop counts as weights, i.e. the
    expectation over constant-probability branches, each demand over its support) **(J)**; one source per (demand,
    assembly context); repeated execution adds to the coefficient **(J)**; time unit s (rates are per second);
    `DoublePDF` support starts at 0 when the first box has mass (Palladio `IBoxedPDF`: "the lower left corner of
    the leftmost box is always (0,0)"); a guarded branch excludes all its alternatives **(J)**; the older feature
    name `signature_EntryLevelSystemCall` / `signatures__Interface` in `default_c4.usagemodel` is read as the PCM 5
    name. The processing rates live in the resource-environment view but enter only as coefficients, so that view
    (and system, allocation) has no elements: CAUSA cannot name them in an attribution **(J)**.

## 3. Results (Phases 4 and 5)

Oracle: `tools/aadl/oracle.py`, `tools/palladio/oracle.py` — interval arithmetic on the emitted JSON, verdicts,
contributions |coefficient| × half-width (exact; they sum to r_e). Agreement column: AADL D_e against the OSATE
rules re-implemented in `tools/aadl/latency.py` and run directly on the AADL sources (rounded to 1e-3 ms as OSATE
does) — **68/68 agree**; Palladio: r_e against an independent per-source recomputation — **9/9 agree**.
**OSATE itself was not run**: the OSATE product download host (osate-build.sei.cmu.edu) is blocked by the proxy and
the GitHub releases API returned 403; building osate2 from source needs the Eclipse p2 repositories, which are not
an allowed registry. The engine was instead checked against OSATE's recorded regression results (section 1).
Full rows: `subjects/aadl/expected.csv`, `subjects/palladio/expected.csv`.

### AADL (68 rules: 61 violated, 7 satisfied)

| subject | scenario (root) | flow | D_e [ms] | r_e | valhi(hi) | mag_arr(e) | top source (view, share) | semantics-derived share of r_e | cross-view | enclosure |
|---|---|---|---|---|---|---|---|---|---|---|
| latency_cs | integration_i | etef0 | [9, 14] | 2.5 | ok (30.0) | ok (5.0) | `Lp_a_actuating_sink` (functional, 0.4000) | 0.0000 | – | no |
| latency_cs | integration_i | etef1 | [9, 14] | 2.5 | ok (30.0) | ok (5.0) | `Lp_a_actuating_sink` (functional, 0.4000) | 0.0000 | – | no |
| latency_cs | integration_software_generic | etef0 | [5, 50] | 22.5 | **violated** (30.0) | **violated** (5.0) | `Ls_a_tc_datain` (software, 0.4444) | 0.8889 | yes | no |
| latency_cs | integration_software_generic | etef1 | [5, 50] | 22.5 | **violated** (30.0) | **violated** (5.0) | `Ls_a_tc_datain` (software, 0.4444) | 0.8889 | yes | no |
| latency_cs | integration_software_distributed | etef0 | [9.032, 60.48] | 25.724 | **violated** (30.0) | **violated** (5.0) | `Ls_a_tc_datain` (software, 0.3887) | 0.8195 | yes | no |
| latency_cs | integration_software_distributed | etef1 | [9.032, 60.48] | 25.724 | **violated** (30.0) | **violated** (5.0) | `Ls_a_tc_datain` (software, 0.3887) | 0.8195 | yes | no |
| latency_distributed | latencytest_generic | etef0 | [6, 70] | 32 | **violated** (10.0) | **violated** (2.5) | `Ls_r_task1_inp` (software, 0.7812) | 1.0000 | yes | no |
| latency_distributed | latencytest_distributed | etef0 | [6, 70] | 32 | **violated** (10.0) | **violated** (2.5) | `Ls_r_task1_inp` (software, 0.7812) | 1.0000 | yes | no |
| latency_distributed | latencytest_normal | etef0 | [16.001, 100.01] | 42.0045 | **violated** (10.0) | **violated** (2.5) | `Ls_r_task1_inp` (software, 0.5952) | 0.7618 | yes | no |
| latency_distributed | latencytest_nobus | etef0 | [6, 70] | 32 | **violated** (10.0) | **violated** (2.5) | `Ls_r_task1_inp` (software, 0.7812) | 1.0000 | yes | no |
| latency_distributed | latencytest_unbound | etef0 | [6, 70] | 32 | **violated** (10.0) | **violated** (2.5) | `Ls_r_task1_inp` (software, 0.7812) | 1.0000 | yes | no |
| samplework | sensorprocessing_impl | datasetProcessing.processingflow | [90, 1690] | 800 | ok (2000.0) | **violated** (250.0) | `Lq_datasetProcessing_tg_taskA_samplesIn` (software, 0.3750) | 0.9750 | no | no |
| stabilator | aircraftstabilator_i | critical1 | [4, 46] | 21 | **violated** (20.0) | **violated** (2.5) | `Lp_StabilatorController_CLTask_CmdFlow` (software, 0.4762) | 0.9524 | yes | no |
| stabilator | aircraftstabilator_i | critical2 | [4, 46] | 21 | **violated** (20.0) | **violated** (2.5) | `Lp_StabilatorController_CLTask_CmdFlow` (software, 0.4762) | 0.9524 | yes | no |
| speed_regulation | integration_generic | f0 | [70, 674] | 302 | ok (900.0) | **violated** (100.0) | `Lp_warning_alert_f0` (devices, 0.6291) | 0.8510 | yes | no |
| speed_regulation | integration_implementation1 | f0 | [80.0001, 704.001] | 312.001 | ok (900.0) | **violated** (100.0) | `Lp_warning_alert_f0` (devices, 0.6090) | 0.8237 | yes | yes |
| speed_regulation | integration_implementation2 | f0 | [270.25, 1174.62] | 452.188 | **violated** (900.0) | **violated** (100.0) | `Lp_warning_alert_f0` (devices, 0.4202) | 0.5683 | yes | yes |
| patterns | producer_consumer_example_i | f0 | [10.002, 90.02] | 40.009 | **violated** (50.0) | **violated** (15.0) | `Lp_consumer_prs_thr_f0` (software, 0.2499) | 0.7498 | yes | no |
| patterns | sense_actuate_example_i | f0 | [20.002, 120.04] | 50.019 | **violated** (50.0) | **violated** (15.0) | `TTf_eth0` (platform, 0.3998) | 0.6000 | yes | no |
| patterns | voter_example_i | f0 | [10.002, 150.06] | 70.029 | **violated** (50.0) | **violated** (15.0) | `Lbq_eth_producer0_prs_producer_thr_dataout_voter_aab958` (integration, 0.4287) | 0.8571 | yes | no |
| patterns | voter_example_i | f1 | [10.002, 150.06] | 70.029 | **violated** (50.0) | **violated** (15.0) | `Lbq_eth_producer1_prs_producer_thr_dataout_voter_136cad` (integration, 0.4287) | 0.8571 | yes | no |
| patterns | voter_example_i | f2 | [10.002, 150.06] | 70.029 | **violated** (50.0) | **violated** (15.0) | `Lbq_eth_producer2_prs_producer_thr_dataout_voter_26f581` (integration, 0.4287) | 0.8571 | yes | no |
| esweek_ex3 | integration_functional | etef0 | [0, 91000] | 45500 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6593) | 1.0000 | yes | no |
| esweek_ex3 | integration_functional | etef1 | [0, 91000] | 45500 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6593) | 1.0000 | yes | no |
| esweek_ex3 | integration_functional | etef2 | [0, 91000] | 45500 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6593) | 1.0000 | yes | no |
| esweek_ex3 | integration_functional | etef3 | [0, 91000] | 45500 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6593) | 1.0000 | yes | no |
| esweek_ex3 | integration_local | etef0 | [200.4, 91604] | 45701.8 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6564) | 0.9956 | yes | yes |
| esweek_ex3 | integration_local | etef1 | [200.4, 91604] | 45701.8 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6564) | 0.9956 | yes | yes |
| esweek_ex3 | integration_local | etef2 | [200.4, 91604] | 45701.8 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6564) | 0.9956 | yes | yes |
| esweek_ex3 | integration_local | etef3 | [200.4, 91604] | 45701.8 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6564) | 0.9956 | yes | yes |
| esweek_ex3 | integration_distributed | etef0 | [201.404, 91606] | 45702.3 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6564) | 0.9956 | yes | no |
| esweek_ex3 | integration_distributed | etef1 | [201.404, 91606] | 45702.3 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6564) | 0.9956 | yes | no |
| esweek_ex3 | integration_distributed | etef2 | [201.404, 91606] | 45702.3 | **violated** (10000.0) | **violated** (2500.0) | `Lp_cooler_f0` (integration, 0.6564) | 0.9956 | yes | no |
| esweek_ex3 | integration_distributed | etef3 | [201.404, 91606] | 45702.3 | **violated** (10000.0) | **violated** (2500.0) | `Lp_heater_f0` (integration, 0.6564) | 0.9956 | yes | no |

*Cross-view* = the rule is violated and at least one source with a non-zero contribution lies in a view other
than the scoped element's view. Every violated AADL rule except sampleWork (single software view) is cross-view.

**Without the semantics-derived sources** (sampling, queuing, Deadline intervals) only 3 of 23 `mag_arr`
violations remain: `latency_distributed/normal` (bus Transmission_Time, platform), `speed_regulation/implementation2`
and `patterns/sense_actuate` (bus Transmission_Time, platform). In the other 20 the violation is produced by the
OSATE semantics (sampling delays `[0, P]` up to `[0, 60 s]` in esweek), not by authored ranges (computed from the
`semantics_derived_share` column).

### Palladio ScreencastMediaStore (rules declared by us; D is a total service demand, not a response time) — **excluded from the paper** (section 8.7)

| scenario | D [s] | nominal c_D | r_e | rule (declared by us) | eps | verdict (full support) | r_e at 1-99 % | verdict at 1-99 % | top source (share) |
|---|---|---|---|---|---|---|---|---|---|
| mediastore_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag10 | 0.00401088 | violated | 0.000984467 | satisfied | `d_MediaManagement_JNDI_RMI_overhead_0_CPU_2` (0.4000) |
| mediastore_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag25 | 0.0100272 | violated | 0.000984467 | satisfied | `d_MediaManagement_JNDI_RMI_overhead_0_CPU_2` (0.4000) |
| mediastore_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag50 | 0.0200544 | violated | 0.000984467 | satisfied | `d_MediaManagement_JNDI_RMI_overhead_0_CPU_2` (0.4000) |
| mediastoreenqueuedownloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag10 | 0.00401088 | violated | 0.000984467 | satisfied | `d_EnqueueDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |
| mediastoreenqueuedownloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag25 | 0.0100272 | violated | 0.000984467 | satisfied | `d_EnqueueDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |
| mediastoreenqueuedownloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag50 | 0.0200544 | violated | 0.000984467 | satisfied | `d_EnqueueDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |
| mediastoreinstant_downloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag10 | 0.00401088 | violated | 0.000984467 | satisfied | `d_InstantDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |
| mediastoreinstant_downloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag25 | 0.0100272 | violated | 0.000984467 | satisfied | `d_InstantDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |
| mediastoreinstant_downloadcache_realisticusagescenario | [0.0150366, 0.0651811] | 0.0401088 | 0.0250722 | mag50 | 0.0200544 | violated | 0.000984467 | satisfied | `d_InstantDownloadCache_JNDI_RMI_overhead_0_CPU` (0.4000) |


All three variants give the same D: the cache components' download paths sit under guarded branches and a
parametric loop on `audioRequest.Count`, so what remains is the four JNDI/RMI overhead demands (one `DoublePDF`,
used in four actions) and the constant `storeFile` demand. All 9 declared rules are violated at full support and
none at the 1 %–99 % ranges (`tails.csv`: 96.1 % of every source's support width lies in the outer 2 % of its
mass; support [0, 25 072 240] vs 1–99 % [250 591, 1 235 057] work units).

## 4. Best candidate for a worked software-intensive case

**`latency_cs` / `integration.software_distributed`** (the OSATE latency case study, with a published description:
REACTION 2014, linked from its README). Reasons: four authored packages that are genuine 42010 views (functional
budgets, software, platform, deployment); sources in three of them (CET in software, bus Transmission_Time and the
protocol Latency in platform, bus queuing from the integration bindings); the requirement lives in the functional
view while every contributing source lies elsewhere (cross-view); two flows share the actuator-side elements
(`Ls_a_tc_datain`, `Lp_a_tc_collect_path`, `TTf_p_a_bus`), so a revision acts on both rules; second determinations
are present and explainable (functional flow budgets versus the realisation). Its weakness, stated up front: 82 %
of r_e comes from the two sampling delays `[0, 20 ms]`, which OSATE derives from the 20 ms periods; with authored
ranges only, both rules would hold (r_e 4.64 ≤ 5; hi 20.48 ≤ 30). If the paper needs a violation driven by an
authored range, `patterns/sense_actuate` (bus Transmission_Time, platform view, 40 % share; authored-only r_e
20.0 > 15) or `latency_distributed/normal` are the fallbacks, but both are single-file pattern/test models with
missing values.

## 5. Threats

- **Uncertainty from semantics, not authoring.** 213 of 285 AADL sources (75 %) are semantics-derived; they dominate
  r_e in 20 of 23 violated `mag_arr` rules (above). The intervals `[0, P]` are OSATE's worst/best-case bounds of a
  phase offset, not an engineer's uncertainty about a value. Several models are point-valued apart from this
  (latency_distributed generic/distributed/nobus/unbound and esweek functional have **no** authored source).
- **Second determinations** (the paper says no element has more than one determining relation; these subjects
  contradict it for the AADL models; after follow-up step 1 the functional budgets are rules, the remaining cases are
  listed in 8.1). Not emitted as equations; listed per subject in `second_determinations.csv`:
  - flow-spec Latency next to CET (CET designated): sampleWork threadA..D (400..500 / 200..300 / 100..200 /
    200..300 ms vs CET 40..50 / 20..30 / 10..20 / 20..30 ms, lines 19/34/46/58), latency_distributed `sender`,
    `receiver` (lines 17, 31; there the Deadline is designated for the maximum, CET.min for the minimum, and
    CET.max 7 ms is a further determination of the upper end; also speed_regulation `warning_alert`, Deadline 400 ms
    with CET 20..50 ms, devices.aadl:261-262);
  - budgets of expanded flow specs vs their realisation: latency_cs `s1/s2.sensor_source` 1..3 ms,
    `p.processing_path0/1` 3..4 ms, `a.actuating_sink` 5..7 ms (functional.aadl:11/23/32), stabilator
    `StabilatorController.fp` 3..5 ms (AircraftStabilator.aadl:156);
  - bus `Latency` 1..1 ms next to `Transmission_Time` (TT designated): latency_distributed `b`, patterns `eth`/`eth0`,
    speed_regulation `can`, `bus1`, `bus2`.
- **Non-affine OSATE behaviour**: synchronous round-up written as enclosure `[0, P]` (speed_regulation
  implementation1/2: 20 elements; esweek local: 5) — for those rules a `valhi` violation in the enclosure does not
  imply an OSATE error; partitions excluded (6 roots); totals rounded to 1e-3 ms by OSATE; endpoint-coupled queuing
  bounds are frozen at extraction; OSATE attaches bus queuing only to the **last analysed flow** through a
  connection (`connectionsToContributors.put` overwrites). This is reproduced and matters: speed_regulation f0 shares
  connection c080 (bound to `can` / `bus1`) with later flows, so f0 gets no bus queuing and D_e is [80.0, 704.0]
  (implementation1) and [270.25, 1174.6] (implementation2); had f0 been analysed last, hi would be 885.1 and 3214.6
  (verdicts unchanged). The analysis order is now determined from the osate2 source (follow-up step 5, MAPPING §9),
  not assumed; only speed_regulation f0 is order-dependent (`order_dependent = 1`): in esweek the shared queues have
  zero waiting time. The first extraction had the flows of one classifier in reverse order; fixed before the
  report (MAPPING §9).
- **Subject provenance**: all AADL models are SEI tutorials, pattern libraries or test models
  (`latency-distributed.aadl` says "contains models to test the latency plugin"), not industrial; several have
  missing values (sense_actuate: no CET at all) and the speed-regulation model specifies a requirement on one of
  23 flows. Palladio MediaStore is an academic exemplar.
- **Palladio rules are declared by us** (10/25/50 % of the nominal D); nothing in the model requires them.
- **Palladio tails dominate**: the worst-case support is 25× the 1–99 % width; every declared rule flips from
  violated to satisfied when the tails are cut. Interval bounds over PDF supports overstate the spread.
- **Demand, not response time**: D ignores queueing, contention, passive resources and the network (whose
  latency is `Norm(0.07, 0.03)`, unbounded); it is also only the extracted part — every parametric demand and the
  `Count`-guarded paths (zip packaging, file retrieval, the caches' downstream calls) are left out, so D is far below
  the real demand of a download.
- **Oracle independence**: the AADL agreement column compares the JSON with the same engine that wrote it; its
  independent anchor is the 35/35 agreement with OSATE's recorded results, which cover the constructs used here
  except multi-package `extends` chains and inherited flows (exercised only by the unit tests and hand checks).

## 6. Commands for tomorrow (MATLAB R2025a, CORA set up as for the paper)

Nothing in `approach/`, `eval/` or the existing subjects was changed; task paths `subjects/...` are accepted by
`eval/common/causa_subject.m` because they are files relative to the root.

```matlab
cd <CAUSA root>; startup
% 1. D_e of every rule element vs the oracle (prints per row; writes expected_causa.csv next to the input)
addpath subjects/aadl/run
check_states('subjects/aadl/expected.csv')
check_states('subjects/palladio/expected.csv')
% 2. RQ3/RQ4 harness on the violated rules (single source, joint, ordered revision)
for s = {'latency_cs','latency_distributed','samplework','stabilator','speed_regulation','patterns','esweek_ex3'}
    run_p3(['subjects/aadl/run/' s{1} '.json']);
end
run_p3('subjects/palladio/run/screencast_mediastore.json');
% 3. RQ1 rule audit (mag_arr rules; the audit has no valhi atom), one scenario at a time, e.g.
addpath eval/rq1_audit/ut
a11_audit('results/rq1_audit/rerun/aadl', 'subjects/aadl/latency_cs/audit/aadl_latency_cs_integration_software_distributed.json', 'latency_cs_distributed')
a11_audit('results/rq1_audit/rerun/palladio', 'subjects/palladio/screencast_mediastore/audit/pcm_screencast_mediastore_mediastore_realisticusagescenario.json', 'mediastore_cacheless')
```

`a11_audit` writes the label `utree_cps4` into its CSV (hard-coded); the file name carries the right name.
Expected outcome of step 1: D agrees on all 176 AADL rows (both variants; variant B rows are read from `<s>_mms_B.json`) and the 9 Palladio rows (within 1e-9 relative). If `run_p3` objects to a target
element that also carries a band (the end-to-end and D_total elements carry their forward interval, as in
UncertainTree), that is the first place to look. Python checks (no MATLAB):

```sh
sh tools/aadl/fetch.sh /tmp/src && sh tools/palladio/fetch.sh /tmp/src
AADL_SRC=/tmp/src python -I -m unittest discover -s tools/aadl/tests
PCM_SRC=/tmp/src  python -I -m unittest discover -s tools/palladio/tests
python -I tools/aadl/osate_check.py /tmp/src/osate2 /tmp/osate_check.csv
python -I tools/aadl/extract.py /tmp/src && python -I tools/aadl/oracle.py /tmp/src      # regenerates subjects/aadl
python -I tools/palladio/pcm.py /tmp/src && python -I tools/palladio/oracle.py          # regenerates subjects/palladio
```

## 7. Status of the phases

| phase | status |
|---|---|
| 0 orient, schema | done (section 0) |
| 1 AADL sources pinned | done (`tools/aadl/fetch.sh`) |
| 2 mapping committed before computation | done (AADL `c99b990`, Palladio `7efb624`; later changes in each MAPPING §9) |
| 3 extraction + tests | done for subjects 1–6; subject 7 (Display_System) parsed (after adding `inverse of`) but excluded: feature-group connections are outside the subset (supporting them means resolving feature-group members and inverses on both connection ends) |
| 4 AADL oracle | done (68 rules); OSATE not run (blocked), engine checked against OSATE's regression results |
| 5 Palladio | done: ScreencastMediaStore (3 scenarios, 9 rules declared by us); SimpleOptimisation fully excluded |
| 6 report | this file |
| follow-up 1: functional budgets as rules | done (8.1; MAPPING §9) |
| follow-up 2: variants A/B | done (8.2; `expected.csv`, `variant_summary.csv`, `<s>_mms_B.json`) |
| follow-up 3: sampling as a decision | done (8.3; `provenance.csv` columns) |
| follow-up 4: expected revisions | done (8.4; `expected_revisions.csv`) |
| follow-up 5: flow order, a11_audit label | done (8.5; order determined from source, `order_assumed=0`) |
| follow-up 6: worked case | done (`WORKED_CASE.md`) |
| follow-up 7: numbers for the paper | done (8.7; Palladio marked excluded from the paper) |
| third pass 1: distinct Table II counts | done (9.1, `table2_counts.csv`, `tools/aadl/counts.py`) |
| third pass 2: value-bound results | done (9.2, `expected_valhi.csv`, `tools/aadl/valhi.py`) |
| third pass 3: G0 pre-check | done (9.3, `g0_check.csv`, `tools/aadl/g0_check.py`), all PASS |
| third pass 4: audit label consumers | done (9.4), nothing to fix |
| third pass 5: worked case, OSATE side | done (9.5, `WORKED_CASE.md`) |

Branch: work is on `feat-aadl-subjects` (from `master` 3365928; the repository has no `main`, `master` is the default),
pushed to `origin/feat-aadl-subjects` and mirrored to the session branch `claude/feat-aadl-palladio-subjects-olspk9`.

## 8. Follow-up (second pass)

### 8.1 Functional budgets as rules (step 1)

How OSATE treats them (osate2 d1aa7f7): it never compares a flow-spec budget with its realisation. The instance
replaces a flow spec that has a flow implementation by that implementation
(`EndToEndFlowSession.processSubcomponentFlow`), so the budget is not a flow element; the latency report reads
flow-spec `Latency` only on leaf flow specs as their "expected" value (`FlowLatencyAnalysisSwitch.mapComponentInstance`,
`setExpectedMaximum/Minimum`), sums those into the "specified" total (`LatencyContributor.getTotalMaximumSpecified`,
`LatencyReportEntry.getMaximumSpecifiedLatency`) and compares only end-to-end totals with the flow's `Latency`
(`LatencyReportEntry.genResult`). No other analysis in `analyses/` or `alisa/` reads a flow-spec `Latency`.

Change (MAPPING §9, semantics-driven, no verdict prompted it): in latency_cs `software_generic` and
`software_distributed`, the five functional budgets (functional.aadl:11, 23, 32) are rules `valhi(max)` and
`mag_arr((max − min)/2)` on new derived elements `Lpath_<component>_<flow>` whose single defining relation is the
realisation (sum of the OSATE contributors inside the expansion). 10 scoped elements, 20 rules; the end-to-end
intervals are unchanged (every previous A value and verdict is identical).

**Elements that still have more than one determining property after the change** (none is written as a second
equation in the JSON, so in the scenario files every element has exactly one defining relation; in the AADL model
these elements are determined twice):

| subject | element | designated (OSATE uses) | second determination |
|---|---|---|---|
| latency_distributed | processing of `s.task1` (fsource) | CET.min 3 ms (l.21) for the minimum, Deadline 10 ms (l.20) for the maximum | flow-spec Latency 4..6 ms (l.17); CET.max 7 ms (l.21) |
| latency_distributed | processing of `r.task1` (fsink) | CET.min 3 ms (l.35), Deadline 10 ms (l.34) | flow-spec Latency 2..3 ms (l.31); CET.max 7 ms (l.35) |
| latency_distributed | bus `b` (root `normal`) | Transmission_Time (l.98) | bus Latency 1..1 ms (l.97) |
| samplework | threads taskA..taskD | CET 40..50 / 20..30 / 10..20 / 20..30 ms (sampleWork.aadl:20, 35, 47, 59) | flow-spec Latency 400..500 / 200..300 / 100..200 / 200..300 ms (l.19, 34, 46, 58) |
| stabilator | path through `StabilatorController` (fp) | realisation by threads Monitor and CLTask | process flow-spec Latency 3..5 ms (AircraftStabilator.aadl:156): a process type in a mixed single-file package, not functional/abstract, so not reclassified; the same treatment would apply if it were accepted as a budget |
| speed_regulation | processing of `warning_alert` | CET.min 20 ms (devices.aadl:262), Deadline 400 ms (l.261) | CET.max 50 ms (l.262) |
| speed_regulation | buses `can`, `bus1`, `bus2` | Transmission_Time (platform.aadl:103, 111) | bus Latency 1..1 ms (l.101, 109) |
| patterns | bus `eth` / `eth0` | Transmission_Time (producer-consumer.aadl:56, voter.aadl:56, sense_actuate.aadl:65) | bus Latency 1..1 ms (l.54, 54, 63) |

### 8.2 Two variants (step 2)

Variant A: all sources. Variant B: authored ranges only; every OSATE-derived interval is a constant at its centre
(MAPPING §9; value in `provenance.csv` `variant_b_value`). `expected.csv` now has a `variant` column (176 rows =
88 rules × 2). Summary (`variant_summary.csv`):

| subject | rules (A = B) | violated A | violated B | cross-view violated A | cross-view violated B | of which valhi A / B | of which mag_arr A / B |
|---|---|---|---|---|---|---|---|
| latency_cs | 32 | 20 | 10 | 20 | 10 | 10 / 8 | 10 / 2 |
| latency_distributed | 10 | 10 | 6 | 10 | 2 | 5 / 5 | 5 / 1 |
| samplework | 2 | 1 | 0 | 0 | 0 | 0 / 0 | 1 / 0 |
| stabilator | 4 | 4 | 2 | 4 | 2 | 2 / 2 | 2 / 0 |
| speed_regulation | 6 | 4 | 2 | 4 | 2 | 1 / 1 | 3 / 1 |
| patterns | 10 | 10 | 6 | 10 | 6 | 5 / 5 | 5 / 1 |
| esweek_ex3 | 24 | 24 | 12 | 24 | 8 | 12 / 12 | 12 / 0 |
| **TOTAL** | 88 | 73 | 38 | 72 | 30 | 35 / 33 | 38 / 5 |

Most `mag_arr` violations disappear in B (38 → 5); the `valhi` violations mostly stay (35 → 33) because the
nominal (centre) latency already exceeds the bound: those are not uncertainty problems.

### 8.3 Sampling as an architectural decision (step 3)

`provenance.csv` has two new columns for semantics-derived elements: `revision_meaning` (what scaling the element by
k means) and `variant_b_value` (the constant used in variant B). For a sampling delay `[0, P]`:

| k | CAUSA revision (half-width scaled, centre P/2 kept) | architectural reading |
|---|---|---|
| 1 | `[0, P]` | asynchronous periodic receiver, unknown phase (OSATE AS default) |
| 0 < k < 1 | `[P/2·(1−k), P/2·(1+k)]` | receiver phase known up to k·P (offset scheduling with jitter k·P). A shorter receiver period P' = k·P gives `[0, k·P]` instead: same width, different centre, so a period change is not exactly a CAUSA revision |
| 0 | the constant P/2 | fix the dispatch offset (time-triggered phasing): the receiver reads at a fixed, known offset after the sender |

What OSATE does under its **synchronous-system setting** (`asynchronousSystem = false`), from
`LatencyReportEntry.getActualLatency` (osate2 d1aa7f7), SAMPLED branch: if the previous connections are
synchronous or of unknown synchrony **and** an earlier sampling point exists (`wasSampled()`), the maximum becomes
`FlowLatencyUtil.roundUpDiff(cumulative latency since the last sampling point, P)`, a value in `[0, P]` (it is P when
the cumulative latency is 0, 0 when it is a multiple of P), and the minimum is 0; otherwise (first periodic
receiver after a non-periodic source, or an asynchronous connection between components with different
`Reference_Time`) it stays `[0, P]`. The same round-up is used for delayed connections (both ends) and periodic
protocols (`doSampledProtocol`). So the synchronous setting **does change these terms**, but it does not give 0: the
OSATE delay under its synchronous setting is a non-affine function of the upstream latency (which this mapping writes as the
enclosure `[0, P]` where OSATE applies it already under AS, i.e. for same-processor connections). The only way to
get a zero sampling delay in OSATE is an immediate connection (`Timing => immediate`), which removes the sampling
contributor. Other derived elements: port queuing (k<1: smaller queue or faster receiver), bus queuing (k=0: no
contention, e.g. a dedicated or time-triggered bus), mixed processing `[CET.min, Deadline]` (k<1: tighter deadline).

### 8.4 Expected revisions (step 4)

`subjects/aadl/expected_revisions.csv`: one row per violated `mag_arr` rule and variant (43 rows: 38 in A, 5 in B),
computed in Python from the scenario JSON (`tools/aadl/oracle.py`). Columns: contributions per source
(|coefficient| × half-width, with the source's view), the best single removal (largest contribution) and the r_e
after it, whether it resolves the rule, every single removal that would resolve it, and the least-total-tightening
revision of Eq. (8) — min Σ(1 − k_s) s.t. Σ c_s k_s ≤ ε, 0 ≤ k_s ≤ 1 — with its k per revised source, total cut,
number and views of revised sources, and the predicted r_e after revision (= ε). For one separable constraint the
LP optimum cuts the largest contributions first and scales the last one; a unit test checks this against all LP
vertices on 300 random instances. Ties are broken by symbol name; where two sources have equal contributions
(e.g. the two 20 ms sampling delays) CAUSA may pick the other one with the same total cut. Compare with the
`causa_joint` and `removal` fields of the `run_p3` output.

### 8.5 Fixes (step 5)

- Flow analysis order: determined from the source (MAPPING §9: `getAllContentsOfType` pre-order over
  `instance.ecore`, `getAllEndToEndFlows` farthest ancestor first, `EndToEndFlowSession.commit` in creation order).
  The engine follows it; no value changed. `order_assumed = 0` in every row. Values that depend on the order
  (OSATE's last-flow-wins bus queuing) are flagged `order_dependent = 1`: speed_regulation `implementation1` and
  `implementation2`, flow f0, both rules, both variants (8 rows).
- `eval/rq1_audit/ut/a11_audit.m` takes the scenario label from the audit input's `id` (separate commit, only that
  file). For the UncertainTree input this label is now `a11_utree_cps4` instead of `utree_cps4`; reruns of the
  UncertainTree audit therefore differ from the record in that one column.
- `subjects/aadl/run/check_states.m` reads variant-B rows from `<s>_mms_B.json`.

### 8.6 Worked case (step 6)

`subjects/aadl/WORKED_CASE.md`: latency case study, `integration.software_distributed`; alternative
`patterns/sense_actuate`.

### 8.7 Numbers for the paper (step 7)

Palladio (`subjects/palladio/`) stays in the repository but is **excluded from the paper**: its rules are declared
by us (Palladio states no numeric requirement), and every verdict flips with the distribution tails (all 9 rules
violated over the full support, none over the 1–99 % range). The numbers below are AADL only (subjects
latency_cs, latency_distributed, samplework, stabilator, speed_regulation, patterns, esweek_ex3; 19 scenarios;
Display_System excluded).

Table II row (same counting as `results/tables/t1_subjects.tex`: models and elements from the scenario JSONs,
relations = all entries of `consistency_relations` including rule edges):

| Subject | Models | Elements | Relations | Sources (A / B) | Scoped elements | Rules |
|---|---|---|---|---|---|---|
| AADL (OSATE examples), 7 subjects, 19 scenarios | 50 | 457 | 1002 (110 equations, 44 rule edges) | 285 / 72 (A: 72 authored + 213 OSATE-derived) | 44 (34 end-to-end, 10 functional-budget) | 88 (44 valhi + 44 mag_arr) |

Source-instances (a source counted once per scoped element it reaches with a non-zero contribution, variant A):
267.

| number | value | depends on the flow order |
|---|---|---|
| rules | 88 = 68 end-to-end + 20 functional-budget | no |
| authored requirements behind them (distinct property associations × flow) | 21 = 16 end-to-end + 5 budgets | no |
| violated in A / in B | 73 / 38 | 3 of the 73 and 2 of the 38 (speed_regulation f0, `order_dependent`: the order is determined from the source, but these intervals change under another order; the A verdicts were also checked under the reversed order and did not change, section 5) |
| violated `mag_arr` in A / in B | 38 / 5 | 2 / 1 of them |
| cross-view violations in A / in B | 72 / 30 | 3 / 2 of them |
| oracle agreement | 35 of 35 comparable OSATE regression flows (osate2 d1aa7f7 recorded results), 68/68 end-to-end intervals in A against the engine | no |

No number depends on `order_assumed = 1` (there is none).

## 9. Third pass

### 9.1 Distinct counts for Table II (step 1)

Counting rules, found by reproducing the UncertainTree row of `results/tables/t1_subjects.tex` (52 / 146 / 82 /
44 / 58; caption: "Source counts are source-instances — one source counted once per scoped part it reaches") from
`subjects/uncertaintree/utree_*_mms.json` (`tools/aadl/counts.py: uncertaintree()`, exact match): models = entries
of `models`; elements = entries of `models[].elements`; relations = entries of `consistency_relations` (one per
input slot of an equation, plus rule edges); parts = entries of `provenance.scoped_parts` (rule element and its
bound element); sources = elements with an `uncertainty` band of any width and no equation, counted once per part
they reach (a bound part reaches through its rule edge). The generating script for t1 is not in the repository
(the caption names `utree_rq2_separability.csv`, which is not here either); the rules above are the ones that
reproduce all five numbers. UncertainTree sums over its 15 files; for AADL every item is counted **once across
roots and variants** (element = subject + symbol + variant-A value; model = subject + view; relation = its two
elements + operator + coefficient; rule = element + kind + bound). Source: `subjects/aadl/table2_counts.csv`.

| Subject | Models | Elements | Relations | Parts / sources (A) | Parts / sources (B) | Rules |
|---|---|---|---|---|---|---|
| AADL (OSATE examples) | 21 | 279 | 976 (102 equations' slots + 36 rule edges) | 55 / 395 | 55 / 178 | 72 (36 valhi + 36 mag_arr) |

Alongside: distinct sources 144 in A, 48 in B (authored ranges only); 36 distinct rule elements (+ 19 distinct
bound elements = 55 parts); 6 source sets (task items 1–6; item 2 is extracted as two subject folders,
latency_distributed and samplework, so 7 folders); 19 root scenarios (× 2 variants); 38 end-to-end flow
declarations, 97 distinct end-to-end flow elements (a declaration inherited by several roots gives one element
per root when its value differs); 21 authored requirements (16 end-to-end Latency associations × flow, 5
functional budgets); **72 rules after mapping** (88 rule instances before deduplication: the identical roots
latencytest.generic / distributed / nobus / unbound and the budgets shared by latency_cs software_generic /
software_distributed collapse). Summed per scenario instead (UncertainTree style, variant A only): 50 models,
457 elements, 1002 relations.

**Gap between elements (279) and relations (976).** A relation entry is one input slot of one equation, not one
quantity. Each end-to-end flow has its own equation with one slot per contributor (up to 16 per flow in
speed_regulation, 23 flows per root), and many flows reuse the same sources (shared sampling delays, bus
transmission, execution times), so slots far outnumber distinct elements. Equations of different roots are
distinct whenever their target values differ, even with the same inputs. The 36 rule edges add one entry per
valhi rule. There is no intermediate element per contributor, so nothing else closes the gap.

### 9.2 Expected value-bound results (step 2)

`subjects/aadl/expected_valhi.csv`, from `tools/aadl/valhi.py`. For each violated valhi(u): with every source
revisable (k_min = 0) and the centres fixed, the smallest reachable maximum is the nominal value C (centre sum plus
constants). C > u → **unrealizable** (the nominal design misses the bound; no tightening of uncertainty helps).
C ≤ u → realizable; least-total-tightening revision of the separable sum (largest contributions cut first), predicted
max D_e = u. Every realizable case carries an LP duality certificate (primal = dual, all 4 ok) and an exhaustive
LP-vertex check (all 4 agree).

| variant | violated valhi (rule instances / distinct) | unrealizable | realizable |
|---|---|---|---|
| A | 35 / 29 | 32 / 26 | 3 / 3 |
| B | 33 / 27 | 32 / 26 | 1 / 1 |

The realizable cases: A latency_cs `software_generic` etef0 and etef1 (C = 27.5 ≤ 30: fix the dispatch offset of
`p.tf` and `a.tc`, both sampling delays k = 0, predicted max 30.0), A and B speed_regulation `implementation2` f0
(C = 722.4 ≤ 900; A: `warning_alert` processing band k = 0 and bus1 fixed transmission k = 0.436; B: bus1 fixed
transmission k = 0.883; f0 is `order_dependent`). Every other violated valhi rule is unrealizable: the nominal
latency is above the bound (largely because OSATE's worst-case contributions such as default deadlines and
sampling are counted at their centre in C).

### 9.3 G0 pre-check, semantic fidelity (step 3)

`tools/aadl/g0_check.py <src>` → `subjects/aadl/g0_check.csv`. Checks, both variants: (G0.1) every source and every
rule is in `provenance.csv` and re-read from its `.aadl` line by a regular expression independent of the parser
(property name and value), rule bounds equal the JSON bound element and the task file, variant-B constants equal
`variant_b_value`; (G0.2) no rule element is among the transitive inputs of its own defining equation and no bound
element is an input (covers the budget rules `Lpath_*`); (G0.3) every element with provenance sits in the model
of the view recomputed from its first provenance line (package, or enclosing classifier category for single-file
subjects). Result:

| subject | result | checked (both variants) |
|---|---|---|
| latency_cs | PASS | 92 source/rule elements, 64 rules, 32 rule elements acyclic, 126 view placements |
| latency_distributed | PASS | 44, 20, 10, 56 |
| samplework | PASS | 18, 4, 2, 24 |
| stabilator | PASS | 14, 8, 4, 18 (2 missing-value elements without provenance, not view-checked) |
| speed_regulation | PASS | 316, 12, 6, 454 |
| patterns | PASS | 56, 20, 10, 68 (6 missing-value elements not view-checked) |
| esweek_ex3 | PASS | 118, 48, 24, 160 |
| display_system | no scenario (excluded) | – |

**Alternative declarations (for the paper): n = 15 elements** (distinct across roots) whose quantity is given by
more than one property in the AADL model, after follow-up step 1:

| kind | elements |
|---|---|
| flow-spec Latency next to Compute_Execution_Time | 6 (latency_distributed `s.task1`, `r.task1`; samplework taskA–D) |
| Deadline (used for the maximum) next to Compute_Execution_Time.max | 3 (latency_distributed `s.task1`, `r.task1`; speed_regulation `warning_alert`) |
| bus Latency next to Transmission_Time | 7 (latency_distributed `b`; speed_regulation `can`, `bus1`, `bus2`; patterns `eth` ×2 files, `eth0`) |
| budget on an expanded flow spec of a non-functional component | 1 (stabilator `StabilatorController.fp`) |

`s.task1` and `r.task1` have two kinds each, so the kinds sum to 17 for 15 elements. In the emitted JSON each of
them has exactly one defining relation (OSATE's choice); the alternatives are listed, not encoded.

### 9.4 Consumers of the a11_audit label (step 4)

Search of the whole repository (`*.m, *.py, *.tex, *.sh, *.json, *.md`) for the literal `utree_cps4` and for readers of
the `scenario` column that `ra_write_csv` writes:

| file | what it does with the label | affected by the change? |
|---|---|---|
| `eval/rq1_audit/ut/a11_audit.m` | writes the label (now the input's `id`) | the change itself |
| `eval/rq1_audit/ut/a11_ut_thread.m:19` | writes its own hard-coded `'utree_cps4'` into `audit.csv` (a different producer, unchanged) | no |
| `eval/rq1_audit/ut/a11_audit_input.py:34` | sets the input `id` = `a11_utree_cps4` | no (source of the new label) |
| `results/rq1_audit/data/ut/audit_input.json`, `audit_four_input.json`, `audit_input_4rules.json` | recorded inputs with `id` `a11_utree_cps4` | no (records) |
| `results/rq1_audit/data/ut/audit*.csv` | recorded outputs with `scenario` = `utree_cps4` | no (records, not regenerated) |
| `tests/smoke/smoke_rq1.py` (via `tests/smoke/smoke_common.py: compare_rows`) | compares a rerun of `a11_audit` with `audit_four.csv` keyed by `rule_id` on 12 fields; `run` and `scenario` are not among them | no: the smoke test stays green |
| `figsrc/make_rq1_listing.py` | reads `audit.csv` / `audit_four.csv` keyed by `rule_id`; never reads `scenario` | no |
| `approach/audit/ra_confirm_csv.m`, `eval/rq1_audit/mutants/score_mutants.py`, `eval/rq1_audit/mutants/compare_impl.py` | read `scenario` from the corpus and mutant CSVs written by `ra_stage` / `ra_run_mutants`, not from `a11_audit` output | no |

Nothing parses the old label, so no consumer was changed and there is no consumer commit. The only visible effect:
a rerun of `a11_audit` on the UncertainTree input writes `a11_utree_cps4` where the record has `utree_cps4`.

### 9.5 Worked case, OSATE side (step 5)

`WORKED_CASE.md` now leads with variant B and has a two-column table: OSATE's latency report for etef0 as produced by
the OSATE-faithful engine (per-contributor min..max, end-to-end check: max 60.48 > 30 error, min 9.032 < 20 warning,
jitter 51.45 > 10 warning, no check of the functional budgets) next to what CAUSA would add (contributions with views,
budget rules, audit, certified least revision, unrealizability of valhi(30) with nominal 34.76, fixed-source
permissions), the CAUSA column marked "to be confirmed by MATLAB run". "Synchronise" is replaced by "fix the dispatch
offset (time-triggered phasing)" in WORKED_CASE.md, REPORT.md 8.3 and the `revision_meaning` text of
`provenance.csv`. Regenerating exposed that the order of the budget elements inside the JSON depended on Python's
hash seed; `extract.py` now sorts them (identical files for any `PYTHONHASHSEED`); all rows of expected.csv,
expected_revisions.csv, expected_valhi.csv, rules.json and the task files are unchanged as sets.
