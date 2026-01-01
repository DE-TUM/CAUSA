# AADL numbers for the paper (distinct rules; variant B primary)

Counts are per **distinct rule** (subject, element, kind, bound, variant-A interval), consistent with Table II; the
per-scenario rows (a requirement checked once per root) are in `paper_numbers.csv` (A_rows, B_rows). No rule's
result differs across its roots (`paper_numbers_root_differences.csv` is empty). Script:
`gates/G2/tools/paper_numbers.py`. 21 authored requirements (72 rules after mapping: 36 mag_arr, 36 valhi).

| RQ | quantity | B | A |
|---|---|---|---|
| RQ1 | magnitude rules audited (clean inputs = controls) / contradictions | 36 / 0 | 36 / 0 |
| RQ1 | vacuous authored jitter rules | **5** | 0 |
| RQ1 | value bounds excluded from the audit (Definition 2) | 36 | 36 |
| RQ1 | mutants / equivalent / defects detected (per audit input) | 189 / 16 / 173 of 173 | 212 / 0 / 212 of 212 |
| RQ1 | false reports (per audit input) | 0 | 0 |
| RQ2 | rules whose D_e agrees with the oracle | 72 of 72 | 72 of 72 |
| RQ3 | violated magnitude rules | 4 | 32 |
| RQ3 | ... with several sources | 4 | 32 |
| RQ3 | ... with a source in another view | 4 | 31 |
| RQ3 | ... largest contribution is the best single removal (re-propagated) | 4 of 4 | 32 of 32 |
| RQ3 | median share of the excess removed by the largest (range) | 1.00 (1.00–1.00) | 0.69 (0.40–1.00) |
| RQ4 | magnitude revisions certified and confirmed | 4 | 32 |
| RQ4 | violated value bounds | 27 | 29 |
| RQ4 | value-bound revisions certified and confirmed | 1 | 3 |
| RQ4 | value bounds certified unrealizable (nominal value exceeds the bound) | 26 | 26 |
| RQ4 | ... of which zero-source | 5 | 0 |
| RQ4 | certified revisions where joint = greedy by contribution (never cheaper) | 5 of 5 | 35 of 35 |
| RQ4 | tighten-all cut / joint cut, median (range) | 2.00 (1.33–3.84) | 2.34 (1.21–5.88) |

- **The 5 vacuous rules (B):** esweek_ex3 `L_etef0`–`L_etef3`, `Latency => 5000 ms .. 10000 ms`
  (integration.aadl:32, mag_arr 2500), and latency_distributed `L_etef0`, `Latency => 5 ms .. 10 ms`
  (latency-distributed.aadl:112, mag_arr 2.5; the same rule in four roots). Every contributor on these flows is
  semantics-derived (sampling delays [0, Period], the Period as default Deadline) and fixed in B: D_e is a point
  (45 500 ms, 38 ms), r_e = 0, the rule holds for every bound. Their value bounds are the 5 zero-source rules,
  unrealizable (45 500 > 10 000, 38 > 10).
- **Joint = greedy:** every AADL rule is a separable affine sum of independent intervals (no coupling rows, no
  nonlinear remainder), so Eq. 8 for one rule is a fractional knapsack with unit cost per source, whose optimum is
  greedy by contribution.
- **Tighten-all** is computed analytically (uniform k on every source; exact for affine sums), not re-propagated.
- **Worked case** (latency_cs `integration.software_distributed`), B: actuating_sink mag_arr(1) violated
  (D_e [12, 15] ms, r_e 1.5; `a.tc` 0.67, `a.td` 0.33; budget in the functional view, sources in software); the
  least revision tightens `thr_collect` from 1..3 to 1.5..2.5 ms (r_e 1.0, re-propagated).
