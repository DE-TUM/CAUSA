#!/usr/bin/env bash
# audit-v21: run one stamped audit stage. Python stages compose their stamp (audit/tools/provenance.py);
# MATLAB stages write theirs with mmscore.runProvenance (audit/matlab/ra_stage.m). Both refuse a dirty tree:
# commit each stage's outputs before the next stage runs. MATLAB stages must run under the MATLAB lock
# (tools/matlab_lock.sh run --session SESSION -- audit/run_stage.sh ...).
#
# usage: run_stage.sh convert                       python audit/tools/v2_to_audit.py
#        run_stage.sh defrec  DUMP.mat "REF"        MATLAB ra_stage('defrec', ...) -> audit/inputs/defrec
#        run_stage.sh v2      OUTDIR                MATLAB fixtures + v2 (with confirmation)
#        run_stage.sh mutate  OUTDIR                python audit/tools/mutate_v2.py --base OUTDIR
#        run_stage.sh mutants OUTDIR                MATLAB ra_run_mutants (with confirmation)
#        run_stage.sh score   OUTDIR                python audit/tools/score_mutants.py --run OUTDIR
# Machine-specific: MATLAB, MMSCORE_IFS_CORE (a clean checkout at IFS_CORE_VERSION's pin), MMS_CORA_PATH.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
MATLAB="${MATLAB:-/c/Program Files/MATLAB/R2025a/bin/matlab.exe}"
: "${MMSCORE_IFS_CORE:?set MMSCORE_IFS_CORE to a clean core checkout at the pin}"
export MMSCORE_IFS_CORE MMS_CORA_PATH="${MMS_CORA_PATH:-<WORK>/MATLAB/CORA}"
if [ -n "$(git -C "$REPO" status --porcelain)" ]; then
  echo "REFUSED $(date '+%F %T'): the checkout is not clean"; git -C "$REPO" status --short; exit 3
fi
W () { cygpath -w "$1"; }
RW="$(W "$REPO")"
echo "run_stage.sh $1 commit=$(git -C "$REPO" rev-parse HEAD) started=$(date '+%F %T')"
ml () { "$MATLAB" -batch "R='$RW'; cd(R); addpath(fullfile(R,'audit','matlab')); warning('off','all'); startup(); $1"; }
case "$1" in
  convert) cd "$REPO" && python audit/tools/v2_to_audit.py ;;
  defrec)  ml "ra_stage('defrec', '', fullfile(R,'audit','inputs','defrec'), '$(W "$2")', '$3');" ;;
  v2)      ml "ra_stage('v2', fullfile(R,'$2'), fullfile(R,'audit','inputs','defrec'));" ;;
  mutate)  cd "$REPO" && python audit/tools/mutate_v2.py --base "$2" ;;
  mutants) ml "ra_stage('mutants', fullfile(R,'$2'), fullfile(R,'audit','inputs','defrec'));" ;;
  score)   cd "$REPO" && python audit/tools/score_mutants.py --run "$2" ;;
  *) echo "unknown stage $1"; exit 2 ;;
esac
rc=$?
echo "run_stage.sh $1 END rc=$rc $(date '+%F %T')"
exit $rc
