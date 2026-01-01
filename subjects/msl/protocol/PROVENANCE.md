# Provenance of the packages used, and what depends on them

Written before any reconversion, on instruction. Facts below were read from file metadata, hashes and `git status` of the producer's repository (`<WORK>\LibraryCorpus`, read only). Where the origin could not be determined this says so; nothing is reconstructed.

## The producer's statement

"I never produced a v0.2; the only earlier package was icsa_reconvergent_v0.1."

## Packages used in this work

| # | file (as given to me) | sha256 | size | file mtime (local) | in the producer's git? | origin |
|---|---|---|---:|---|---|---|
| A | `Downloads\icsa_scenarios_v0.1.zip` (with `Downloads\MANIFEST.md`) | `81b2e236dcb8725915243adce6179aa4992d7dd7680fd3792693d92f2e78c4d8` | 69 217 | 2026-09-29 15:11 | not compared byte for byte. The repo has commit `a2803c9` "Add the ICSA scenario package" and a tracked `dist/icsa_scenarios_v0.1.1.zip` (commit `5713730`) that differs from A only in one added `system.json` field and the manifest counts (my diff) | consistent with the producer's lineage; not independently verified |
| B | `dist\icsa_reconvergence_scenarios_v0.1.zip` (I called it "reconvergence v0.1") | `279c6f94d481ef84766f21c9b013ea8328a0da4082dd8ded29cf7d1ac63ad439` | 105 023 | 2026-09-29 16:34 | **no** (`git status`: untracked) | **undetermined.** Not the producer's `icsa_reconvergent_v0.1` (different name, size and content list). No builder, tool or commit is recorded in the package |
| C | `dist\icsa_reconvergence_scenarios_v0.2.zip` (I called it "v0.2"; source of the `graph.csv` used in RECON2) | `0ac46dc47621aab35aef64a98c62d843f04140c121f0dbf40d30be2641ebaa7b` | 214 053 | 2026-09-29 17:05:42 | **no** (untracked) | **undetermined.** Its README calls `graph.csv` "the scanner's binding graph"; the archive carries no tool version, commit hash or builder identity (entry timestamps are normalised to 1980-01-01, no zip comment). Observation only: an **untracked** file `tools/export_recon_package.py` (sha256 `25e694942f1663e41b0865aaad3728a268ecb58f9f66547afa4162f98e542bf3`, 12 375 bytes, mtime 2026-09-29 17:05:09) sits in the same repository 33 s before C was written, next to an untracked `audit/` directory. I did not open either. That timing is a coincidence I report, not an attribution: I do not know who or what wrote or ran that script |
| D | `Downloads\icsa_reconvergence_scenarios_v0.2.1.zip` | `9adb737aad3da67e486b9f3d8e9181b133a07cb73d3d19adb6590edcdfddc67b` (**matches** the required value) | 220 056 | 2026-09-29 20:54 | not looked up | the producer's delivery, per the instruction |

For reference, the producer's tracked package is `dist/icsa_reconvergent_v0.1.zip` (sha256 `443dc5ad57c124008f839bf5f89a4807ffe66a97ae4a425d22b9cc014b5640d4`, commit `86e29aa` "Publish the class-level corpus, and package the 21 reconvergent systems"). I did not use it. Git times are +0000 and file mtimes are local, so the two timelines cannot be compared exactly.

Why I used B and C: the user attached them by their `dist` paths and their file names carry a version ("v0.1", "v0.2"). I took the names at face value and did not check them against the producer's release list. That was my omission.

## v0.2.1 verification (step 1)

* sha256 of D = `9adb737a…dc67b`: **matches**.
* `tools/verify_graph_csv.py`: **not present in the archive** (262 entries, none under `tools/`; the top level holds `LICENSE, MANIFEST.md, README.md, SCAN_CRITERION.md, SCAN_REPORT.md, functions/, graph_index.json, scenarios/, strong_rows.csv`) and not in `LibraryCorpus/tools/` either (only `verify_omc.py` matches "verify"). **The second check cannot be run; per the instruction I stopped here.** No conversion output from D is committed.

## Results that depend on B or C — all superseded, none deleted

| result | depends on | status |
|---|---|---|
| `RECON_FEASIBILITY.md`, `scenarios_json_recon/`, `out_recon.json`, `recon/` (unzipped B), `recon_load.py`, `recon_report.py`, `recon_convert.py`, `out_fixtures_recon.json` | B (derived.csv / intervals.csv) | **superseded** |
| `RECON2_FEASIBILITY.md`, `scenarios_json_recon2/`, `recon2/` (unzipped C), `graph_load.py`, `graph_report.py`, `graph_convert.py`, `fixtures_recon2.py`, `out_fixtures_recon2.json`, `out_piecewise.json` (from `piecewise_check.py`) | C (`graph.csv`, `reconvergence.csv`) | **superseded** |
| `rq3_spec/` (tracing, attribution, soundness, placement CSVs and README) at `199a7ac` and `e1737ad` | C | **superseded**; do not use for the RQ3 run |
| `RULE_PROTOCOL.md` Amendment 1: the placement *rule* is a decision and stands; the population counts (98 of 342, 66 of 213, 32 of 129, the 0-of-14 branch check, "70 of 111", "6 constructions") | C | **superseded numbers** |
| `PRODUCER_REQUEST.md` (the 97 / 114 / 17 pair counts and the per-system tables) | C | **superseded numbers**; the request was forwarded and v0.2.1 was delivered |
| the "12 systems / 6 constructions" fallback | C | **superseded** |

Not dependent on B or C: `FEASIBILITY.md`, `RULE_PROTOCOL.md` §§1-6 as first drafted (they use A), `scenarios_json/`, the `admissible.py` output, `fixtures.py` / `out_fixtures.json`. A is of the producer's lineage but its byte-identity to a tracked file was not checked.

Reusable code (analysis, enclosure, converter, validator) does not depend on any package.

## Exploratory run

Before the instruction above arrived I had started adapting the loader to D (`graph3_load.py`, `pipeline3.py`, unzipped `recon3/`, all **uncommitted**) and run it once. Its outputs were moved out of the repository and are not results; `rq3_spec/` is restored to its committed content. Two observations from that run are recorded only as leads for the real reconversion: D's `reconvergence.csv` files rebuild from D's `graph.csv` role=binding rows for 114 of 114 pairs in 21 of 21 systems by path counting alone, and my expression evaluator agreed with D's given `value` on every valued binding it could check (about 390, 0 mismatches). Neither counts until check 1 is satisfied.


---

# Update after v0.2.2 (verification and the last open provenance point)

Pin: archive `icsa_reconvergence_scenarios_v0.2.2.zip`, sha256 `0b945b0eaf7aae80a137470063c1d23f6378ddf1091f50384953ba892498dcec`; source commit `ec7641b6706fafa8ddf6c1b02ee4cfdd7411aff1` (branch `claude/serene-fermi-b1mz4g`; the release commit is `bf239ed42a3f91d9bc677ef88795ae9f27b32c09`, "Publish v0.2.2: v0.2.1's data, plus the verifier that was left out"). No v0.2.1 tag exists, so the pin is archive hash plus commit.

## Step 1 — independent verification: all green

| check | result |
|---|---|
| a. sha256(v0.2.2) | `0b945b0e…8498dcec` — **matches** the required value (221 868 bytes, file mtime 2026-09-29 21:16:37) |
| b. per-file sha256, 262 non-tools files of v0.2.2 vs all 262 files of my v0.2.1 archive (`9adb737a…dc67b`) | **identical**: 0 files only in one, 0 hash differences. Manifests: `provenance/manifest_v0.2.1_262files.sha256`, `provenance/manifest_v0.2.2_263files.sha256` (the 263rd file is `tools/verify_graph_csv.py`) |
| c. `tools/verify_graph_csv.py` vs the one at `ec7641b` | **byte-identical**, sha256 `eb46579cc659451b0f528061e338a0779bb9b89088e59f6f773d5270520ee460` (from `git show ec7641b:tools/verify_graph_csv.py`; the same blob is at `bf239ed`). The commit is reachable in `LibraryCorpus` |
| d. `python tools/verify_graph_csv.py --dir <v0.2.2>/scenarios` | output below, **exit code 0** |

```
21 systems, 114 of 114 (element, root) pairs reproduced with identical path counts
graph.csv reproduces reconvergence.csv exactly
exit code 0
```
(also in `provenance/verify_graph_csv_output.txt`). Note: `ec7641b` itself contains the verifier (`git show --stat`), while the v0.2.1 *archive* built from that commit did not; v0.2.2 repairs the archive only.

## Step 2 — the untracked script and the `0ac46dc4…` zip

**a. Session transcripts.** In my own transcripts (`~/.claude/projects/ANON-WORK-MATLAB-source-workspace-MMSCORE/`, session `5bd9c973…`), the earliest occurrence of `export_recon_package` is line 1125, **2026-09-29T19:02:57Z** (21:02:57 local), and of `0ac46dc4` line 1119, **2026-09-29T19:02:36Z**. Both are *tool results of my own provenance commands* (`git status`, `sha256sum`) in this session, not earlier references: before 19:02 the strings do not occur in any transcript under that project folder, so I did not create, name or run the script and I did not know the hash before then. (The path `…\dist\icsa_reconvergence_scenarios_v0.2.zip` was attached by the user earlier in the session; the hash was not stated.) The other session in that folder (`acd8169f…`) does not contain either string.
A search across the whole `~/.claude/projects` tree also matched `export_recon_package` in **five files of the `LibraryCorpus` project**: session `ed39342a-59bc-4917-9884-3ce928f8dd51.jsonl` (2 539 886 bytes, last written 21:18:56) and its four subagent logs `agent-aba59771f309ac97b`, `agent-abd64bf32181bdea3`, `agent-ade0684217b335bfe`, `agent-adf6ed7fe1a5bb162` (last written 17:47-18:16). **I did not open them**: they are not my transcripts and you asked me to search mine. They are the obvious next place to look for who wrote the script, and are on this machine. `0ac46dc4` matched only my own transcript.

**b. File times and git.**
```
-rw-r--r-- 105023 2026-09-29 16:34:21.490471800 +0200 dist/icsa_reconvergence_scenarios_v0.1.zip
-rw-r--r-- 214053 2026-09-29 17:05:42.703565500 +0200 dist/icsa_reconvergence_scenarios_v0.2.zip
-rwxr-xr-x  12375 2026-09-29 17:05:09.396508400 +0200 tools/export_recon_package.py
```
`git log --all -- tools/export_recon_package.py`: **empty** (no commit on any branch touches it). `git status`: `?? tools/export_recon_package.py`, `?? dist/…v0.1.zip`, `?? dist/…v0.2.zip`, `?? audit/`; `git check-ignore` reports none of them ignored. So the script and both zips are untracked working-tree files in the `LibraryCorpus` directory on this machine. (The producer reports no trace of them on its filesystem; the files are in the directory you pointed me at, so "its filesystem" and this directory are not the same place, or the producer's search missed them. I cannot tell which.)

**c. The script, read (not run).** sha256 `25e694942f1663e41b0865aaad3728a268ecb58f9f66547afa4162f98e542bf3`, 12 375 bytes. What it does:
* reads (defaults): `data/corpus/**/*.json`, `data/raw/ModelicaStandardLibrary` (the MSL clone), `data/uncertainty/overlay.jsonl`, `data/uncertainty/derived.jsonl`, `data/scan/scan.csv`, `data/index.json`, `SCAN_CRITERION.md`, `data/scan/SCAN_REPORT.md`, and imports the repository's own `scan_reconvergence.build_graph/analyse`, `annotation_survey`, `build_overlay`, `safe_eval`;
* writes: only the zip named by `--zip`, default `dist/icsa_reconvergence_scenarios_v0.2.zip`; per system `graph.csv`, `reconvergence.csv`, `source.mo`, `records/*`, `system.json`, `scan.json`, plus `INDEX.csv`, `SCAN_CRITERION.md`, `SCAN_REPORT.md`, `README.md`; zip entry times fixed to 1980-01-01;
* refuses to write a success status if the rebuilt (roots, qualifying, reconvergent) counts differ from `scan.csv` (`return 1`);
* its docstring: "Export the reconvergence scenarios with the graph the scan actually used".
Comparison with `0ac46dc4…` (done without running the script): the `README.md` inside the zip equals the script's `README` constant **byte for byte**; the `INDEX.csv` header, the `graph.csv` header (`node,kind,component_type,unit,value,binding,depends_on,interval_root,lower,upper,tier,rule,unresolved_calls,scan_flag`) and the `reconvergence.csv` header equal the ones the script writes; the layout `strong|usable/<fqn without "Modelica.">/{graph.csv,reconvergence.csv,source.mo,system.json,scan.json,records/}` equals `base = f"{cls}/{fqn.replace('Modelica.', '', 1)}/"`; the zip has 165 entries = 28 systems × 5 files + 21 record files + INDEX/SCAN_CRITERION/SCAN_REPORT/README. The script's mtime is 33 s before the zip's. **These facts are consistent with the zip having been written by this script; they do not tell who ran it or in which session.**

**d. `0ac46dc4…` vs v0.2.2, `graph.csv` per file.** For the 21 strong systems present in both, **0 of 21** `graph.csv` files are byte-identical (`provenance/graph_csv_v0.2_vs_v0.2.2.tsv`, per-file sha256 only). The schemas also differ (v0.2: `kind, component_type, unit, binding, scan_flag`; v0.2.2: `role, parent, owner_kind, expression, value_source, evaluable`); I did not diff contents beyond the hashes. The 7 `usable` systems of `0ac46dc4…` have no counterpart in v0.2.2.

## Conclusion on origin

Still **undetermined who or what ran the export** that produced `0ac46dc4…` (and `279c6f94…`), and in which session. Established: they are untracked files, there is an untracked script whose output format matches `0ac46dc4…` exactly, my own transcripts show no involvement before this session's provenance step, and five `LibraryCorpus`-project transcripts contain the script name and are unread. The superseded banners stay.


## Outputs built on the verified package

The reconversion, consumer checks and the regenerated `rq3_spec/` on v0.2.2 are in `V021_REPORT.md`. Their numbers replace everything marked superseded above. The verified archive is unpacked in `recon4/`.


## Closure of the origin question (five `LibraryCorpus`-project transcripts, read-only grep)

Searched `~/.claude/projects/ANON-WORK-LibraryCorpus/`: session `ed39342a-59bc-4917-9884-3ce928f8dd51.jsonl` and its four subagent logs, for `export_recon_package` and `0ac46dc4`. Only file, timestamp, record type and the surrounding lines are reported.

* **`0ac46dc4`: no match in any of the five files.** The hash of the v0.2 zip was first computed in my session.
* **`export_recon_package`, earliest match per file** (times UTC; local = +02:00):

| file | line | timestamp | record | surrounding lines |
|---|---:|---|---|---|
| `ed39342a….jsonl` (session) | 234 | 2026-09-29T15:02:53.950Z (17:02:53 local) | assistant, tool call **Write** | (path only) `<WORK>\LibraryCorpus\tools\export_recon_package.py` |
| `subagents/agent-abd64bf32181bdea3.jsonl` | 7 | 15:18:32.910Z | attachment | `?? dist/icsa_reconvergence_scenarios_v0.2.zip` / `?? tools/export_recon_package.py` / (blank) |
| `subagents/agent-adf6ed7fe1a5bb162.jsonl` | 7 | 15:18:34.887Z | attachment | same three lines |
| `subagents/agent-aba59771f309ac97b.jsonl` | 7 | 15:18:35.893Z | attachment | same three lines |
| `subagents/agent-ade0684217b335bfe.jsonl` | 7 | 15:18:40.040Z | attachment | same three lines |

The session's later matches, by record type only: two Bash tool calls that rewrite the script (15:03:33Z, 15:05:07Z) and a tool result at 15:05:43.685Z.

**What this establishes.** The script was created by a Write call in LibraryCorpus-project session `ed39342a…` at 15:02:53Z and edited in place twice; the script's mtime (17:05:09 local = 15:05:09Z) and the v0.2 zip's mtime (17:05:42.7 local = 15:05:42.7Z) match the last edit and the tool result at 15:05:43.7Z to the second, so that session wrote and ran it and `0ac46dc4…` is its output. The subagent logs only show it as untracked in `git status` at 15:18Z. **Limits:** I did not read the tool results, so I have not seen the run's printed counts; nothing shows the zip unchanged after 15:05:43Z (its hash is only known from my session). The v0.1 zip (`279c6f94…`, mtime 16:34 local = 14:34Z) is **older than the script's first Write (15:02:53Z)**, so this evidence does not explain it: its origin remains undetermined. The `audit/` directory was created in the same session (Bash at 15:17:36Z). The question is closed for `0ac46dc4…` and the banners stay.
