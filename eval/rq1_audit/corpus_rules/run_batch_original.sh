#!/usr/bin/env bash
# The corpus-v2.1 batch (OD2b + B6 code, corpus v2.1), committed runner.
# Provenance rule (user, 2026-10-01): the runner and every script it calls are
# committed, and every output file carries the stamp tools/make_numbers.py
# (rule-audit b76127e) checks: the `# provenance analysis=...` line written by
# mmscore.runProvenance for text outputs, a top-level "provenance" for JSON.
#
# usage: run_batch.sh TAG [STAGES]      STAGES default: "cocome utree rq3 rank a8 dump"
# Run it under the MATLAB lock (lock/mlrun2.sh), e.g. from keepawake_batch.ps1.
#
#  - refuses a checkout with uncommitted changes to tracked files, an existing
#    out_TAG, and (preflight, in MATLAB) a DIRTY or pin-mismatched provenance
#  - outputs go to out_TAG/, which .gitignore excludes, so they never make the
#    tree dirty for the next stage's stamp (mmscore.runProvenance counts untracked
#    files); they are committed afterwards with `git add -f`
#  - MATLAB sees only this checkout (no scratch directory on the path)
#  - each stage's MATLAB process first writes its own stamp line
#    (mmscore.runProvenance(fid)) to logs/<stage>.stamp and stops if it is DIRTY or
#    pin_ok=0; stamp_outputs.py then prepends exactly that line to the stage's
#    text outputs and lists every file in MANIFEST.tsv
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
TAG="${1:?usage: run_batch.sh TAG [STAGES]}"
STAGES="${2:-cocome utree rq3 rank a8 dump}"
want () { case " $STAGES " in *" $1 "*) return 0;; esac; return 1; }

if [ -n "$(git -C "$REPO" status --porcelain)" ]; then
  echo "REFUSED $(date '+%F %T'): the checkout is not clean"; git -C "$REPO" status --short; exit 3
fi
OUT="$HERE/out_$TAG"
if [ -e "$OUT" ]; then echo "REFUSED $(date '+%F %T'): $OUT exists"; exit 4; fi
mkdir -p "$OUT"/{logs,cocome,utree,rq3,rank,a8,a8_inputs,dump,catch,rules}

source "$HERE/machine.env"                 # MATLAB, CORA and iFS-core locations on this machine
export MMSCORE_IFS_CORE MMS_CORA_PATH
echo "run_batch.sh tag=$TAG commit=$(git -C "$REPO" rev-parse HEAD) corpus=$(cat "$HERE/CORPUS" 2>/dev/null || echo unknown) started=$(date '+%F %T')"

W () { cygpath -w "$1"; }
RW="$(W "$REPO")"; OW="$(W "$OUT")"
export MMSCORE_CATCH_LOG="$OW\\catch\\catch_$TAG.csv"
export MMSCORE_A8_DIR="$OW\\a8_inputs" MMSCORE_A8_OUT="$OW\\a8"
init () {   # MATLAB prologue for stage $1: path, startup, the stage's own stamp line, refusal if DIRTY / pin mismatch
  echo "R='$RW'; cd(R); addpath(fullfile(R,'phase2-gate')); addpath(fullfile(R,'phase2-gate','shims')); addpath(genpath(fullfile(R,'experiments'))); addpath(fullfile(R,'eval_fix','od2','a8_script')); addpath(fullfile(R,'eval_fix','step2a')); warning('off','all'); startup(); sf = fopen('$OW\\logs\\$1.stamp','w'); p = mmscore.runProvenance(sf); fclose(sf); mmscore.runProvenance(1); assert(p.pin_ok, 'core pin mismatch'); assert(~p.analysis_dirty, 'DIRTY WORKING TREE: refused');"
}
stamp () { python "$HERE/stamp_outputs.py" --out "$OUT" --stage "$1" --since "$2" --stamp-file "$OUT/logs/$3.stamp"; }
run () {    # run STAGE "MATLAB command" [nostamp]
  S0="$(date +%s)"
  echo "=== $1 START $(date '+%F %T') ==="
  "$MATLAB" -batch "$(init "$1") $2" > "$OUT/logs/$1.log" 2>&1
  local rc=$?
  echo "=== $1 END rc=$rc $(date '+%F %T') ==="
  [ "${3:-}" = nostamp ] && return 0
  stamp "$1" "$S0" "$1"; echo "    stamp rc=$?"
}

# preflight: the batch stamp, and the refusal if the tree is dirty or the pin mismatches
run preflight "disp('preflight ok');"
grep -q "^# provenance analysis=" "$OUT/logs/preflight.stamp" 2>/dev/null || { echo "REFUSED: no preflight stamp"; exit 5; }
grep -q "DIRTY WORKING TREE" "$OUT/logs/preflight.stamp" && { echo "REFUSED: preflight stamp is DIRTY"; exit 6; }
grep -q "pin_ok=1" "$OUT/logs/preflight.stamp" || { echo "REFUSED: preflight pin_ok != 1"; exit 7; }

want cocome && run cocome "cocome_eval('$OW\\cocome')"
want utree  && run utree  "utree_eval('$OW\\utree')"
want rq3    && run rq3    "rq3_exhaustive('$OW\\rq3\\rq3_$TAG.csv', 0.5)"
want rank   && run rank   "sweep_ranking(fullfile(R,'data','CPS-MMS-dataset'),'v2_REBUILT','$OW\\rank\\rank_$TAG.csv',0.5)"
if want a8; then
  # stamp and record only after the generator has written (and appended to the
  # stage log): v21 recorded logs/a8_inputs.log before the generator's line was
  # appended, so its MANIFEST sha256 covers the first 766 of 910 bytes
  run a8_inputs "disp('a8 inputs stamp');" nostamp
  python "$HERE/a8_make_scenarios.py" --out "$OUT/a8_inputs" --repo "$REPO" --stamp-file "$OUT/logs/a8_inputs.stamp" >> "$OUT/logs/a8_inputs.log" 2>&1
  echo "    a8 inputs rc=$?"
  stamp a8_inputs "$S0" a8_inputs; echo "    stamp rc=$?"
  run a8 "a8_run_night('$TAG')"
fi
# rules (rules-v21): the declared-rule readings (declared_rules.m: guard rho_e vs invariant r_e per declared rule)
# and the guard sites (rq1_intended.m: arriving vs the element's actual retained state per writeback event)
want rules && run rules "declared_rules('$OW\rules\rq1_declared_rules_$TAG.csv'); rq1_intended('$OW\rules')"
want dump && run dump "inv_dump('$OW\\dump\\inv_$TAG.mat'); provenance = strtrim(fileread('$OW\\logs\\dump.stamp')); save('$OW\\dump\\inv_$TAG.mat', 'provenance', '-append');"
stamp final 0 preflight; echo "    final stamp rc=$?"
echo "ALL STAGES DONE $TAG $(date '+%F %T')"
