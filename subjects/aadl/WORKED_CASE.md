# Worked case: OSATE latency case study, distributed deployment

Subject `latency_cs`, root `latency_cs::integration::integration.software_distributed` (osate/examples@8db5647,
`latency-case-study/`). "Latency-distributed variant" is read as this root; the file `latency-distributed.aadl`
(subject `latency_distributed`) is a different case. Numbers: `expected.csv`, `expected_revisions.csv`,
`expected_valhi.csv`. **Variant B** (authored ranges only; OSATE-derived intervals fixed at their centre) comes first;
variant A (all sources) follows.

## Views, elements, requirements

| view (package) | elements |
|---|---|
| functional (`functional.aadl`) | end-to-end latencies `L_etef0`, `L_etef1`; realised latencies `Lpath_s1/s2_sensor_source`, `Lpath_p_processing_path0/1`, `Lpath_a_actuating_sink`; all requirements |
| software (`impl.aadl`) | execution times: `s1.ts`, `s2.ts` 1..2 ms (l.53), `p.tf` 2..3 (l.112), `a.tc` 1..3 (l.133), `a.td` 1..2 (l.144); sampling delays at `p.tf`, `a.tc` `[0, 20]` ms (periods l.52, l.111) |
| platform (`platform.aadl`) | bus transmission per bus: fixed 1..2 ms, 1..10 µs/Byte × 16 Byte (l.34); protocol latency 1..2 ms (l.40) |
| integration (`integration.aadl`) | queuing on `s_p_bus` `[0, 2.16]` ms from the connection bindings (l.43-44) |

| scoped element | authored requirement (functional view) | rules |
|---|---|---|
| `L_etef0`, `L_etef1` | `Latency => 20 ms .. 30 ms` (functional.aadl:56) | valhi(30), mag_arr(5) |
| `Lpath_p_processing_path0/1` | budget 3..4 ms (l.23) | valhi(4), mag_arr(0.5) |
| `Lpath_a_actuating_sink` | budget 5..7 ms (l.32) | valhi(7), mag_arr(1) |
| `Lpath_s1/s2_sensor_source` | budget 1..3 ms (l.11) | valhi(3), mag_arr(1) — satisfied in both variants |

## Variant B (authored ranges only)

| rule | D_e [ms] | verdict | contributions to r_e | least revision / value-bound result |
|---|---|---|---|---|
| etef0 mag_arr(5) | [30.11, 39.40], r_e 4.64 | satisfied | protocol 0.22 (platform), CET `a.tc` 0.22, CETs `s1.ts`, `p.tf`, `a.td` 0.11 each (software), bus fixed parts 0.11 each (platform) | – |
| etef0 valhi(30) | max 39.40 | violated | – | **unrealizable**: nominal 34.76 > 30 (no tightening helps; the nominal design misses the bound) |
| actuating_sink mag_arr(1) | [12, 15], r_e 1.5 | violated, cross-view (budget in functional, sources in software) | CET `a.tc` 0.67, CET `a.td` 0.33 | `a.tc` k = 0.5: tighten the execution-time budget of `thr_collect` from 1..3 to 1.5..2.5 ms (impl.aadl:133); r_e after = 1.0 |
| actuating_sink valhi(7) | max 15 | violated | – | unrealizable: nominal 13.5 > 7 |
| processing_path0 mag_arr(0.5) / valhi(4) | [12, 13], r_e 0.5 | satisfied / violated | CET `p.tf` 1.00 | valhi unrealizable: nominal 12.5 > 4 |

## Variant A (all sources)

| rule | D_e [ms] | verdict | contributions | least revision (Eq. 8) and meaning |
|---|---|---|---|---|
| etef0 mag_arr(5) | [9.03, 60.48], r_e 25.72 | violated, cross-view | sampling `a.tc` 0.39, sampling `p.tf` 0.39 (software), queuing `s_p_bus` 0.04 (integration), protocol 0.04 (platform), CET `a.tc` 0.04, rest ≤ 0.02 | sampling `a.tc` k=0, sampling `p.tf` k=0, queuing k=0.33: fix the dispatch offset (time-triggered phasing) of `p.tf` and `a.tc` relative to their senders, and cut contention on `s_p_bus` to a third |
| etef0 valhi(30) | max 60.48 | violated | – | unrealizable: nominal 34.76 > 30 |
| actuating_sink mag_arr(1) | [2, 25], r_e 11.5 | violated | sampling `a.tc` 0.87, CET `a.tc` 0.09, CET `a.td` 0.04 | sampling `a.tc` k=0 and CET `a.tc` k=0.5: fix the dispatch offset (time-triggered phasing) of `a.tc` and tighten `thr_collect` to 1.5..2.5 ms |
| processing_path0 mag_arr(0.5) | [2, 23], r_e 10.5 | violated | sampling `p.tf` 0.95 | sampling `p.tf` k=0 (single removal resolves): fix the dispatch offset (time-triggered phasing) of `p.tf` |

## What OSATE reports for etef0, and what CAUSA would add

OSATE side from the OSATE-faithful engine (`tools/aadl/latency.py`, defaults AS-MF-DL-EQ; per-contributor values as in
OSATE's latency report). CAUSA side: expected values from the Python oracle, **to be confirmed by the MATLAB run**.

| OSATE latency report (engine) | CAUSA would add (to be confirmed by MATLAB run) |
|---|---|
| contributors of etef0, min..max [ms]: `s1.ts` first periodic 0..0; processing `s1.ts` 1..2 (CET); connection `s1.ts → p.tf` 2.016..6.32 (protocol 1..2, bus fixed 1..2, per byte 0.016..0.16, bus queuing 0..2.16); sampling `p.tf` 0..20; processing `p.tf` 2..3; connection `p.tf → a.tc` 2.016..4.16; sampling `a.tc` 0..20; processing `a.tc` 1..3; connection `a.tc → a.td` (immediate) 0..0; processing `a.td` 1..2 | the same total as a set D_e = [9.032, 60.48] with each contributor tied to the view and the source line it comes from (cross-view: requirement in functional, sources in software, platform, integration) |
| end-to-end check: max 60.48 > 30 → error "Maximum actual latency total exceeds expected maximum"; min 9.032 < 20 → warning; jitter 51.45 > 10 → warning | the jitter warning as the arriving rule mag_arr(5) and the error as valhi(30); per-source contributions (shares above) |
| no check of the functional budgets (3..4, 5..7, 1..3 ms): OSATE does not compare a budget with its realisation | the budgets as rules on `Lpath_*`: violated in A and B for `a.actuating_sink`, with the responsible sources |
| no statement on what to change | rule audit of the declared rule set (RQ1); certified least revision (A etef0: two sampling delays to 0, bus queuing to 0.33; B actuating_sink: `thr_collect` CET k=0.5) |
| – | unrealizability: valhi(30) cannot be met by tightening any uncertainty (nominal 34.76 > 30), in both variants |
| – | fixed-source permissions: if dispatch is not up for change (sampling sources non-revisable), A etef0 mag_arr(5) becomes unrealizable (the two sampling delays alone give 20 > 5); in B, with `a.tc`'s CET fixed, `a.td`'s CET to k=0 (a fixed 1.5 ms) resolves actuating_sink mag_arr(1) |

## Alternative: `patterns/sense_actuate` (`core-examples/patterns/sense_actuate.aadl`)

| | B | A |
|---|---|---|
| f0 mag_arr(15) | r_e 20.01 violated; transmission fixed part 1.00 (platform) → k = 0.75: 10..30 ms → 12.5..27.5 ms | r_e 50.02 violated; transmission 0.40 (platform), bus queuing 0.30 + 0.30 (integration) |
| f0 valhi(50) | max 90.03; unrealizable (nominal 70.0 > 50) | max 120.04; unrealizable |
| views | integration (flow, requirement l.215, binding l.219), platform (bus l.65), software (processing without execution time: 0) | same |

Weaknesses: A-variant violations are dominated by OSATE-derived intervals; sense_actuate has no execution times;
both are SEI examples, not industrial models.
