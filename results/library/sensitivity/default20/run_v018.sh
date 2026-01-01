#!/usr/bin/env bash
# LibraryCorpus 3e5ed1fa: the full five-step run, every stage as for ee7ed650, all outputs in this folder.
# Frozen rules.csv / kmin.csv (checked by run_full.py). One MATLAB at a time (lock per MATLAB stage).
set -e
S="<HOME>/AppData/Local/Temp/claude/ANON-WORK-MATLAB-source-workspace-MMSCORE/acd8169f-197d-42d7-99b9-1bd898f74985/scratchpad"; V="<HOME>/AppData/Local/Temp/claude/ANON-WORK-MATLAB-source-workspace-MMSCORE/acd8169f-197d-42d7-99b9-1bd898f74985/scratchpad/mqa/v018"; X="<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa"; C="<WORK>/CAUSA"
. "$S/mllock.sh"
unset MMSCORE_IFS_CORE
export MMS_CORA_PATH="<WORK>/MATLAB/CORA"
MATLAB="C:/Program Files/MATLAB/R2025a/bin/matlab.exe"
ml() {   # $1 log name, $2 MATLAB command
  mllock_acquire "LibraryCorpus 3e5ed1fa: $1"
  t0=$(date +%s); cd "$V"
  "$MATLAB" -batch "addpath('$V'); $2" > "$V/$1.log" 2>&1 || { rc=$?; mllock_release; echo "FAILED $1 rc=$rc"; exit 9; }
  mllock_release; echo "$(date +%T) $1 done $(( $(date +%s) - t0 )) s: $(tail -1 "$V/$1.log")"
}
py() { cd "$V"; sfx=""; case "$2" in jobs|report) sfx="_$2";; esac; lg="$V/$(basename $1 .py)$sfx.log"; python -B "$@" > "$lg" 2>&1 || { echo "FAILED $*"; exit 8; }; echo "$(date +%T) $* done: $(tail -1 "$lg")"; }
# resumed 2026-10-20: export_tasks.py and mq_attr done at 17:45
# py export_tasks.py
# ml mq_attr "mq_attr('$C', '$V/tasks.json', '$V/mq_attr.csv')"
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
py audit_inputs.py
py audit_elements.py
ml mq_audit_el "mq_audit('$C', '$V/audit_el', '$V/run_full_B_audit.csv')"
echo "$(date +%T) ALL DONE"
