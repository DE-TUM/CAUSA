# RQ1 results

## The rule run and nonlinear remainders

The RQ1 rule run (`eval/rq1_audit/corpus_rules/declared_rules.m`, output
`data/corpus_rules/rules/rq1_declared_rules_rules_v21.csv`) reads the arriving magnitude r_e with
`delivered_extent`. That reading excludes linearisation remainders (OD2b B6), so downstream of a nonlinear
relation it is labelled `not_guaranteed`; the column `invariant_guarantee` carries the label.

In the corpus this affects only R-WIND-1 (on `P_elec_min`, fed by `P_elec = min(eta_dt*P_aero, 15000)`):

| reading | r_e | against eps = 2000 |
|---|---|---|
| RQ1 rule run (`delivered_extent`, without the remainder) | 5478.85 | violated |
| RQ3/RQ4 (`mmscore.state`, with the nonlinear remainder 13739.23) | 19218.08 | violated |

The verdict is a violation under both readings.

## Regenerated output (causa-rp-0.14)

`rq1_declared_rules_rules_v21.csv` was regenerated at commit 008007e (stamp line in the file; log in
`logs/rules_008007e.log`) to add the `invariant_guarantee` column. Against the record copied from
icsa2027-eval-a12 (still at causa-rp-0.13), all 33 rows are unchanged in every other column except the two
corrected rationale texts (R-BRAKE-3, R-WATER-3), the malformed-entries file is identical, and every summary
count in the log is unchanged. `MANIFEST.tsv`, `logs/rules.log` and `logs/rules.stamp` describe the original run.
