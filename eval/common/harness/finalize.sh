#!/usr/bin/env bash
# A5 post-processing (pre-registered cde7c70, amendment A5-1 77ff86d), run from this repository
# (branch a5-post) after the A5 batch on main has finished. Reads the batch outputs (git-ignored)
# from $1, default ../wt-release/results/a5. Generates into git-ignored results/a5_post (clean-tree
# stamps), then copies everything to commit to results_v21/a5/:
#   <set>/  raw stamped batch outputs (info, plan, runs, logs) + rq3_arm1/2.csv (p3_report)
#   fixtures_check.txt  (p3_check)     limits_check.csv     a5_diff.csv
#   greedy_contrib.csv + greedy_contrib_nonties.txt     coupled_fixtures.md
#   accounting.csv + accounting.tex
set -e
cd "$(dirname "$0")/../.."
SRC=${1:-../wt-release/results/a5}; OUT=results/a5_post; FINAL=results_v21/a5; W=$(pwd -W)
# generate in git-ignored results/ so every stamp sees a clean tree; copy to $FINAL only at the end
rm -rf $OUT
[ -n "$(git status --porcelain)" ] && { echo "REFUSED: tree not clean"; exit 3; }
for set in fixtures ut v21 subjects; do
  n=$(cat $SRC/$set/*_runs.jsonl | grep -c '"task"')
  echo "$set: $n task records"
done
mkdir -p $OUT
for set in fixtures ut v21 subjects; do
  mkdir -p $OUT/$set
  cp $SRC/$set/*_info.jsonl $SRC/$set/*_plan.json $SRC/$set/*_runs.jsonl $OUT/$set/
  cp $SRC/$set/*.log $SRC/$set/*.log.waiter $OUT/$set/ 2>/dev/null || true
  P3_OUT=$W/$OUT P3_SUB=$set python eval_fix/phase3_build/p3_report.py > $OUT/$set/p3_report_stdout.txt
  mv $OUT/rq3_arm1.csv $OUT/rq3_arm2.csv $OUT/$set/
done
cp $SRC/run_main.log $SRC/ram_watch.log $OUT/ 2>/dev/null || true
P3_OUT=$W/$OUT/fixtures python eval_fix/phase3_build/p3_check.py > $OUT/fixtures_check.txt || true
tail -1 $OUT/fixtures_check.txt
python eval_fix/a5/limits_check.py $OUT | tail -4
python eval_fix/a5/a5_diff.py $OUT . $OUT | head -3
python eval_fix/a5/greedy_table.py $OUT $OUT | tail -3
python eval_fix/a5/coupled_fixtures.py $OUT/fixtures $OUT > /dev/null
python eval_fix/a5/accounting.py $OUT . $OUT | tail -2
mkdir -p $FINAL && cp -r $OUT/. $FINAL/
grep -l "DIRTY WORKING TREE" $(find $FINAL -type f) 2>/dev/null | sed "s/^/DIRTY STAMP: /" || true
echo "FINALIZE_DONE at $(git rev-parse --short HEAD)"
