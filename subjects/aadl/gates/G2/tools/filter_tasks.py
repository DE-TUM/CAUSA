"""G2 re-run of latency_distributed and esweek_ex3: their violated tasks without the 8 zero-source tasks (p3_plan.py
crashes on an empty source list: IndexError at plan_task 'largest_band'). Writes <outdir>/<subject>_tasks_g2.json and
<outdir>/zero_source_tasks.json. usage: python -I filter_tasks.py <worktree> <outdir>"""
import csv
import json
import os
import sys

W, O = sys.argv[1], sys.argv[2]
ex = {}
for f in ('expected_revisions.csv', 'expected_valhi.csv'):
    for r in csv.DictReader(open(os.path.join(W, 'subjects', 'aadl', f), encoding='utf-8')):
        ex[(r['variant'], r['rule'])] = r
zero = []
for s in ('latency_distributed', 'esweek_ex3'):
    T = json.load(open(os.path.join(W, 'subjects', 'aadl', s, 'tasks_violated.json'), encoding='utf-8'))
    keep = []
    for x in T:
        r = ex.get((x.get('variant', 'A'), x['id'].split('/', 2)[2]))
        (zero if r is not None and r['n_sources'] in ('0', '') else keep).append(x)
    json.dump(keep, open(os.path.join(O, s + '_tasks_g2.json'), 'w', encoding='utf-8'), indent=1)
    print(s, 'tasks', len(T), 'kept', len(keep))
json.dump(zero, open(os.path.join(O, 'zero_source_tasks.json'), 'w', encoding='utf-8'), indent=1)
print('zero-source tasks set aside:', len(zero))
