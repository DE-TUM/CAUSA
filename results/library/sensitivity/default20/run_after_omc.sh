S="<HOME>/AppData/Local/Temp/claude/ANON-WORK-MATLAB-source-workspace-MMSCORE/acd8169f-197d-42d7-99b9-1bd898f74985/scratchpad"
M="$S/mqa"
until [ -f "<LIBRARY_EXPORT>/export/OMC_DONE.txt" ]; do sleep 600; done
echo "OMC_DONE.txt seen $(date '+%F %T')"
. "$S/mllock.sh"
unset MMSCORE_IFS_CORE
export MMS_CORA_PATH="<WORK>/MATLAB/CORA"
MATLAB="C:/Program Files/MATLAB/R2025a/bin/matlab.exe"
mllock_acquire "LibraryCorpus attribution (mq_attr) for ICSA"
trap 'mllock_release' EXIT
echo "lock taken $(date '+%T')"
t0=$(date +%s)
cd "$M" && "$MATLAB" -batch "addpath('$M'); mq_attr('<WORK>/CAUSA', '$M/tasks.json', '$M/mq_attr.csv')" > "$M/mq_attr.log" 2>&1
echo "matlab rc=$? $(( $(date +%s) - t0 )) s"
mllock_release
cd "$M" && python -B analyze.py "<LIBRARY_EXPORT>/export/librarycorpus_icsa_3e5ed1fa" > analyze.log 2>&1
echo "analyze rc=$?"
tail -30 analyze.log
