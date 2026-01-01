"""Item 5 cross-check: implementation B (z3, eval/rq1_audit/mutants/python, unchanged) on the 16 AADL mutants that
the MATLAB audit's classification (gates/G3/classification.csv) calls equivalent, and on their clean base inputs.
Prints B's decision of the base rule and of every injected rule; read only.
usage: python -I g3_z3_check.py <CAUSA root>"""
import csv
import os
import sys

C = sys.argv[1]
sys.path.insert(0, os.path.join(C, 'eval', 'rq1_audit', 'mutants', 'python'))
from checker import audit  # noqa: E402
from model import load  # noqa: E402

G = os.path.join(C, 'subjects', 'aadl', 'gates', 'G3')
cl = [r for r in csv.DictReader(open(os.path.join(G, 'classification.csv'), encoding='utf-8')) if r['class'] == 'equivalent mutant']
agree = 0
for r in cl:
    d = load(os.path.join(G, r['file']))
    res = audit(d)
    inj = d['mutation']['injected']
    dec = {rid: res['rules'][rid]['redundancy'] if res['rules'][rid]['status'] == 'defined' else res['rules'][rid]['status']
           for rid in [r['target_rule']] + inj}
    contra = any(g.get('mus') for g in res['groups'])
    ok = all(v == 'vacuous' for v in dec.values()) and not contra
    agree += ok
    print('%-4s %-75s %s contradiction=%s %s' % (r['op'], r['file'][-75:], dec, contra, 'EQUIVALENT' if ok else 'DIFFERS'))
print('implementation B confirms %d of %d as equivalent (all rules of the mutated group vacuous, no MUS)' % (agree, len(cl)))
