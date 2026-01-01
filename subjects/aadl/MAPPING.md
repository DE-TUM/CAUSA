# AADL → CAUSA mapping (fixed before any extraction or verdict)

Committed before `tools/aadl/` extracts anything and before any rule is evaluated. Later changes are
listed in section 9 with their reason; none may be motivated by a verdict.

Pins: `osate/examples` at `8db5647c7d9d7a55edbb23b1d3d792c6f5315733` (the subjects),
`osate/osate2` at `d1aa7f7fbca3cb41d92c40d788101ca3dcf0a100` (the semantics). Files of osate2 read:

| file (osate2) | what was taken from it |
|---|---|
| `analyses/org.osate.analysis.flows/src/org/osate/analysis/flows/FlowLatencyAnalysisSwitch.java` | per-element contributors: processing, sampling, queuing, connection, bus/virtual-bus transmission, bus queuing, partitions; method selection |
| `analyses/org.osate.analysis.flows/src/org/osate/analysis/flows/model/LatencyReportEntry.java` | how contributors are totalled (`getActualLatency`), sampling/delayed/partition cases, the requirement checks in `genResult` |
| `analyses/org.osate.analysis.flows/src/org/osate/analysis/flows/model/LatencyContributor.java` | totals of a contributor and its sub-contributors (`getTotalMinimum/Maximum`), the "specified" totals |
| `analyses/org.osate.analysis.flows/src/org/osate/analysis/flows/model/LatencyReport.java` | default parameters: asynchronous system, major-frame delay, worst-case deadline, best-case empty queue (all `true`), queuing latency enabled |
| `analyses/org.osate.analysis.flows.ui/src/org/osate/analysis/flows/ui/preferences/Initializer.java` | the same defaults for the UI |
| `analyses/org.osate.analysis.flows/src/org/osate/analysis/flows/internal/utils/FlowLatencyUtil.java` | `roundUp`, `roundUpDiff`, partition helpers, `getConnectionData` |
| `core/org.osate.aadl2.contrib/src/org/osate/aadl2/contrib/util/AadlContribUtils.java` | `getDataSize` (Data_Size, else Source_Data_Size, else sum over data subcomponents) |
| `core/org.osate.aadl2.instantiation/src/org/osate/aadl2/instantiation/internal/EndToEndFlowSession.java` | end-to-end flow expansion: a subcomponent flow spec with a flow implementation is replaced by that implementation, down to the leaves (a thread flow implementation with segments is atomic) |
| `core/org.osate.aadl2.contrib/resources/properties/Predeclared_Property_Sets/Timing_Properties.aadl`, `Communication_Properties.aadl` | `Deadline: inherit Time => Period`, `Period: inherit Time`, `Latency`, `Transmission_Time` record |
| `core/org.osate.contribution.sei/resources/packages/Base_Types.aadl` | Data_Size of the base types |

The parameters used are OSATE's defaults: asynchronous system (AS), major-frame delay (MF), worst-case
deadline (DL), best-case empty queue (EQ), queuing latency not disabled. These are the values the
OSATE regression results in `analyses/org.osate.analysis.flows.tests/models/**/results/testFlowLatency/` were
produced with (`message="AS-MF-DL-EQ-EQL"`).

## 1. Subjects and scenarios

- A **subject** is one AADL source set from the list in the task (a folder or file).
- A **scenario** (one entry of the subject's `*_mms.json`) is one root `system implementation` that OSATE can
  instantiate and that declares or inherits at least one end-to-end flow (ETEF), including ETEFs declared in
  nested component implementations. Every such root in the files is a scenario unless excluded by section 7.
- Modes: an ETEF that is active in every system operation mode gives the same OSATE result per mode; it is
  analysed once. An ETEF with mode-dependent elements is excluded (section 7).

## 2. Views (models)

One CAUSA model per AADL **package**, if the package holds one concern. If a package (file) mixes concerns,
one model per concern, decided by the category of the **classifier or implementation in which the value is
authored**:

| view | AADL declarations | ISO/IEC/IEEE 42010 reading |
|---|---|---|
| functional | `abstract` types and implementations | functional viewpoint: the functions, their flows and their latency budgets, independent of realisation |
| software | `thread`, `thread group`, `process`, `subprogram`, `data` | software (application) viewpoint: tasks, dispatch, execution-time and period properties; stakeholder: software engineer |
| platform | `processor`, `virtual processor`, `bus`, `virtual bus`, `memory`, `device` (AADL execution-platform categories) | execution-platform viewpoint: hardware, protocols, transmission characteristics; stakeholder: platform engineer |
| integration | `system` types and implementations (subcomponent declarations, connections, contained property associations, bindings, end-to-end flows and their requirements) | deployment/integration viewpoint: allocation of software to platform and the end-to-end requirements; stakeholder: system integrator |

A view is a 42010 view because it is governed by one viewpoint (the concern and model kind above) and is
authored separately (its own package/file in the multi-package subjects). For a multi-package subject
the package is the view: `latency_cs::functional` = functional, `latency_cs::impl` = software,
`latency_cs::platform` = platform, `latency_cs::integration` = integration. Mixed single-file packages are
split by the table, and the split is recorded per subject in the report (a judgement call).

**Where an element lives.** An element is placed in the view in which the property association that gives it
its value is written. A contained property association (`... applies to x.y`) belongs to the view of the
implementation that contains it, not to the view of `x.y`. An element derived by OSATE semantics from an
authored point value (sampling, queuing, default deadline) lives where that point value is written. The
end-to-end latency element and its requirement live in the view of the implementation that declares the ETEF
(for an inherited ETEF: where it is declared, i.e. the `extends` ancestor).

## 3. Elements and sources

All times are converted to **ms** (OSATE scales to ms): ps 1e-9, ns 1e-6, us 1e-3, ms 1, sec 1e3, min 6e4
(unit names are case-insensitive, as in AADL; `AADL_Project::Time_Units`). Data sizes in bytes: bits/8, Bytes,
KByte = 1000 Bytes, MByte = 1e6 Bytes, KiByte = 1024 Bytes, MiByte = 1024² Bytes (`AADL_Project::Size_Units`).

**One element per (property association, the named element OSATE reads it from).** Examples: a thread's
`Compute_Execution_Time` evaluated on thread instance `s1.ts` gives one element; the same classifier
property on `s2.ts` gives another (same provenance line). A bus `Transmission_Time` evaluated on bus
instance `s_p_bus` gives one element shared by every connection bound to that bus. A
`Required_Virtual_Bus_Class` protocol's `Latency` is read by OSATE from the **classifier**, so it is one element
shared by all connections that require it.

**Source.** Every ranged value `min .. max` with `min < max` that OSATE adds to the actual latency total
becomes a source with centre (min+max)/2 and half-width (max−min)/2: flow-spec `Latency` (when OSATE uses it),
`Compute_Execution_Time`, `Sei::Response_Time`, bus/virtual-bus `Transmission_Time.Fixed` and
`Transmission_Time.PerByte` (two sources), bus/virtual-bus `Latency` (when used), connection `Latency` (when
used).

**Constant.** A point value `x .. x` (or a single time) that OSATE adds is a constant (`fixed_value`), never a
source.

**Semantics-derived source.** An interval that OSATE constructs from point values is a source flagged
`semantics_derived: true` with the point value(s) it is built from in its provenance. These are not authored
uncertainty; the report counts them separately:

- sampling delay of a periodic receiver, `[0, P]` (section 4b);
- queuing delay on an event (data) port, `[0, q·d]` (section 4d);
- bus queuing on an asynchronous bus, `[0, Σ others]` (section 4c);
- processing with an assigned `Deadline` under DL: `[CET_min, Deadline]` (mixed: lower end authored as CET,
  upper end the Deadline), and the default-deadline case `[0, Deadline = Period]` (section 4a).

**Endpoint-coupled sources.** The upper ends of bus queuing and port queuing are computed by OSATE from the
**maximum** of other ranged values (other connections' transmission times; the receiver's worst-case
processing). They are written as independent sources with the interval OSATE computes at the pinned values.
Consequence: in CAUSA, revising the source they are read from does not move them. Each such source names the
sources its upper end was read from (`coupled_to`).

**Not a source.** A property that OSATE reads but does not add to the actual total (the "expected"/specified
values, Latency of a connection that has bound protocol/bus sub-contributors, bus Latency when a
Transmission_Time is present) is not an element of the latency equation. It is listed as a second
determination (section 5) when it gives a value for the same quantity.

## 4. Relations: the end-to-end latency (OSATE flow latency semantics)

For each ETEF, OSATE walks the flow elements (leaf flow specifications and connection instances, after
expanding flow implementations) and adds contributors; the actual total is
`min = Σ contributor minima`, `max = Σ contributor maxima` (`LatencyReportEntry.getActualLatency`). Every
contributor kept by this mapping is a constant or a non-negative multiple of one element, so the total is the
affine sum

    L_etef = Σ_i c_i · x_i + k,   c_i ≥ 0,

and interval arithmetic over it reproduces OSATE's [min, max] exactly (up to OSATE's rounding of the totals to
1e-3 ms, section 6). The relation is written as one equation per ETEF (operator `affine`, one slot per element,
`affine_coeff = c_i`, the constant `k` on the first slot), no intermediate elements.

Per flow element, in path order:

### 4a. Component (leaf flow spec or component) — processing contributor

For component category thread, device, abstract, subprogram the candidate values are `Sei::Response_Time`
(RT), `Compute_Execution_Time` (CET), `Deadline` (assigned or the default `=> Period`) and the flow-spec
`Latency` (FSL, read for bus, virtual bus, device, processor, virtual processor, system, memory, abstract and
for every flow spec). OSATE selects (FlowLatencyAnalysisSwitch, "Selection of the worst/best case value"):

- **worst** = RT.max if set; else CET.max if set and (DL off or Deadline not assigned); else, if Deadline is
  assigned and DL on, Deadline; else FSL.max if set; else Deadline (= Period by default) if non-zero; else 0.
- **best** = RT.min if set; else CET.min if set; else FSL.min if set; else 0.

**Designated defining relation (decision a).** The processing latency of an element is defined by the
property OSATE selects, end by end, under the default parameters. When a thread has both a flow-spec `Latency`
and a `Compute_Execution_Time`, **CET is the designated defining relation**; the flow-spec Latency is a
**second determination** of the same quantity (OSATE reports it in a separate "specified" total and compares
that total with the requirement on its own). When a `Deadline` is assigned (DL default), the worst case is the
Deadline and the best case CET.min: one mixed, semantics-derived source `[CET.min, Deadline]` with both
properties in its provenance; CET.max is then a second determination of the upper end. Every element where
two or more of {RT, CET, assigned Deadline, FSL} are given, and every process/system/abstract flow spec with a
Latency that the instance expands through a flow implementation (the budget versus the realisation), is listed
in `second_determinations.csv` per subject. **Second determinations are not written as equations** into the
scenario: OSATE never imposes them jointly, and `compute.m` would intersect them (constraint rows), which is
not the OSATE semantics.

For a component that is not a thread/device/abstract/subprogram (process, system on the path as a leaf) RT and
CET are 0 and FSL decides.

### 4b. Sampling (decision b)

A component is periodic if its `Period` (inherited, `Period: inherit Time`) is non-zero and, for thread,
device, abstract, its dispatch protocol is not sporadic, timed or aperiodic. For a periodic component:

- first element of the ETEF: no latency (`FIRST_PERIODIC`);
- incoming data port or abstract feature (not immediate, not delayed): sampling delay. Sampling period
  `P = prevPeriod` if `period % prevPeriod == 0` (prevPeriod > 0), else `period`.
  Asynchronous case (default AS, and the previous connection is not on the same processor): **source
  `[0, P]`**, semantics-derived. This is what OSATE does: best case 0, worst case P
  (`LatencyReportEntry`: "Best case 0 ms worst case P ms (period) sampling delay").
  Synchronous case (previous connections bound to the same hardware, or SS, and an earlier sampling point
  exists): OSATE adds `roundUpDiff(cum, P)` to the maximum, which depends non-affinely on the cumulative
  latency since the last sampling point. **Enclosure**: source `[0, P]` (roundUpDiff ∈ [0, P]); the ETEF element
  is marked `enclosure: true` (our hi ≥ OSATE's max).
- incoming immediate connection: no sampling (0).
- incoming delayed connection: asynchronous: constant `P` (OSATE adds P to both min and max); synchronous:
  enclosure as above.
- incoming event/event data port: no sampling; queuing (4d).

### 4c. Connection instance (decision c: bindings)

- `Actual_Processor_Binding` adds **no** contributor. It decides only whether a connection is synchronous
  (source and destination bound to the same hardware → synchronous; different hardware without a common
  `Reference_Time` → unknown, treated as asynchronous under AS) and partitions (section 7).
- `Actual_Connection_Binding` to buses/virtual buses: for each bound bus (recursively for virtual buses) a
  transmission sub-contributor `Fixed + s · PerByte` where `s` is the data size in bytes of the connection's
  source feature classifier plus the protocols' Data_Size; if the bus has no Transmission_Time, its `Latency`.
  Written as elements `TTfixed[bus]` (coefficient 1) and `TTperbyte[bus]` (coefficient `s`).
- `Required_Virtual_Bus_Class` (when no virtual bus is bound): each required protocol classifier adds its
  transmission time or `Latency`, read from the classifier.
- A non-periodic bound bus: bus queuing sub-contributor `[0, Σ_{other connections on the bus} TT.max]`
  (`fillInQueuingTimes`), semantics-derived and endpoint-coupled. Only connections that lie on some ETEF
  of the instance have a TT computed; the others count 0 (as in OSATE). A periodic bus or protocol adds a
  sampling sub-contributor `[0, period]` (async).
- The connection's own `Latency` is used only when no sub-contributor exists.
- Partition I/O delay when leaving a partition: section 7.

### 4d. Port queuing

If the receiving feature has `Queue_Size` q (or is a data port of a sporadic/timed/aperiodic thread or device,
q = 1): delay `[0, q · d]` under EQ, with `d = period` for periodic/sporadic receivers, else `d =` the receiver's
worst-case processing value. Semantics-derived; endpoint-coupled when `d` is a worst-case processing value.

## 5. Rules (only from authored requirements)

The requirement is the `Latency` property of an ETEF (OSATE's "expected" latency), `lo .. hi`, in ms.

- `lo < hi` → `valhi(hi)` and the arriving bound `mag_arr((hi − lo)/2)`.
- `lo = hi` → `valhi(x)` only.

`valhi(hi)` is OSATE's error check "Maximum actual latency total exceeds expected maximum". `mag_arr((hi−lo)/2)`
is, as an inequality, OSATE's warning "Jitter of actual latency total exceeds expected end to end latency
jitter" (`max − min > hi − lo` ⇔ `r_e > (hi − lo)/2`). Together they are **necessary but not sufficient**
for window containment `D_e ⊆ [lo, hi]`: they do not imply `lo ≤ min D_e` (OSATE's warning "Minimum actual
latency total less than expected minimum", which has no CAUSA atom here and is reported in `expected.csv`
as information only). No rule is declared by us for AADL. An ETEF without a Latency property has no rule.

CAUSA encoding: `valhi(hi)` = a `fixed_value` bound element `<etef>_max` in the ETEF's view, a rule edge
`L_etef <= <etef>_max`, and a task `kind: limit_hi, limit: hi`; `mag_arr(e)` = a task `kind: mag, eps: e`
and an audit rule `(id, L_etef, "mag", e)`.

## 6. OSATE behaviour that is not affine, and what this mapping does with it

| behaviour | where | decision |
|---|---|---|
| rounding of the totals to 1e-3 ms (`finalizeReportEntry`) | every ETEF | ignored in the scenario (exact sums); comparisons with OSATE use a tolerance of 1e-3 ms |
| synchronous sampling round-up `roundUpDiff(cum, P)` | periodic receiver after a same-hardware connection | enclosure `[0, P]`, element marked |
| delayed connection, synchronous | as above | enclosure `[0, P]` |
| ARINC 653 partitions (major frame, schedule offsets, partition output delay MF/PE, `SEI::Is_Partition`) | partitioned roots | **excluded** (section 7): the offset arithmetic is a modular function of the cumulative latency and of the schedule; not extracted |
| protocol sampling inside an enclosing protocol (max of nested periods) | periodic virtual buses | enclosure `[0, max period]` if met |
| queuing upper ends that read other values' maxima | bus queuing, port queuing with `d` = worst case | independent sources, flagged endpoint-coupled (section 3) |
| immediate-sequence deadline check | last thread of an immediate chain | a consistency check, not part of the total; not modelled |
| one report per system operation mode | modal roots | analysed once if the ETEF is mode-independent; else excluded |
| the "specified" total (sum of flow-spec Latency) | every ETEF | a separate OSATE quantity; not modelled; its inputs are second determinations |

## 7. Exclusions (decided now)

- Roots whose ETEF crosses a partition (a virtual processor with ARINC653 schedule, `SEI::Is_Partition`) —
  e.g. `latency_cs::integration::integration.software_integrated{,1,2}`,
  `latency_distributed::latencytest.partitioned_{sei,local,distributed}`.
- Anything outside the parser subset (section 8) is reported as a parse gap, never guessed.
- A value that is missing (no property) contributes what OSATE contributes for a missing value (0 or the
  documented default); this is recorded per element as "missing → OSATE default".

## 8. Parser subset (tools/aadl)

Packages, `public`/`private`, `with`, `renames` (ignored), component types and implementations of every
category, `extends`, `refined to` (subcomponents, features), `features` (ports with direction, kind and
classifier; feature groups only as opaque), `subcomponents` (with classifier and inline property
associations), `connections` (port, feature, bus access; arrows `->`/`<->`; inline associations),
`flows` (source, sink, path specs; flow implementations; end-to-end flows; inline associations),
`properties` with `applies to` (dotted paths, lists), `modes` (names only), `annex` blocks skipped, comments.
Property values: numbers with units, ranges `a .. b`, records `[ f => v; ]`, lists `( … )`,
`reference (path)`, `classifier (Q::N)`, enumeration literals, booleans, strings. Units: ps, ns, us, ms, sec,
min, hr (time); bits, Bytes, KByte, MByte (size). Property sets are not parsed; the predeclared defaults used
are listed in section 3/4 (`Deadline => Period`, inheritance of `Period`, `Deadline`,
`Actual_Processor_Binding`).

## 9. Changes after the commit of this file

None of these changes was motivated by a verdict.

- Section 7 names `latencytest.partitioned_sei` as partitioned through `SEI::Is_Partition`. Reading
  `FlowLatencyUtil.getPartition` showed that osate2 d1aa7f7 takes partitions only from bound virtual processors,
  so OSATE analyses this root like `latencytest.generic`. It stays excluded as committed (it would add a duplicate
  of `generic`); the statement about OSATE in section 7 is wrong in that respect.
- Engine fixes found by `tools/aadl/osate_check.py` against OSATE's regression results, before any verdict:
  nested `Required_Virtual_Bus_Class` (computeTotalDataSize recursion), unique keys for parallel connections.
- Flow order: end-to-end flows are analysed in declaration order, ancestors first (the first extraction reversed
  the order within one classifier). It decides which flow gets the bus queuing (section 6, last-flow-wins).
- esweek_ex3: the exercise1/2 packages it imports are parsed; only exercise3 roots are scenarios.
- A connection whose end is a feature group now raises (feature groups were declared opaque in section 8 but the
  first engine silently treated such an end as "no port"). Only Display_System is affected; it is excluded.

### Follow-up changes (second pass)

- **Functional budgets as rules (semantics-driven; no verdict prompted it).** A flow-spec `Latency` that is
  authored on an abstract component or in a functional view, on a flow spec the instance replaces by its flow
  implementation, is no longer a second determination of that component's latency. It becomes an authored value
  rule on a new derived element `Lpath_<component>_<flow spec>` (the latency of the component along that flow):
  `valhi(max)`, plus `mag_arr((max − min)/2)` if min < max. The single defining relation of `Lpath_…` is the
  realisation: the sum of the OSATE contributors that lie inside the expansion (leaf processing, sampling and
  queuing of components inside it, and connection instances whose declarations all lie inside it). A connection
  instance that crosses the component boundary stays on the end-to-end level (judgement call). The end-to-end
  equation now takes `Lpath_…` as an input instead of those contributors; its interval is unchanged.
  Reason, from the osate2 source: OSATE never compares such a budget with its realisation. The flow element list
  of an end-to-end flow instance contains only the leaf flow specs
  (`core/org.osate.aadl2.instantiation/src/org/osate/aadl2/instantiation/internal/EndToEndFlowSession.java`,
  `processSubcomponentFlow`: a flow spec with a flow implementation is replaced by it); the latency report reads
  the flow-spec `Latency` only of those leaves as their "expected" value
  (`FlowLatencyAnalysisSwitch.mapComponentInstance`, `processingLatencyContributor.setExpectedMaximum`), sums them
  into the "specified" total (`LatencyContributor.getTotalMaximumSpecified`,
  `LatencyReportEntry.getMaximumSpecifiedLatency`) and compares only end-to-end totals with the end-to-end flow's
  `Latency` (`LatencyReportEntry.genResult`). No other osate2 analysis reads the `Latency` of a flow spec (a search
  of `analyses/` and `alisa/` for latency found none). So the budget is an authored requirement on the component
  that OSATE leaves unchecked; it is not a second value of the same quantity. Affected: latency_cs
  `s1/s2.sensor_source` (functional.aadl:11), `p.processing_path0/1` (functional.aadl:23), `a.actuating_sink`
  (functional.aadl:32) in the roots `software_generic` and `software_distributed` (in `integration.i` the abstract
  components are leaves and the budgets are their defining values, as before).
  Not affected, and still second determinations (no functional/abstract owner): stabilator
  `StabilatorController.fp` (a process type, AircraftStabilator.aadl:156), the thread-level flow-spec Latency next
  to CET, the Deadline next to CET.max, and bus Latency next to Transmission_Time (REPORT.md, section 5).
- **Variant B (authored ranges only).** Every scenario is also written as `<s>_mms_B.json` (scenario ids with the
  suffix `_b`): each semantics-derived source (sampling `[0, P]`, port and bus queuing, the mixed
  `[CET.min, Deadline]` and default-deadline `[0, Period]` processing bands, synchronous round-up enclosures) is
  replaced by a constant at the **centre of its interval** (e.g. a sampling delay `[0, 20]` ms becomes 10 ms).
  The centre is the nominal value CAUSA already uses (the zonotope centre), so D_e keeps its centre and only its
  width changes; the value is written in the element (`osate.flags.variant_B`) and in `provenance.csv`
  (`variant_b_value`). Authored ranges stay sources. Variant A is the mapping as before.
- **Flow analysis order verified** (follow-up step 5). `FlowLatencyAnalysisSwitch.invokeOnSOM(SystemInstance, …)`
  takes the flows from `EcoreUtil2.getAllContentsOfType(si, EndToEndFlowInstance.class)`, a pre-order traversal of
  the containment features in the order of `core/org.osate.aadl2/model/instance.ecore` (`ComponentInstance`:
  featureInstance, componentInstance, modeInstance, modeTransitionInstance, flowSpecification, endToEndFlow,
  connectionInstance). So the flows of subcomponents come before the component's own. Within one component,
  `CreateEndToEndFlowsSwitch` instantiates `ComponentImplementation.getAllEndToEndFlows()` (farthest ancestor first,
  declaration order; `ComponentImplementationImpl.getAllEndToEndFlows`) and `EndToEndFlowSession.commit` keeps
  creation order (`sorted(… candidate.sequence)`). The engine now follows this order (`Instance.all_etefs`); the
  previous order (own flows before nested ones) differed only for nested flows, and no subject has a nested flow
  sharing a bus with another flow, so no value changed. Values that depend on the order are flagged
  `order_dependent=1` in expected.csv; `order_assumed=0` everywhere because the order is determined.
