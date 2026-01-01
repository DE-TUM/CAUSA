#!/usr/bin/env bash
# A5 full batch on main (user, 2026-10-06): every RQ3 task set, one lock slot each, from a
# clean committed tree of this repository; R-HVAC-1 last. Outputs in results/a5/<set>/
# (git-ignored). A set whose runs file already holds its task is skipped (safe to restart).
# Never edited while running.
cd "$(dirname "$0")/../.."
W=$(pwd -W); LOG=results/a5/run_main.log; mkdir -p results/a5
[ -n "$(git status --porcelain)" ] && { echo "$(date '+%F %T') REFUSED: tree not clean" >> $LOG; exit 3; }
echo "$(date '+%F %T') start on $(git rev-parse --abbrev-ref HEAD) $(git rev-parse --short=12 HEAD)" >> $LOG
run_set() {   # $1 tasks file, $2 out subdir, $3 tag
  mkdir -p "results/a5/$2"; f=results/a5/$2/$3_runs.jsonl
  if [ -f "$f" ] && grep -q '"task"' "$f"; then echo "$(date '+%F %T') skip $3 (done)" >> $LOG; return; fi
  bash eval_fix/phase2/matlab_locked.sh "addpath('eval_fix/phase3_build'); p3_batch('$1', '$W/results/a5/$2', '$3')" "$W/results/a5/$2/$3.log"
  echo "$(date '+%F %T') $3: $(tail -1 results/a5/$2/$3.log)" >> $LOG
}
T=eval_fix/phase3_build
run_set $T/fixtures/tasks_fixtures.json fixtures fixtures
run_set $T/tasks/ut_ov.json ut ut_ov
run_set $T/tasks/v21.json v21 v21
for tag in cocome_RT v2_automotive_R_AUTO_1 v2_building_hvac_R_HVAC_2 v2_medical_R_MED_1 v2_medical_R_MED_2 \
           v2_railway_R_RAIL_1 v2_railway_R_RAIL_2 v2_satellite_R_SAT_2 v2_smart_grid_R_GRID_1 v2_building_hvac_R_HVAC_1; do
  run_set $T/tasks/$tag.json subjects $tag
done
echo "$(date '+%F %T') ALL_DONE" >> $LOG
