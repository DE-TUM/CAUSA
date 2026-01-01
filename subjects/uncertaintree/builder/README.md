# UncertainTree builder

`build_scenarios.py` (driver) and `adapt.py` (readers and range semantics) adapt the UncertainTree replication
package to the 15 `subjects/uncertaintree/utree_*_mms.json` scenarios, `excluded_sources.csv` and `coefficients.csv`.
Copied byte-for-byte from the source repository. They read the replication package from the
folder named by `PKG` in `adapt.py` (set it to your local copy) and write to `OUT`; scope and exclusions are in the
docstring of `adapt.py` and in `../STEP0_FINDINGS.md`.
