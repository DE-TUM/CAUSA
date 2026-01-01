# Library systems: run records (export 3e5ed1fa)

`v018/` is the run behind the library numbers of RQ3 and RQ4: 82 systems selected from four Modelica libraries
(MSL 65, Buildings 10, IDEAS 4, AixLib 3; `selected.csv`), of which 74 carry at least one rule (779 rules;
`lib_numbers.tex`), library export 3e5ed1facaca955ea3a71e1395ebfc459c6ea866, run 2026-10-20. It is copied
byte for byte (SHA-256 checked) from the run directory, scripts and logs included. One file was left out: an
anonymity scanner (`anon_changed.py`) that was kept in the same directory but is not part of the run.

- `RUN_RECORD.md`: what was run, against which export, and how the run was resumed after a driver bug.
- `run_v018.sh`, `run_v018.out`, `run_v018.attempt1.out`: the driver and its output.
- `rules.csv`, `kmin.csv`: the frozen rules and revision permissions (SHA-256 in `frozen.sha256`, checked by
  `run_full.py`).
- `run_full_*.csv`, `run_full_*.json`, `run_full_summary.txt`: per-requirement audit, score, removal, revision and
  strategy records; `lib_numbers.tex` holds the numbers derived from them.
- `audit_in/`, `audit_el/`: the audit inputs and per-rule-set audit records.
- `compare_v018.csv`, `q607_breakdown.csv`: the comparison with the earlier export ee7ed650.

The library export itself is not in the package (it is read-only input to this run). The scripts name the run
directory and the export path they were run with; they are records, not entry points of the package.
