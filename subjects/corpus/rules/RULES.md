# Declared scoping rules

Two to three rules per domain, of the kind an engineer on that system would
plausibly declare. Each is a real threshold in the element's own physical unit
with a stated reason, not a number fitted to make the evaluation come out well.
Per domain there is at least one `source_specific` rule and at least one
`conjunction`.

The rules are declared **here** and mirrored exactly in
`experiments/declared_rules.m` (`rules_table`). If one changes the other must
change with it. Results are in `paper/icsa2027/eval/rq1_declared_rules.csv`.

Every rule is evaluated under **both** readings of `SCOPING_RULES.md`:

| reading | what it is | magnitude |
|---|---|---|
| **pass 1 — guard**, the **RETAINED** reading | precondition on a step | `rho_e = retained_extent` — the gate's own per-edge exact magnitude, MAX over incoming edges (`SEMANTICS.md` §7.3) |
| **pass 2 — invariant**, the **ARRIVING** reading | postcondition on a run | `r_e = delivered_extent` — the compound delivered image, quantity (A) (`SEMANTICS.md` §1) |

> **`arriving_extent` was renamed to `retained_extent`.** The old name inverted
> the paper's vocabulary: the function computes `rho_e`, the **RETAINED**
> magnitude, read from the element's live state *after* writeback. The
> **ARRIVING** magnitude is `r_e`, from `delivered_extent`, reconstructed from
> the trace *before* writeback. `arriving_extent` survives as a deprecated
> wrapper that warns and forwards. `paper/icsa2027/RESULTS.md` RQ1 is
> authoritative for which word means which quantity.

Graded violation `v_e = r_e - eps` (`> 0` means violated, and by how much);
`v_rho = rho_e - eps` is its guard analogue. For a `source_specific` rule the
reported `eps` is the tightest of its per-source thresholds.

---

## Findings

**1. The two readings disagree on 35 of 66 rule x corpus rows.** Not a corner
case — over half the declared rules get a different answer depending on whether
the rule is read as a guard on a step or as an invariant on the finished run.
Declaring a threshold without declaring the reading does not determine a verdict.

**2. `source_specific` is degenerate under the guard — 22 of 22 rows.** A
`source_specific` predicate binds a different threshold per source. Pass 2 can
honour that, because `delivered_extent` returns per-source contributions
`A_e(s)`. Pass 1 cannot: the guard magnitude is a property of an *edge*, not of
a root source several hops upstream, and it is source-insensitive by
construction (`SEMANTICS.md` §7.4 — `r_e` currently measures (B), not (A)). So
under the guard reading every named source is tested against the same `rho_e`,
and the per-source thresholds collapse to their minimum. Those rows carry
`degenerate_under_guard=1`. **A source-specific rule is only meaningful under
the invariant reading.**

**3. 12 rows ADMIT while the aggregate delivered extent exceeds the same
threshold — and all 12 are `source_specific` rules.** Every one of the twelve is
a `-3` rule; no `norm_threshold` or `conjunction` rule shows the effect. This is
the unsummed-accumulation case of `SCOPING_RULES.md` §2, and it is not scattered
across the rule language — it is a property of per-source rules specifically.
The clearest instance is `R-MED-3` on v2: each source's individual contribution
to `C_max` is within 20, so the rule is satisfied source by source, while
`r_e = 72.48`. `R-HVAC-3` on v1 is starker still — admitted at per-source
thresholds of 1.0 and 2.0 with `r_e = 501.41`.

A per-source rule is **not** equivalent to a rule on the total. An engineer who
declares one while meaning the other gets a pass they did not intend, and the
gap can be two orders of magnitude. Flagged as `admits_but_aggregate_violates`.

**4. 4 rows have no defined `r_e`**: `automotive/R-AUTO-3` on `K_min`, and all
three `brake_caliper` rules on `c_max` — all four on v1 only. The verdict
recorded there is `block`, which is `evaluate_rule`'s conservative-empty
convention (an absent magnitude blocks) and **not** a measurement. Flagged as
`r_e_undefined=1`; those rows should not be counted as evidence either way.

**5. 11 source-specific rules; 10 of them are malformed (v2.1 evaluation).**
Each domain has one `-3` rule that names sources. OD2 (`eval_fix/od2/PREREG.md`
§1.3, copy in `docs/prereg/eval_fix/od2/PREREG.md`) requires every named entry
to be a root source, i.e. the target of no physical relation
(`approach/src/scoping/root_sources.m`). In 10 of the 11 rules at least one
named element is an intermediate element, so the rule is malformed and its
verdict is undefined in both readings (`results/rq1_audit/data/corpus_rules/logs/rules.log`,
lines 53, 55, 71; per entry: `rq1_declared_rules_rules_v21_malformed_entries.csv`).
No entry is a typo, a renamed element or a missing element. Findings 2 to 4 and
the per-rule tables below predate this classification.

| rule | named elements | intermediate entries |
|---|---|---|
| `R-AUTO-3` | P_motor, T_batt | T_batt |
| `R-RAIL-3` | delta_cant, f_contam | delta_cant |
| `R-MED-3` | P_sys, P_dia | both |
| `R-SAT-3` | P_solar, theta_err | both |
| `R-HVAC-3` | C_CO2, T_room | both |
| `R-ROB-3` | tau_1, err_y | both |
| `R-WIND-3` | v_hub, M_blade | M_blade |
| `R-GRID-3` | P_bess, V_bus | both |
| `R-IOT-3` | SNR_m13_m11, SNR_m3_gw | both |
| `R-BRAKE-3` | d_disc (hot) | d_disc (its root is d_disc_cold) |
| `R-WATER-3` | FIT101, XMEAS21 | none: well-formed |

`R-WATER-3` is the only well-formed one. FIT101 has no path to `T_max`, so its
contribution is a defined 0.

---

## The rules

### Automotive — EV powertrain

**`R-AUTO-1`** on `T_motor_max` — `norm_threshold(20 K)`

> Motor winding temperature may not be uncertain by more than 20 K, the margin between the insulation class limit and the thermal derating point.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 8 | 8 | admit | admit | agree | -12 |
| v2 | 0 | 25.9566 | admit | block | **disagree** | 5.956599998 |

**`R-AUTO-2`** on `P_min` — `conjunction(norm_threshold(6 kW), negation(uncertainty_free))`

> Minimum available power may carry up to 6 kW of uncertainty, and a declared-zero figure is rejected as an unmodelled placeholder rather than a genuine bound.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 6 | 5.239999996 | admit | admit | agree | -0.760000004 |
| v2 | 6 | 5.826696 | admit | admit | agree | -0.1733040004 |

**`R-AUTO-3`** on `K_min` — `source_specific(P_motor<=1.5, T_batt<=3)`

> Torque-constant uncertainty from the motor itself is held tighter than from battery temperature, because the former is a supplier tolerance and the latter an operating condition.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 3 | NaN | block | admit | **disagree** | NaN *(r_e undefined)* |
| v2 | 3 | 1.875 | block | admit | **disagree** | 0.3750000001 *(aggregate violates)* |


### Railway — ETCS braking

**`R-RAIL-1`** on `d_brake_max` — `norm_threshold(200 m)`

> Braking distance uncertainty must stay within 200 m, the ETCS supervised-location margin.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 165 | 2262.140104 | admit | block | **disagree** | 2062.140104 |
| v2 | 165 | 1476.419767 | admit | block | **disagree** | 1276.419767 |

**`R-RAIL-2`** on `cant_max` — `conjunction(norm_threshold(20 mm), negation(uncertainty_free))`

> Cant deficiency may vary by 20 mm, the UIC track-tolerance band, and must be positively modelled rather than declared exact.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 8 | 8 | admit | admit | agree | -12 |
| v2 | 8 | 205.9708645 | admit | block | **disagree** | 185.9708645 |

**`R-RAIL-3`** on `d_brake_max` — `source_specific(delta_cant<=50, f_contam<=150)`

> Railhead contamination is allowed a wider band than cant error, because it is an environmental input rather than a maintained track geometry.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 165 | 2262.140104 | block | admit | **disagree** | 2212.140104 *(aggregate violates)* |
| v2 | 165 | 1476.419767 | block | block | agree | 1426.419767 |


### Medical — ICU haemodynamics

**`R-MED-1`** on `P_max` — `norm_threshold(15 mmHg)`

> Arterial pressure uncertainty must stay within 15 mmHg, the threshold at which a reading changes clinical management.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 15 | 15 | admit | admit | agree | 0 |
| v2 | 15 | 91.73353489 | admit | block | **disagree** | 76.73353489 |

**`R-MED-2`** on `CO_min` — `conjunction(norm_threshold(1.0 L/min), negation(uncertainty_free))`

> Cardiac output may carry 1 L/min of uncertainty and must be explicitly modelled, since a zero-uncertainty cardiac output is never a real measurement.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.8 | 1.067779678 | admit | block | **disagree** | 0.06777967839 |
| v2 | 0.8 | 3.0129 | admit | block | **disagree** | 2.0129 |

**`R-MED-3`** on `C_max` — `source_specific(P_sys<=20, P_dia<=20)`

> Compliance uncertainty is bounded equally from both pressure sources, since they enter through the same pulse-pressure difference.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 20 | 14.99999999 | admit | admit | agree | -5.000000006 |
| v2 | 20 | 72.47700728 | admit | admit | agree | 52.47700728 *(aggregate violates)* |


### Satellite — CubeSat power/ADCS

**`R-SAT-1`** on `SOC_min` — `norm_threshold(8 %)`

> State-of-charge uncertainty must stay within 8 percentage points, the depth-of-discharge reserve held for eclipse.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 8 | 5.93099999 | admit | admit | agree | -2.06900001 |
| v2 | 8 | 7.208775189 | admit | admit | agree | -0.7912248108 |

**`R-SAT-2`** on `mem_max` — `conjunction(norm_threshold(64 MB), negation(uncertainty_free))`

> Memory-margin uncertainty is capped at one 64 MB page and must be positively declared, because an exact figure hides the downlink backlog.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 64 | 64 | admit | admit | agree | 0 |
| v2 | 64 | 249.0688228 | admit | block | **disagree** | 185.0688228 |

**`R-SAT-3`** on `f_min` — `source_specific(P_solar<=5, theta_err<=2)`

> Pointing error is held tighter than solar input because it is actively controlled by the ADCS, while insolation is not.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 5 | 5 | block | admit | **disagree** | 3 *(aggregate violates)* |
| v2 | 5 | 7.888930374 | block | admit | **disagree** | 5.888930374 *(aggregate violates)* |


### Building HVAC — office thermal balance

**`R-HVAC-1`** on `T_max` — `norm_threshold(2.0 K)`

> Zone temperature uncertainty must stay within the 2 K comfort band of EN 16798.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 1.5 | 501.4100001 | admit | block | **disagree** | 499.4100001 |
| v2 | 0 | 15.32917106 | admit | block | **disagree** | 13.32917106 |

**`R-HVAC-2`** on `U_max` — `conjunction(norm_threshold(0.05 W/m2K), negation(uncertainty_free))`

> Envelope U-value may vary by 0.05 W/m2K, the certification tolerance, and must be modelled rather than taken from the datasheet as exact.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.03 | 0.03 | admit | admit | agree | -0.02 |
| v2 | 0.03 | 0.1978572852 | admit | block | **disagree** | 0.1478572852 |

**`R-HVAC-3`** on `T_max` — `source_specific(C_CO2<=1.0, T_room<=2.0)`

> CO2-driven demand ventilation is held tighter than the room sensor because it sets the airflow, which then drives the temperature.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 1.5 | 501.4100001 | block | admit | **disagree** | 500.4100001 *(aggregate violates)* |
| v2 | 0 | 15.32917106 | admit | admit | agree | 14.32917106 *(aggregate violates)* |


### Robotics — welding cell

**`R-ROB-1`** on `tol_r` — `norm_threshold(0.5 mm)`

> Tool-centre-point radial tolerance must stay within 0.5 mm, the seam-tracking capture window.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.15 | 0.18836 | admit | admit | agree | -0.31164 |
| v2 | 0.2 | 24.06057939 | admit | block | **disagree** | 23.56057939 |

**`R-ROB-2`** on `m_max` — `conjunction(norm_threshold(0.3 kg), negation(uncertainty_free))`

> Payload mass uncertainty is capped at 0.3 kg and must be positively declared, because the gripper and fixture masses are never known exactly.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.2 | 0.2 | admit | admit | agree | -0.1 |
| v2 | 0.2 | 0.6 | admit | block | **disagree** | 0.3 |

**`R-ROB-3`** on `tol_r` — `source_specific(tau_1<=0.2, err_y<=0.5)`

> Joint-1 torque is held tighter than lateral error because it is upstream of every other axis and its error is amplified along the arm.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.15 | 0.18836 | admit | admit | agree | -0.01164000002 |
| v2 | 0.2 | 24.06057939 | admit | admit | agree | 23.86057939 *(aggregate violates)* |


### Wind turbine — fatigue

**`R-WIND-1`** on `P_elec_min` — `norm_threshold(2000 W)`

> Electrical power uncertainty must stay within 2 kW, the grid-code dispatch tolerance for a unit of this rating.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 1500 | 7001.530293 | admit | block | **disagree** | 5001.530293 |
| v2 | 1500 | 9334.727556 | admit | block | **disagree** | 7334.727556 |

**`R-WIND-2`** on `u_max` — `conjunction(norm_threshold(0.25 m), negation(uncertainty_free))`

> Tip deflection may vary by 0.25 m, half the certified tower clearance, and must be modelled because blade stiffness degrades over life.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.15 | 0 | admit | block | **disagree** | -0.25 |
| v2 | 0.15 | 0.5060891087 | admit | block | **disagree** | 0.2560891087 |

**`R-WIND-3`** on `N_min` — `source_specific(v_hub<=10, M_blade<=5)`

> Blade root moment is held tighter than hub wind speed because fatigue cycle count scales with the moment, not with the wind directly.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 2000000 | 15665722.39 | block | block | agree | 15665717.39 |
| v2 | 0.2384185791 | 18.9731117 | admit | admit | agree | 13.9731117 *(aggregate violates)* |


### Smart grid — frequency response

**`R-GRID-1`** on `f_min` — `norm_threshold(0.2 Hz)`

> Frequency nadir uncertainty must stay within 0.2 Hz, the under-frequency load-shedding threshold.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.15 | 0.03200000265 | admit | admit | agree | -0.1679999974 |
| v2 | 0.15 | 0.4017248271 | admit | block | **disagree** | 0.2017248271 |

**`R-GRID-2`** on `S_max` — `conjunction(norm_threshold(10 MVA), negation(uncertainty_free))`

> Apparent-power headroom may carry 10 MVA and must be positively declared, because a transformer rating quoted exactly ignores ambient derating.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 8 | 355.8350002 | admit | block | **disagree** | 345.8350002 |
| v2 | 0 | 8.138199999 | block | admit | **disagree** | -1.861800001 |

**`R-GRID-3`** on `P_min` — `source_specific(P_bess<=2, V_bus<=5)`

> Storage dispatch is held tighter than bus voltage because it is directly commanded, whereas the voltage is an outcome of the power flow.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 2 | 0 | admit | admit | agree | -2 |
| v2 | 0 | 5.464829352 | admit | admit | agree | 3.464829352 *(aggregate violates)* |


### Water process — dosing and thermal

**`R-WATER-1`** on `pH_max` — `norm_threshold(0.3 pH)`

> pH uncertainty must stay within 0.3 units, the regulatory reporting tolerance for treated water.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.3 | 0.3 | admit | admit | agree | 0 |
| v2 | 0.3 | 0.5560000001 | admit | block | **disagree** | 0.2560000001 |

**`R-WATER-2`** on `Cl_max` — `conjunction(norm_threshold(0.5 mg/L), negation(uncertainty_free))`

> Residual chlorine may vary by 0.5 mg/L and must be positively modelled, because the residual decays between dosing and the sample point.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.3 | 0.3042857141 | admit | admit | agree | -0.1957142859 |
| v2 | 0.3 | 0.96 | admit | block | **disagree** | 0.46 |

**`R-WATER-3`** on `T_max` — `source_specific(FIT101<=5, XMEAS21<=10)`

> Inlet flow is held tighter than the coolant valve position because it is the manipulated variable and the valve merely follows it.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 2.5 | 0.2400000085 | admit | admit | agree | -4.759999992 |
| v2 | 4 | 26.66 | admit | admit | agree | 21.66 *(aggregate violates)* |


### DeltaIoT — smart campus network

**`R-IOT-1`** on `SNR_m4_gw` — `norm_threshold(0.3 dB)`

> Gateway SNR uncertainty must stay within 0.3 dB to keep the packet-loss model inside its calibrated range.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.5964912281 | 0.01091793171 | block | admit | **disagree** | -0.2890820683 |
| v2 | 0.5964912281 | 0.01091793171 | block | admit | **disagree** | -0.2890820683 |

**`R-IOT-2`** on `SNR_m4_gw` — `conjunction(norm_threshold(1.0 dB), negation(uncertainty_free))`

> A 1 dB band is tolerated at the gateway, but a zero-uncertainty link budget is rejected because interference is never absent.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.5964912281 | 0.01091793171 | admit | admit | agree | -0.9890820683 |
| v2 | 0.5964912281 | 0.01091793171 | admit | admit | agree | -0.9890820683 |

**`R-IOT-3`** on `SNR_m4_gw` — `source_specific(SNR_m13_m11<=0.2, SNR_m3_gw<=0.5)`

> The multi-hop relay is held tighter than the direct link because its error compounds over every hop before reaching the gateway.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0.5964912281 | 0.01091793171 | block | admit | **disagree** | -0.1890820683 |
| v2 | 0.5964912281 | 0.01091793171 | block | admit | **disagree** | -0.1890820683 |


### Brake caliper — clearance

**`R-BRAKE-1`** on `c_max` — `norm_threshold(2.0 mm)`

> Caliper clearance uncertainty must stay within 2 mm, the pad-retraction gap that keeps the pad off the disc when released.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0 | NaN | admit | block | **disagree** | NaN *(r_e undefined)* |
| v2 | 0 | 3.017201661 | admit | block | **disagree** | 1.017201661 |

**`R-BRAKE-2`** on `c_max` — `conjunction(norm_threshold(4.0 mm), negation(uncertainty_free))`

> A 4 mm band is the absolute assembly limit, and a declared-zero clearance is rejected because it would mean the stack-up was never analysed.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0 | NaN | block | block | agree | NaN *(r_e undefined)* |
| v2 | 0 | 3.017201661 | block | admit | **disagree** | -0.9827983385 |

**`R-BRAKE-3`** on `c_max` — `source_specific(d_disc<=1.5)`

> Hot disc thickness is the dominant contributor to clearance and is held to the supplier drawing tolerance of 1.5 mm.

| corpus | `rho_e` | `r_e` | guard | invariant | | `v_e` |
|---|---|---|---|---|---|---|
| v1 | 0 | NaN | admit | admit | agree | NaN *(r_e undefined)* |
| v2 | 0 | 3.017201661 | admit | admit | agree | 1.517201661 *(aggregate violates)* |


---

Generated alongside `rq1_declared_rules.csv` by `experiments/declared_rules.m`.
The thresholds are fixed in that file's `rules_table` and are applied unchanged
to both corpora, which is why several rules flip verdict between v1 and v2.
