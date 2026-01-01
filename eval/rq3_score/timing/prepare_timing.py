"""Task list for time_attr_whatif.m: every violated multi-source rule per subject (corpus: the 16 pairs of rq3_arm1.csv;
UncertainTree; CoCoME, both rules; AADL A and B: the violated rules with more than one source a_e(s) > 0 in the G2
records; libraries: the 47 violated multi-source quantities of the v018 run).
usage: python prepare_timing.py <out json>"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
L = lambda x: x if isinstance(x, list) else ([] if x in (None, '') else [x])  # noqa: E731
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


out = []
MT = json.load(open(os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'baselines', 'tol_alloc', 'matlab_tasks.json'), encoding='utf-8'))
for t in MT:
    subj = 'CoCoME' if t['id'].startswith('cocome') else ('UncertainTree' if t['id'].startswith('utree') else 'corpus')
    out.append(dict(subject=subj, id=t['id'], file=t['file'], sid=t['sid'], element=t['element'], kind=t['kind'],
                    bound=t['bound'], names=t['names']))
G = os.path.join(ROOT, 'subjects', 'aadl', 'gates', 'G2', 'records')
tasks = {}
for f in glob.glob(os.path.join(ROOT, 'subjects', 'aadl', '*', 'tasks_violated.json')):
    for t in json.load(open(f, encoding='utf-8')):
        tasks[t['id']] = t
for f in glob.glob(os.path.join(G, '*', '*_info.jsonl')):
    for inf in jl(f):
        t = tasks.get(inf['task'])
        if t is None:
            continue
        names = [s['name'] for s in L(inf['sources']) if float(s['a']) > 0]
        if len(names) < 2:
            continue
        out.append(dict(subject='AADL ' + t['variant'], id=t['id'], file=t['file'], sid=t['sid'], element=t['element'],
                        kind=t['kind'], bound=float(t['eps'] if t['kind'] == 'mag' else t['limit']), names=names))
V = os.path.join(ROOT, 'results', 'library', 'v018')
T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
viol = {(r['library'], r['system_key'], r['quantity']) for r in rd(os.path.join(V, 'run_full_score.csv')) if r['status'] == 'violated'}
for t, x in zip(T, Q):
    if (x['library'], x['system_key'], x['quantity']) in viol and len(t['sources']) > 1:
        out.append(dict(subject='libraries', id='%s|%s' % (x['system_key'], x['quantity']), rhs=t['rhs'],
                        in_safe=t['in_safe'], lo=t['lo'], hi=t['hi'], names=t['sources']))
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), indent=1)
from collections import Counter  # noqa: E402
print(Counter(r['subject'] for r in out))
