# Hand-derived fixtures (written before the spec was generated)

Two small reconvergent elements of `icsa_reconvergence_scenarios_v0.2.2`, derived on paper from the package's bindings and intervals, with their expected values. The generator's output for these two rows must reproduce them; a mismatch is a bug in the generator, not a reason to change this file. `fixtures_hand_v021.py` recomputes the closed forms independently of the pipeline (plain arithmetic, no package loader) and `V021_REPORT.md` records the comparison.

## F1 — exact cancellation: `SignalGenerator`, element `r2.i.start`, root `Vps`

Bindings (all values producer-supplied, `value_source` compiler / inlined): `R2 = R1·Vps/VAmp`, `r2.i.start = Vps/R2`. Substituting: `r2.i.start = Vps·VAmp/(R1·Vps) = VAmp/R1`. `Vps` occurs on **two paths** (`Vps → r2.i.start` and `Vps → R2 → r2.i.start`) and cancels.

Roots reaching the element (overlay): `VAmp` 10 ∈ [9, 11] (hw 1, default), `R1` 1000 ∈ [950, 1050] (hw 50, **standard**), `Vps` 15 ∈ [13.5, 16.5] (hw 1.5, default).

* nominal = 10/1000 = **0.01 A** (package value 0.01).
* path coefficients of `Vps` at nominal: direct `1/R2 = 1/1500 = +6.6667e-4`; via `R2`: `(−Vps/R2²)·(R1/VAmp) = −15·100/1500² = −6.6667e-4`. Net **0**, Σ|paths| = 1.33333e-3. Class **exact cancellation**.
* first-order contributions: `VAmp` 1/1000·1 = 1.0e-3; `R1` 10/1000²·50 = 5.0e-4; `Vps` **0**; first-order half-width **1.5e-3**. Independent-occurrence value for `Vps`: 1.33333e-3·1.5 = **2.0e-3**.
* exact range (monotone: increasing in VAmp, decreasing in R1): lower 9/1050 = 0.008571429, upper 11/950 = 0.011578947; deviations 1.428571e-3 / 1.578947e-3; **exact half-width 1.578947e-3**. The first-order value under-covers it by 7.9e-5 (5.0 %).

## F2 — same sign, with a valid zero: `Vehicle`, element `gain.k`, root `m`

Bindings: `gain.k = (fDrag + fRoll + fGrav)·R`, `fRoll = Cr·m·g_n·cos(alpha)`, `fGrav = m·g_n·sin(alpha)`, `fDrag = Cd·A·rho·(vNom − vWind)²/2`, `alpha = atan(inclination)`; fixed: `Cd` 0.5, `Cr` 0.01, `vWind` 0, `inclination` 0 (so `alpha` = 0; package value 0.0); `g_n` = 9.80665 is a `Modelica.Constants` value, not a package node (a consumer constant). `fRoll`, `fGrav`, `gain.k` carry **no** package value: the values below are consumer-evaluated.

`m` reaches `gain.k` on **two paths**: via `fRoll` (coefficient `R·Cr·g_n·cos(0) = 0.25·0.01·9.80665 = +0.0245166`) and via `fGrav` (`R·g_n·sin(0) = 0`, a **valid zero**, not an unavailable value). Both ≥ 0: class **same-sign**, net = Σ|paths| = 0.0245166.

Roots: `A` 1 [0.9, 1.1], `R` 0.25 [0.225, 0.275], `m` 100 [90, 110], `rho` 1.18 [1.062, 1.298], `vNom` 25/3.5 = 7.142857 [6.428571, 7.857143]; all default tier.

* nominal = 0.25·(0.5·1·1.18·7.142857²/2 + 0.01·100·9.80665) = 0.25·(15.05102 + 9.80665) = **6.214418**.
* first-order contributions (|∂|·hw): `A` 3.7628·0.1 = 0.37628; `R` 24.8577·0.025 = 0.62144; `m` 0.0245166·10 = 0.24517 (independent-occurrence value equals it: no cancellation); `rho` 3.1888·0.118 = 0.37628; `vNom` 1.0536·0.714286 = 0.75255; half-width **2.37172**.
* exact range (increasing in every root): upper 0.275·(0.5·1.1·1.298·7.857143²/2 + 0.01·110·9.80665) = 0.275·(22.0361 + 10.7873) = **9.02647**; lower 0.225·(0.5·0.9·1.062·6.428571²/2 + 0.01·90·9.80665) = 0.225·(9.87531 + 8.82599) = **4.20772**; deviations 2.81205 / 2.00670; **exact half-width 2.81205**. First order under-covers it by 0.4403 (15.7 %). (Two digits of the first draft of this line were wrong by hand arithmetic and were corrected from `fixtures_hand_v021.py`, which uses no package data; the pipeline had not been run.)

## Also checked (not as fixtures)
`IMS_Start` (Machines) `turnsRatio` is 1 for every `Rs` in its interval (`VsNominal/100`): exact cancellation with exact half-width 0 and independent-occurrence half-width 1.99980e-5; its values are consumer-evaluated (the package leaves `Lm`, `VrLockedRotor`, `turnsRatio` unvalued in that system). The transformer `Z1ph` (V1 on two same-sign paths, `Z1ph = 1.5·v_sc·V1ph²/SNominal`) would be a second same-sign fixture but depends on the inferred `VectorGroup`, so it is INFERRED and not used.
