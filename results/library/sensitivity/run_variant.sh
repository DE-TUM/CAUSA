#!/usr/bin/env bash
# The library pipeline (run_v018.sh, from export_tasks.py on; the audit stage is not rerun) in a sensitivity variant
# made by make_variant.py. One MATLAB at a time: each MATLAB stage takes the lock (LOCK_HELPER, see the session notes).
# usage: run_variant.sh <variant dir> <library export dir> <CAUSA root> <lock helper (mllock.sh)>
set -e
V="$1"; X="$2"; C="$3"; LOCK_HELPER="$4"
. "$LOCK_HELPER"
unset MMSCORE_IFS_CORE MMSCORE_IFS_CORE
MATLAB="${MATLAB:-C:/Program Files/MATLAB/R2025a/bin/matlab.exe}"
ml() {
  mllock_acquire "library sensitivity $(basename "$V"): $1"
  t0=$(date +%s); cd "$V"
  "$MATLAB" -batch "addpath('$V'); $2" > "$V/$1.log" 2>&1 || { rc=$?; mllock_release; echo "FAILED $1 rc=$rc"; exit 9; }
  mllock_release; echo "$(date +%T) $1 done $(( $(date +%s) - t0 )) s: $(tail -1 "$V/$1.log")"
}
py() { cd "$V"; sfx=""; case "$2" in jobs|report) sfx="_$2";; esac; lg="$V/$(basename $1 .py)$sfx.log"; python -B "$@" > "$lg" 2>&1 || { echo "FAILED $*"; exit 8; }; echo "$(date +%T) $* done: $(tail -1 "$lg")"; }
py export_tasks.py
ml mq_attr "mq_attr('$C', '$V/tasks.json', '$V/mq_attr.csv')"
py analyze.py "$X"
py rules_apply.py "$X"
py run_full.py
ml mq_attr_revised "mq_attr('$C', '$V/revised_tasks.json', '$V/mq_attr_revised.csv')"
py run_full_confirm.py
py stage_cdf.py jobs
ml mq_jobs "mq_jobs('$C', '$V/jobs.json', '$V/mq_jobs.csv')"
py stage_cdf.py report
py stage_e.py jobs
ml mq_jobs_e "mq_jobs('$C', '$V/jobs_e.json', '$V/mq_jobs_e.csv')"
py stage_e.py report
py stage_e2.py jobs
ml mq_jobs_e2 "mq_jobs('$C', '$V/jobs_e2_eval.json', '$V/mq_jobs_e2.csv')"
ml mq_band_e2 "mq_band('$C', '$V/jobs_e2_band.json', '$V/mq_band_e2.csv')"
py stage_e2.py report
py stage_h.py "$X"
cd "$V" && python -B lib_q3.py > lib_q3.out && echo "$(date +%T) lib_q3.py done: $(grep 'still unrealizable at' lib_q3.out)"
echo "$(date +%T) ALL DONE $(basename "$V")"
