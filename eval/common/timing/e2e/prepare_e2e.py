"""End-to-end timing per violated rule (corpus, CoCoME, UncertainTree, AADL A/B) and per library group: the task lists.
  mms_tasks.json   every violated rule with its scenario and its committed info record (corpus: the violated pairs of
                   rq3_arm1.csv; UncertainTree; CoCoME both rules; AADL: subjects/aadl/*/tasks_violated.json)
  lib_groups.json  every library group of the v018 run with its member quantities (rhs, inputs, box)
usage: python prepare_e2e.py <out dir>"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..'))
OUT = sys.argv[1]
L = lambda x: x if isinstance(x, list) else ([] if x in (None, '') else [x])  # noqa: E731
rd = lambda p: list(csv.DictReader(l for l in open(p, encoding='utf-8') if not l.startswith('#')))  # noqa: E731


def jl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.startswith('{')]


A5 = os.path.join(ROOT, 'results', 'rq4_adjust', 'data', 'a5')
info = {}
for f in glob.glob(os.path.join(A5, '*', '*_info.jsonl')) + \
        [os.path.join(ROOT, 'results', 'rq3_score', 'data', 'cocome_arr174', 'cocome_RT_arr174_info.jsonl')] + \
        glob.glob(os.path.join(ROOT, 'subjects', 'aadl', 'gates', 'G2', 'records', '*', '*_info.jsonl')):
    for x in jl(f):
        info[x['task']] = (os.path.relpath(f, ROOT).replace('\\', '/'), x)
tasks = {}
for f in glob.glob(os.path.join(ROOT, 'eval', 'common', 'harness', 'tasks_original', '*.json')) + \
        glob.glob(os.path.join(ROOT, 'subjects', 'aadl', '*', 'tasks_violated.json')):
    for t in L(json.load(open(f, encoding='utf-8'))):
        tasks[t['id']] = t
arm1 = sum((rd(os.path.join(A5, s, 'rq3_arm1.csv')) for s in ('subjects', 'v21', 'ut')), [])
ids = sorted({r['task'] for r in arm1 if r['task'].startswith(('v2/', 'v21/', 'utree/'))}) + ['cocome/RT', 'cocome/RT-arr174']
ids += sorted(t for t in tasks if t.startswith('aadl/'))
mms = []
for i in ids:
    t = tasks[i]
    subj = ('CoCoME' if i.startswith('cocome') else 'UncertainTree' if i.startswith('utree') else
            ('AADL ' + t['variant']) if i.startswith('aadl') else 'corpus')
    rec = dict(subject=subj, id=i, file=t['file'], sid=t['sid'], element=t['element'], kind=t['kind'],
               bound=float(t['eps'] if t['kind'] == 'mag' else t['limit']), info_file=info[i][0])
    if t['kind'] == 'mag':
        rec['eps'] = rec['bound']
    else:
        rec['limit'] = rec['bound']
    mms.append(rec)
V = os.path.join(ROOT, 'results', 'library', 'v018')
T = json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
lib = []
for g in json.load(open(os.path.join(V, 'run_full_groups.json'), encoding='utf-8')):
    mem = [dict(rhs=t['rhs'], in_safe=t['in_safe'], lo=t['lo'], hi=t['hi'], quantity=x['quantity'])
           for t, x in zip(T, Q) if x['library'] == g['L'] and x['system_key'] == g['key'] and x['quantity'] in g['quantities']]
    lib.append(dict(group=g['gid'], verdict=g['verdict'], members=mem))
os.makedirs(OUT, exist_ok=True)
json.dump(mms, open(os.path.join(OUT, 'mms_tasks.json'), 'w', encoding='utf-8'), indent=1)
json.dump(lib, open(os.path.join(OUT, 'lib_groups.json'), 'w', encoding='utf-8'), indent=1)
from collections import Counter  # noqa: E402
print(Counter(r['subject'] for r in mms), 'library groups', len(lib))
