"""A5 item 1 (pre-registered cde7c70): greedy_contrib against CAUSA-joint, per pair, from the A5 batch.

Columns: pair, CAUSA tightening, greedy_contrib tightening, ratio, tie (|diff| < 1e-6), plus the
status, revised sources, propagations and resolved flag of each.
- Pair set: the 13 common pairs, RAIL-1 and ROB-1, UT-OV-1/2 and CoCoME RT. R-WIND-1 and
  R-IOT-1/2 are listed after them as 'also run'.
- Non-ties: the Ξ_e rows touching the revised sources (with their origin, from the batch's own
  info export) go to greedy_contrib_nonties.txt.
- Tie tolerance (A5-1, 77ff86d): 1e-6. For a pair whose CAUSA-joint went through the A3 retry
  (candidate C3_retry_1e-6) it is the certified gap gamma (from the run's own plan) + 1e-6.
- Stop condition: greedy_contrib below CAUSA-joint by more than the tolerance is flagged BUG.

usage: python greedy_table.py <results/a5> <out dir>
"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'common'))
from prov import nocomment, stamp_line  # noqa: E402

MAIN = ['R-AUTO-1', 'R-BRAKE-1', 'R-GRID-1', 'R-HVAC-1', 'R-HVAC-2', 'R-MED-1', 'R-MED-2', 'R-RAIL-2', 'R-ROB-2',
        'R-SAT-2', 'R-WATER-1', 'R-WATER-2', 'R-WIND-2', 'R-RAIL-1', 'R-ROB-1', 'UT-OV-1', 'UT-OV-2', 'RT']
ALSO = ['R-WIND-1', 'R-IOT-1', 'R-IOT-2']


def jl(f):
    return [json.loads(x) for x in nocomment(open(f, encoding='utf-8')) if x.strip()]


def L(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def main(new, out):
    runs, info, plan, srcs = {}, {}, {}, []
    for d in ('subjects', 'v21', 'ut'):
        for f in sorted(glob.glob(os.path.join(new, d, '*_runs.jsonl'))):
            srcs.append(f)
            for r in jl(f):
                runs[r['task']] = r
            for r in jl(f.replace('_runs.jsonl', '_info.jsonl')):
                info[r['task']] = r
            d_ = json.load(open(f.replace('_runs.jsonl', '_plan.json'), encoding='utf-8'))
            for t_ in L(d_['tasks'] if isinstance(d_, dict) else d_):
                plan[t_['id']] = t_
    by_rule = {t.split('/')[-1]: t for t in runs}
    rows, notes, bugs = [], [], []
    for rule in MAIN + ALSO:
        t = by_rule.get(rule)
        if t is None:
            rows.append(dict(pair=rule, note='missing from the A5 batch')); continue
        r = runs[t]; cj, gc = r.get('causa_joint') or {}, r.get('greedy_contrib') or {}
        row = dict(pair=rule, task=t, set='main' if rule in MAIN else 'also run',
                   causa_status=cj.get('status'), causa_tightening=cj.get('cut', ''), causa_revised=cj.get('revised', ''),
                   greedy_contrib_status=gc.get('status'), greedy_contrib_tightening=gc.get('cut', ''),
                   greedy_contrib_revised=gc.get('revised', ''), greedy_contrib_resolved=int(bool(gc.get('resolved'))) if 'resolved' in gc else '',
                   greedy_contrib_propagations=gc.get('propagations', ''), greedy_contrib_last=gc.get('last', ''),
                   greedy_contrib_removed=' '.join(L(gc.get('removed'))))
        pj = (plan.get(t) or {}).get('causa_joint') or {}
        a3 = pj.get('candidate') == 'C3_retry_1e-6'
        gamma = float(pj['gap']) if a3 else ''
        tol = (gamma + 1e-6) if a3 else 1e-6
        row.update(causa_candidate=pj.get('candidate', ''), gamma=gamma, tie_tolerance=tol, a5_1_applied=int(a3))
        if cj.get('status') == 'ok' and 'cut' in gc:
            d = gc['cut'] - cj['cut']
            row.update(ratio=gc['cut'] / cj['cut'] if cj['cut'] else '', diff=d, tie=int(abs(d) < tol))
            if d < -tol:
                bugs.append(rule); row['note'] = 'BUG: greedy_contrib below CAUSA-joint'
            if abs(d) >= tol:
                s = info[t]['sys']; own = L(s['owner']); R = [L(x) for x in L(s.get('R'))]
                org = L(s.get('origin')); rev = {k for k, v in cj['k'].items() if v < 1} | set(L(gc.get('removed'))) | {gc.get('last')}
                tr = [(i, org[i] if i < len(org) else '?', sorted({own[j] for j, v in enumerate(x) if v != 0}), L(s.get('rhs'))[i])
                      for i, x in enumerate(R) if any(v != 0 and own[j] in rev for j, v in enumerate(x))]
                notes.append('%s: CAUSA %r vs greedy_contrib %r; revised %s; rows touching them: %s' % (
                    rule, cj['cut'], gc['cut'], sorted(rev), tr or 'none (separable)'))
        else:
            row.update(ratio='', diff='', tie='')
        rows.append(row)
    keys = []
    for x in rows:
        keys += [k for k in x if k not in keys]
    st = stamp_line(srcs, 'eval_fix/a5/greedy_table.py')
    with open(os.path.join(out, 'greedy_contrib.csv'), 'w', newline='', encoding='utf-8') as fh:
        fh.write(st)
        w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)
    with open(os.path.join(out, 'greedy_contrib_nonties.txt'), 'w', encoding='utf-8') as fh:
        fh.write(st); fh.write('\n'.join(notes) + ('\n' if notes else 'no non-ties\n'))
    for x in rows:
        print('%-10s %-9s CAUSA %-22s %-20r greedy_contrib %-14s %-20r tie %s %s' % (
            x['pair'], x.get('set', ''), x.get('causa_status'), x.get('causa_tightening'), x.get('greedy_contrib_status'),
            x.get('greedy_contrib_tightening'), x.get('tie'), x.get('note', '')))
    print('non-ties:', len(notes), '| BUG:', bugs)
    for n in notes:
        print('  ', n)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
