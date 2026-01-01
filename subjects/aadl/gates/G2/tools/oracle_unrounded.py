"""G2: the oracle's least-revision objectives of the violated mag_arr rules WITHOUT the 9-significant-digit rounding
(tools/aadl/oracle.py r6 = float('%.9g')). Runs the unchanged oracle on a scratch copy of the worktree's
subjects/aadl, tools/aadl and approach/audit (so nothing is written in the worktree) with r6 replaced by the identity.
Writes <scratch root>/subjects/aadl/expected_revisions.csv (unrounded) and <out>: variant, rule, total_cut (repr).
usage: python -I oracle_unrounded.py <scratch root prepared by the caller> <aadl sources> <out.csv>"""
import csv
import os
import sys

R, SRC, OUT = sys.argv[1:4]
sys.path.insert(0, os.path.join(R, 'tools', 'aadl'))
sys.path.insert(0, os.path.join(R, 'approach', 'audit'))
import oracle  # noqa: E402

assert os.path.abspath(oracle.ROOT) == os.path.abspath(R), (oracle.ROOT, R)
oracle.r6 = lambda x: x
oracle.main(SRC)
rows = list(csv.DictReader(open(os.path.join(R, 'subjects', 'aadl', 'expected_revisions.csv'), encoding='utf-8')))
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['variant', 'rule', 'total_cut'])
    for r in rows:
        w.writerow([r['variant'], r['rule'], r['least_revision_total_cut']])
print('mag revisions', len(rows))
