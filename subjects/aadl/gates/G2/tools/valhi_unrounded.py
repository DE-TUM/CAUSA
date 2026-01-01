"""G2: the oracle's least-total-tightening objectives of the realizable value bounds WITHOUT the 9-significant-digit
rounding of expected_valhi.csv (tools/aadl/valhi.py main(), same computation, r6 left out, nothing written in the
worktree). Writes <out>: variant, rule, total_cut (repr). usage: python -I valhi_unrounded.py <worktree> <out.csv>"""
import csv
import json
import os
import sys

W, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(W, 'tools', 'aadl'))
from oracle import flatten, least_revision  # noqa: E402

rows = []
for r in csv.DictReader(open(os.path.join(W, 'subjects', 'aadl', 'expected.csv'), encoding='utf-8')):
    if r['kind'] != 'valhi' or r['verdict'] != 'violated':
        continue
    subj = r['subject']
    fn = f'{subj}_mms.json' if r['variant'] == 'A' else f'{subj}_mms_B.json'
    S = {s['scenario_id']: s for s in json.load(open(os.path.join(W, 'subjects', 'aadl', subj, fn), encoding='utf-8'))}
    acc, const, view = flatten(S[r['scenario']], 'e_' + r['element'])
    C = const + sum(a * (x0 + x1) / 2 for a, v, d, x0, x1 in acc.values())
    w = {s: abs(a) * (x1 - x0) / 2 for s, (a, v, d, x0, x1) in acc.items() if x1 > x0 and a != 0}
    views = {s: acc[s][1] for s in w}
    u = float(r['bound'])
    if C > u:
        continue
    k, after = least_revision({s: (x, views[s], False) for s, x in w.items()}, u - C)
    rows.append([r['variant'], r['rule'], repr(sum(1 - x for x in k.values()))])
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    wr = csv.writer(f, lineterminator='\n')
    wr.writerow(['variant', 'rule', 'total_cut'])
    wr.writerows(rows)
print('realizable value bounds', len(rows))
for x in rows:
    print('  ', x)
