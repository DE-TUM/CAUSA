# LibraryCorpus 3e5ed1fa run (2026-10-20)

- Export: `<LIBRARY_EXPORT>\export\librarycorpus_icsa_3e5ed1fa`, LibraryCorpus commit `3e5ed1facaca955ea3a71e1395ebfc459c6ea866`
  (branch `aixlib-ideas`), read-only. All 33 files match MANIFEST.md (SHA-256); only the four `roots.parquet` differ
  from ee7ed650 (`verify_export.py`).
- Sources = physical roots only (`select.py`, `build_sources.py`): the 3e5ed1fa physical roots equal the ee7ed650 roots
  exactly in all four libraries; non-physical roots enter only as constants in `prepare.py`.
- Frozen `rules.csv` / `kmin.csv` unchanged (SHA-256 in `frozen.sha256`, checked by `run_full.py`).
- Pipeline: `run_v018.sh` (first attempt stopped at analyze.py on a log-name bug in the driver, after export_tasks and
  mq_attr had completed; resumed from analyze.py: `run_v018.attempt1.out`, `run_v018.out`).
- Side-by-side with ee7ed650: `compare_v018.csv` (`compare_v018.py`); the 607 old resolution problems:
  `q607_breakdown.csv`.
- The ee7ed650 results in `scratchpad/mqa` are untouched.

## Rerun 2026-10-24: exact binary rationals

`run_full.py`, `stage_e2.py`, `stage_e.py` and `stage_cdf.py` read every double as its exact binary value
(`Fraction(x)`), no longer as the shortest round-trip decimal (`Fraction(repr(x))`). The two stage scripts were changed
too because, with only the first two changed, `stage_e.py` checked the new Eq. 8 revisions against decimal-read rows
and reported 16 groups failing by about 1e-17. `run_full.py` and every later step of `run_v018.sh` were rerun (MATLAB
under the lock; `mq_attr_revised`, `mq_jobs`, `mq_jobs_e`, `mq_jobs_e2`, `mq_band_e2` from 2026-10-24). `kmin.py` still
uses `repr`: it derives the frozen `kmin.csv` from decimal tolerance classes.

- Unchanged: 401 violated rules; 96 groups, 78 realizable (69 affine certified, 9 with nonlinear rules confirmed by
  renewed propagation, 25 of 25 nonlinear revisions), 18 unrealizable; `lib_numbers.tex` byte-identical; the
  SignalGenerator#1 ratio greedy / CAUSA 1.10.
- Certificates: every realizable group still certified; largest gap 1.15e-9 (was 1.67e-9); 22 groups now need the
  1e-9 shrink retry (was 12). Revisions move by at most 1e-9 relative.
- Sampling (stage C): 0 of 99 nonlinear quantities have a sample outside the inflated enclosure (unchanged); points
  outside the raw, uninflated remainder: 12 (was 15), a comparison at the last bit.
- One baseline value changes: greedy largest band on IDEAS PPD12.Structure#6, 1.9914 -> 1.9782. Its two sources have
  the same declared relative band (10 %), a tie in decimal that binary rounding breaks, so the order swaps; the band
  arm sets a removed source to k = 0 regardless of k_min (here 1/280), which is why it can come out below CAUSA
  (1.9792). Band: more than CAUSA in 2 groups (was 3), ratio of totals 1.0103 (was 1.0106).
