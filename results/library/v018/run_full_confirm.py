"""Stage 2: Proposition 1 for nonlinear revisions. Renewed mmscore.state.taylorRemainder propagation at the revised
source intervals (mq_attr_revised.csv); confirmed iff r' = sum|coef'| + half-width(remainder') <= bound.
Updates run_full_revisions.csv (column counterfactual) and writes run_full_summary.txt. usage: python -B run_full_confirm.py"""
import csv
import json
import os
from collections import Counter

OUT = os.path.dirname(os.path.abspath(__file__))
rev = json.load(open(os.path.join(OUT, 'revised_tasks.json'), encoding='utf-8'))
res = {(int(r['id']), r['run']): r for r in csv.DictReader(open(os.path.join(OUT, 'mq_attr_revised.csv'), encoding='utf-8'))}
conf = {}
for t in rev:
    r = res[(t['id'], 'full')]
    rp = sum(abs(float(v)) for v in r['coef'].split(';')) + (float(r['rem_hi']) - float(r['rem_lo'])) / 2
    conf[(t['library'], t['system_key'], t['quantity'])] = (rp, t['eps'], rp <= t['eps'])
lines = open(os.path.join(OUT, 'run_full_revisions.csv'), encoding='utf-8').read().splitlines()
hdr, body = lines[:2], list(csv.reader(lines[2:]))
for row in body:
    k = (row[0], row[1], row[2])
    if k in conf:
        rp, eps, ok = conf[k]
        row[12] = ('confirmed' if ok else 'NOT confirmed') + ' (renewed propagation r = %.12g, bound %.12g)' % (rp, eps)
with open(os.path.join(OUT, 'run_full_revisions.csv'), 'w', encoding='utf-8', newline='') as f:
    f.write('\n'.join(hdr) + '\n')
    csv.writer(f).writerows(body)
L = []
adj = list(csv.DictReader(l for l in open(os.path.join(OUT, 'run_full_adjust.csv'), encoding='utf-8') if not l.startswith('#')))
revs = list(csv.DictReader(l for l in open(os.path.join(OUT, 'run_full_revisions.csv'), encoding='utf-8') if not l.startswith('#')))
for key in ('source_mix', 'tier_class'):
    for g in sorted({r[key] for r in revs}):
        rr = [r for r in revs if r[key] == g]
        c = Counter(r['verdict'] for r in rr)
        p = Counter(r['counterfactual'].split(' (')[0] for r in rr)
        L.append('Adjust %-14s violated quantities %3d: realizable %d, unrealizable %d, undecided %d | Prop. 1: %s' % (
            g, len(rr), c['realizable'], c['unrealizable'], c['undecided'], dict(p)))
g = [float(r['gamma']) for r in adj if r['gamma']]
L.append('systems: %s; gamma median %.3g max %.3g (exact, in units of k)' % (dict(Counter(r['verdict'] for r in adj)), sorted(g)[len(g) // 2] if g else 0, max(g) if g else 0))
L.append('nonlinear revisions: %d, confirmed %d, not confirmed %d' % (len(conf), sum(v[2] for v in conf.values()), sum(not v[2] for v in conf.values())))
open(os.path.join(OUT, 'run_full_summary.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
print('\n'.join(L))
