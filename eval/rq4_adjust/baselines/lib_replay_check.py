"""Agreement of the point replay (approach/replay/replay.py, taylor_remainder) with the library run's MATLAB
taylorRemainder (results/library/v018/mq_attr.csv at k = 1, run 'full', and mq_attr_revised.csv at the revised boxes),
bit for bit on g_c, every coefficient and the raw remainder. Read only.
usage: python eval/rq4_adjust/baselines/lib_replay_check.py <out csv>"""
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'approach', 'replay'))
import replay as RP  # noqa: E402

V = os.path.join(ROOT, 'results', 'library', 'v018')
rd = lambda p: list(csv.DictReader(l for l in open(os.path.join(V, p), encoding='utf-8') if not l.startswith('#')))  # noqa: E731


def task_E(t):
    return dict(in_safe=list(t['in_safe']), rhs_safe=t['rhs'], ws={'pi': math.pi})   # MATLAB's built-in pi


def one(t, H):
    try:
        tm = RP.taylor_remainder(task_E(t), H, 1e-12)
        return 'ok', tm['g_c'], tm['coef'], tm['rem_raw']
    except RP.NotCovered as ex:
        return 'not_covered: %s' % ex, None, None, None


def same(rec, res):
    st, gc, coef, rem = res
    if rec['status'] != 'ok' or st != 'ok':
        return rec['status'] == st
    rc = [float(v) for v in rec['coef'].split(';')]
    return (float(rec['g_c']) == gc and rc == list(coef) and float(rec['rem_lo']) == rem[0] and float(rec['rem_hi']) == rem[1])


rows = []
T = {t['id']: t for t in json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8'))}
Q = json.load(open(os.path.join(V, 'quantities.json'), encoding='utf-8'))['quantities']
nl_ids = {t['id'] for t, x in zip(json.load(open(os.path.join(V, 'tasks.json'), encoding='utf-8')), Q) if not x['linear']}
for r in rd('mq_attr.csv'):
    i = int(r['id'])
    if r['run'] != 'full' or i not in nl_ids:
        continue
    t = T[i]
    res = one(t, [[l, h] for l, h in zip(t['lo'], t['hi'])])
    rows.append(dict(set='k=1', id=i, rhs=t['rhs'], status=res[0], equal=same(r, res)))
RT = json.load(open(os.path.join(V, 'revised_tasks.json'), encoding='utf-8'))
RT = {t['id']: t for t in (RT if isinstance(RT, list) else RT.get('tasks', []))}
for r in rd('mq_attr_revised.csv'):
    i = int(r['id'])
    if r['run'] != 'full' or i not in RT:
        continue
    t = RT[i]
    res = one(t, [[l, h] for l, h in zip(t['lo'], t['hi'])])
    rows.append(dict(set='revised', id=i, rhs=t['rhs'], status=res[0], equal=same(r, res)))
with open(sys.argv[1], 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
for s in ('k=1', 'revised'):
    S = [r for r in rows if r['set'] == s]
    print('%s: %d quantities, bit-identical %d, not covered %d' % (s, len(S), sum(r['equal'] for r in S),
                                                                   sum(r['status'] != 'ok' for r in S)))
