# MSL Parts A and B

Stamp: `# provenance analysis=65bef29d8ce6 core=84262bf68497 declared=84262bf68497 pin_ok=1 matlab=25.1.0.2973910 (R2025a) Update 1 at=2026-10-07T20:09:30`

## Part A (74 strict elements)

- **Soundness, D_e contains the inner interval: 74 of 74.**
- Non-zero outer interval: 13 elements; r_e / outer_hw from 1.0579012345789252 to 2.0863903027622195.
- Zero outer interval: 61 elements; r_e from 3.242939282453554e-10 to 5.005078320130529e-07.
- First-order half-width below the inner half-width (from the bounds): 12 of 13 non-zero-width elements.

## Part B (62 rules)

- pass 0, violated 62, undefined 0.

| rule | r_e | bound | verdict | revision k | cut | re-propagated | readback |
|---|---|---|---|---|---|---|---|
| R-MSL-DCPM_CurrentControlled-Ta-eps1 | 0.0065263374485964257 | 0.0003 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-Ta-eps2 | 0.0065263374485964257 | 0.0006 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-Ta-eps5 | 0.0065263374485964257 | 0.0015 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-Ta-eps10 | 0.0065263374485964257 | 0.003 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-k-eps1 | 0.21315397396172509 | 0.0075 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-k-eps2 | 0.21315397396172509 | 0.015 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-k-eps5 | 0.21315397396172509 | 0.037500000000000006 | violated |  |  |  |  |
| R-MSL-DCPM_CurrentControlled-k-eps10 | 0.21315397396172509 | 0.07500000000000001 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-IRMS-eps1 | 15.898473690791874 | 1.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-IRMS-eps2 | 15.898473690791874 | 2.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-IRMS-eps5 | 15.898473690791874 | 5.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-IRMS-eps10 | 15.898473690791874 | 10.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-P-eps1 | 5606.8074294649705 | 212.13203435596424 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-P-eps2 | 5606.8074294649705 | 424.2640687119285 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-P-eps5 | 5606.8074294649705 | 1060.6601717798212 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-P-eps10 | 5606.8074294649705 | 2121.3203435596424 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-Q-eps1 | 7021.584304691617 | 212.1320343559643 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-Q-eps2 | 7021.584304691617 | 424.2640687119286 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-Q-eps5 | 7021.584304691617 | 1060.6601717798214 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-Q-eps10 | 7021.584304691617 | 2121.320343559643 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-S-eps1 | 8885.0229845945742 | 300.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-S-eps2 | 8885.0229845945742 | 600.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-S-eps5 | 8885.0229845945742 | 1500.0 | violated |  |  |  |  |
| R-MSL-Polyphase_TestSensors-S-eps10 | 8885.0229845945742 | 3000.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-IRMS-eps1 | 15.898473690791874 | 1.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-IRMS-eps2 | 15.898473690791874 | 2.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-IRMS-eps5 | 15.898473690791874 | 5.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-IRMS-eps10 | 15.898473690791874 | 10.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-P-eps1 | 5606.8074294649705 | 212.13203435596424 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-P-eps2 | 5606.8074294649705 | 424.2640687119285 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-P-eps5 | 5606.8074294649705 | 1060.6601717798212 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-P-eps10 | 5606.8074294649705 | 2121.3203435596424 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-Q-eps1 | 7021.584304691617 | 212.1320343559643 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-Q-eps2 | 7021.584304691617 | 424.2640687119286 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-Q-eps5 | 7021.584304691617 | 1060.6601717798214 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-Q-eps10 | 7021.584304691617 | 2121.320343559643 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-S-eps1 | 8885.0229845945742 | 300.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-S-eps2 | 8885.0229845945742 | 600.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-S-eps5 | 8885.0229845945742 | 1500.0 | violated |  |  |  |  |
| R-MSL-QuasiStatic_Polyphase_TestSensors-S-eps10 | 8885.0229845945742 | 3000.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-C-eps1 | 1.5265469034957538e-05 | 3.7499999999999996e-07 | violated |  |  |  |  |
| R-MSL-SignalGenerator-C-eps2 | 1.5265469034957538e-05 | 7.499999999999999e-07 | violated |  |  |  |  |
| R-MSL-SignalGenerator-C-eps5 | 1.5265469034957538e-05 | 1.8749999999999998e-06 | violated |  |  |  |  |
| R-MSL-SignalGenerator-C-eps10 | 1.5265469034957538e-05 | 3.7499999999999997e-06 | violated |  |  |  |  |
| R-MSL-SignalGenerator-C-std | 1.5265469034957538e-05 | 1.8749999999999998e-06 | violated |  |  |  |  |
| R-MSL-SignalGenerator-R2-eps1 | 417.68415638053034 | 15.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-R2-eps2 | 417.68415638053034 | 30.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-R2-eps5 | 417.68415638053034 | 75.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-R2-eps10 | 417.68415638053034 | 150.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-R2-std | 417.68415638053034 | 30.0 | violated |  |  |  |  |
| R-MSL-SignalGenerator-r2__i__start-eps1 | 0.0031374290267101122 | 0.0001 | violated |  |  |  |  |
| R-MSL-SignalGenerator-r2__i__start-eps2 | 0.0031374290267101122 | 0.0002 | violated |  |  |  |  |
| R-MSL-SignalGenerator-r2__i__start-eps5 | 0.0031374290267101122 | 0.0005 | violated |  |  |  |  |
| R-MSL-SignalGenerator-r2__i__start-eps10 | 0.0031374290267101122 | 0.001 | violated |  |  |  |  |
| R-MSL-Vehicle-fDrag-eps1 | 6.8948724489978064 | 0.15051020408163265 | violated |  |  |  |  |
| R-MSL-Vehicle-fDrag-eps2 | 6.8948724489978064 | 0.3010204081632653 | violated |  |  |  |  |
| R-MSL-Vehicle-fDrag-eps5 | 6.8948724489978064 | 0.7525510204081634 | violated |  |  |  |  |
| R-MSL-Vehicle-fDrag-eps10 | 6.8948724489978064 | 1.5051020408163267 | violated |  |  |  |  |
| R-MSL-Vehicle-gain__k-eps1 | 2.7894722117487252 | 0.062144176020408164 | violated |  |  |  |  |
| R-MSL-Vehicle-gain__k-eps2 | 2.7894722117487252 | 0.12428835204081633 | violated |  |  |  |  |
| R-MSL-Vehicle-gain__k-eps5 | 2.7894722117487252 | 0.31072088010204085 | violated |  |  |  |  |
| R-MSL-Vehicle-gain__k-eps10 | 2.7894722117487252 | 0.6214417602040817 | violated |  |  |  |  |
